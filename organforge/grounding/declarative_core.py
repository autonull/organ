"""Safe declarative core DSL (TODO10 W4 R4 scoped pilot).

A declarative core is a JSON-only specification executed by this fixed,
whitelisted interpreter. There is no `eval`, `exec`, import, attribute access,
or filesystem/network access; unknown operations and malformed specs are
rejected before execution. The pilot expresses `unit_convert` declaratively and
is compared against the existing hand-written solver/certifier without changing
any existing CORE_SPECS entry or core spec digest.
"""

from __future__ import annotations

import calendar
import datetime
import ipaddress
import json
import re
import sqlite3
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

from organforge.grounding.cpr import sha256_canonical

FORMAT = "organforge-declarative-core-v1"
_ALLOWED_ERRORS = {
    "KeyError", "InvalidOperation", "ValueError", "ZeroDivisionError",
    "JSONDecodeError", "SyntaxError", "TypeError", "OverflowError",
    "EvaluatorDisagreement",
}
_IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")
_SQL_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_SQL_WRITE_ACTIONS = {
    getattr(sqlite3, name) for name in (
        "SQLITE_INSERT", "SQLITE_UPDATE", "SQLITE_DELETE", "SQLITE_CREATE_INDEX",
        "SQLITE_CREATE_TABLE", "SQLITE_CREATE_TEMP_INDEX", "SQLITE_CREATE_TEMP_TABLE",
        "SQLITE_CREATE_TEMP_TRIGGER", "SQLITE_CREATE_TEMP_VIEW", "SQLITE_CREATE_TRIGGER",
        "SQLITE_CREATE_VIEW", "SQLITE_DROP_INDEX", "SQLITE_DROP_TABLE",
        "SQLITE_DROP_TEMP_INDEX", "SQLITE_DROP_TEMP_TABLE", "SQLITE_DROP_TEMP_TRIGGER",
        "SQLITE_DROP_TEMP_VIEW", "SQLITE_DROP_TRIGGER", "SQLITE_DROP_VIEW",
        "SQLITE_ALTER_TABLE", "SQLITE_REINDEX", "SQLITE_ANALYZE", "SQLITE_CREATE_VTABLE",
        "SQLITE_DROP_VTABLE", "SQLITE_ATTACH", "SQLITE_DETACH", "SQLITE_PRAGMA",
    ) if hasattr(sqlite3, name)
}
_SQL_ALLOWED_ACTIONS = {
    getattr(sqlite3, name) for name in (
        "SQLITE_SELECT", "SQLITE_READ", "SQLITE_FUNCTION", "SQLITE_RECURSIVE",
    ) if hasattr(sqlite3, name)
}
_TEMPLATE_VAR = re.compile(r"\{([A-Za-z][A-Za-z0-9_]*)\}")


class DslRuntimeError(Exception):
    """Runtime failure raised by an expression/statement and mapped by spec."""

    def __init__(self, kind: str, detail: str = ""):
        super().__init__(f"{kind}:{detail}")
        self.kind = kind


def _is_ident(value: Any) -> bool:
    return isinstance(value, str) and len(value) <= 64 and bool(_IDENT.match(value))


def _json_data_safe(value: Any, depth: int = 0) -> bool:
    if depth > 12:
        return False
    if value is None or isinstance(value, (str, int, bool)):
        return len(value) <= 4096 if isinstance(value, str) else True
    if isinstance(value, list):
        return len(value) <= 512 and all(_json_data_safe(v, depth + 1) for v in value)
    if isinstance(value, dict):
        return (
            len(value) <= 512
            and all(
                isinstance(k, str) and len(k) <= 128
                and _json_data_safe(v, depth + 1)
                for k, v in value.items()
            )
        )
    return False


def _template_ok(template: Any) -> bool:
    if not isinstance(template, str) or len(template) > 4096:
        return False
    stripped = _TEMPLATE_VAR.sub("", template)
    return "{" not in stripped and "}" not in stripped


def _validate_expr(expr: Any, tables: dict[str, Any], errors: list[str],
                   depth: int = 0) -> None:
    if depth > 32:
        errors.append("expression_depth_exceeded")
        return
    if not isinstance(expr, list) or not expr or not isinstance(expr[0], str):
        errors.append("expression_must_be_tagged_list")
        return
    tag = expr[0]
    if tag == "var":
        if len(expr) != 2 or not _is_ident(expr[1]):
            errors.append("invalid_var_expression")
    elif tag == "literal":
        if len(expr) != 2 or not _json_data_safe(expr[1]):
            errors.append("invalid_literal_expression")
    elif tag == "get":
        if len(expr) != 3 or not isinstance(expr[2], str) or len(expr[2]) > 128:
            errors.append("invalid_get_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
    elif tag == "to_decimal":
        if len(expr) != 2:
            errors.append("invalid_to_decimal_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
    elif tag == "lower":
        if len(expr) != 2:
            errors.append("invalid_lower_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
    elif tag == "parse_date":
        if len(expr) != 2:
            errors.append("invalid_parse_date_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
    elif tag in {"date_add", "date_sub", "date_diff"}:
        if len(expr) != 3:
            errors.append(f"invalid_{tag}_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
            _validate_expr(expr[2], tables, errors, depth + 1)
    elif tag == "parse_json":
        if len(expr) != 2:
            errors.append("invalid_parse_json_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
    elif tag == "json_path":
        if len(expr) != 3:
            errors.append("invalid_json_path_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
            _validate_expr(expr[2], tables, errors, depth + 1)
    elif tag == "json_dumps":
        if len(expr) != 2:
            errors.append("invalid_json_dumps_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
    elif tag == "get_or":
        if len(expr) != 4 or not isinstance(expr[2], str) or len(expr[2]) > 128:
            errors.append("invalid_get_or_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
            _validate_expr(expr[3], tables, errors, depth + 1)
    elif tag == "first_line":
        if len(expr) != 1:
            errors.append("invalid_first_line_expression")
    elif tag == "strip":
        if len(expr) != 2:
            errors.append("invalid_strip_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
    elif tag == "after":
        if len(expr) != 3:
            errors.append("invalid_after_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
            _validate_expr(expr[2], tables, errors, depth + 1)
    elif tag in {"regex_findall", "regex_findall_dict"}:
        if len(expr) != 3:
            errors.append(f"invalid_{tag}_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
            _validate_expr(expr[2], tables, errors, depth + 1)
    elif tag == "var_arith":
        if len(expr) != 3 or not _is_ident(expr[2]):
            errors.append("invalid_var_arith_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
    elif tag == "join":
        if len(expr) != 3:
            errors.append("invalid_join_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
            _validate_expr(expr[2], tables, errors, depth + 1)
    elif tag == "safe_arith":
        if len(expr) != 2:
            errors.append("invalid_safe_arith_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
    elif tag == "safe_bool":
        if len(expr) != 2:
            errors.append("invalid_safe_bool_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
    elif tag in {"ip_network_info", "ip_contains", "ip_overlaps", "int_to_ip"}:
        if len(expr) != 3:
            errors.append(f"invalid_{tag}_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
            _validate_expr(expr[2], tables, errors, depth + 1)
    elif tag in {"date_weekday", "ip_to_int", "ip_version"}:
        if len(expr) != 2:
            errors.append(f"invalid_{tag}_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
    elif tag == "sorted_kv_text":
        if len(expr) != 3:
            errors.append("invalid_sorted_kv_text_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
            _validate_expr(expr[2], tables, errors, depth + 1)
    elif tag == "sql_exec":
        if len(expr) != 4:
            errors.append("invalid_sql_exec_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
            _validate_expr(expr[2], tables, errors, depth + 1)
            _validate_expr(expr[3], tables, errors, depth + 1)
    elif tag in {
        "month_days", "add_business_days", "next_weekday", "month_shift",
    }:
        if len(expr) != 3:
            errors.append(f"invalid_{tag}_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
            _validate_expr(expr[2], tables, errors, depth + 1)
    elif tag in {"nth_weekday", "date_recurrence"}:
        if len(expr) != 5:
            errors.append(f"invalid_{tag}_expression")
        else:
            for sub in expr[1:]:
                _validate_expr(sub, tables, errors, depth + 1)
    elif tag == "arith":
        if len(expr) != 4 or expr[1] not in {"add", "sub", "mul", "div"}:
            errors.append("invalid_arith_expression")
        else:
            _validate_expr(expr[2], tables, errors, depth + 1)
            _validate_expr(expr[3], tables, errors, depth + 1)
    elif tag in {"eq", "and", "or"}:
        if len(expr) != 3:
            errors.append(f"invalid_{tag}_expression")
        else:
            _validate_expr(expr[1], tables, errors, depth + 1)
            _validate_expr(expr[2], tables, errors, depth + 1)
    elif tag == "in_table":
        if (len(expr) != 3 or not isinstance(expr[1], str)
                or expr[1] not in tables):
            errors.append("invalid_in_table_expression")
        else:
            _validate_expr(expr[2], tables, errors, depth + 1)
    elif tag == "template":
        if len(expr) != 3 or not _template_ok(expr[1]) or not isinstance(expr[2], dict):
            errors.append("invalid_template_expression")
            return
        for name, sub in expr[2].items():
            if not _is_ident(name):
                errors.append("invalid_template_binding")
            else:
                _validate_expr(sub, tables, errors, depth + 1)
    else:
        errors.append(f"unknown_expression_tag:{tag}")


def _validate_statement(stmt: Any, tables: dict[str, Any], errors: list[str],
                        depth: int = 0) -> int:
    if depth > 32 or not isinstance(stmt, dict):
        errors.append("statement_must_be_dict")
        return 0
    op = stmt.get("op")
    allowed_keys = {
        "parse_fields": {"op"},
        "parse_payload": {"op", "var", "prefix"},
        "parse_optional_payload": {"op", "var", "prefix"},
        "find_line": {
            "op", "var", "patterns", "exclude_prefixes", "direction",
            "strip_suffix_regex",
        },
        "let": {"op", "var", "expr"},
        "let_template": {"op", "var", "template", "bindings"},
        "lookup": {"op", "var", "table", "key_expr", "on_missing"},
        "apply_temp": {"op", "var", "src", "dst", "value"},
        "let_format": {"op", "var", "expr", "quantum", "normalize"},
        "if": {"op", "cond", "then", "else"},
        "loop": {"op", "items", "var", "index_var", "body", "max_iterations"},
        "try": {"op", "body", "catch"},
        "fail": {"op", "reason"},
        "return": {"op", "answer_expr", "derivation_template", "extra"},
    }
    if op not in allowed_keys:
        errors.append(f"unknown_statement_op:{op}")
        return 0
    extra_keys = set(stmt) - allowed_keys[op]
    if extra_keys:
        errors.append(f"unexpected_statement_keys:{op}:{sorted(extra_keys)}")
    count = 1
    if op == "parse_fields":
        return count
    if op == "parse_payload":
        prefix = stmt.get("prefix")
        if (not _is_ident(stmt.get("var"))
                or not isinstance(prefix, str) or not prefix
                or len(prefix) > 32 or "\n" in prefix or "\r" in prefix):
            errors.append("invalid_parse_payload")
    elif op == "parse_optional_payload":
        prefix = stmt.get("prefix")
        if (not _is_ident(stmt.get("var"))
                or not isinstance(prefix, str) or not prefix
                or len(prefix) > 32 or "\n" in prefix or "\r" in prefix):
            errors.append("invalid_parse_optional_payload")
    elif op == "find_line":
        patterns = stmt.get("patterns")
        if (not _is_ident(stmt.get("var"))
                or not isinstance(patterns, list) or not (1 <= len(patterns) <= 8)
                or not all(isinstance(p, str) and len(p) <= 256 for p in patterns)):
            errors.append("invalid_find_line_patterns")
        else:
            for pattern in patterns:
                try:
                    re.compile(pattern)
                except re.error:
                    errors.append("invalid_find_line_pattern")
                    break
        excludes = stmt.get("exclude_prefixes")
        if excludes is not None and (
            not isinstance(excludes, list) or not (1 <= len(excludes) <= 8)
            or not all(isinstance(v, str) and len(v) <= 64 for v in excludes)
        ):
            errors.append("invalid_find_line_exclude_prefixes")
        if "direction" in stmt and stmt["direction"] not in {"first", "last"}:
            errors.append("invalid_find_line_direction")
        suffix = stmt.get("strip_suffix_regex")
        if suffix is not None:
            if not isinstance(suffix, str) or len(suffix) > 256:
                errors.append("invalid_find_line_suffix_regex")
            else:
                try:
                    re.compile(suffix)
                except re.error:
                    errors.append("invalid_find_line_suffix_regex")
    elif op == "let":
        if not _is_ident(stmt.get("var")):
            errors.append("invalid_let_var")
        _validate_expr(stmt.get("expr"), tables, errors)
    elif op == "let_template":
        if not _is_ident(stmt.get("var")) or not _template_ok(stmt.get("template")):
            errors.append("invalid_let_template")
        bindings = stmt.get("bindings")
        if not isinstance(bindings, dict):
            errors.append("invalid_let_template_bindings")
        else:
            for name, sub in bindings.items():
                if not _is_ident(name):
                    errors.append("invalid_template_binding")
                else:
                    _validate_expr(sub, tables, errors)
    elif op == "lookup":
        if (not _is_ident(stmt.get("var"))
                or stmt.get("table") not in tables
                or not isinstance(stmt.get("on_missing"), str)):
            errors.append("invalid_lookup")
        _validate_expr(stmt.get("key_expr"), tables, errors)
    elif op == "apply_temp":
        if (not all(_is_ident(stmt.get(k)) for k in ("var", "src", "dst", "value"))
                or not isinstance(tables.get("temp_to_c"), dict)
                or not isinstance(tables.get("temp_from_c"), dict)):
            errors.append("invalid_apply_temp")
    elif op == "let_format":
        if (not _is_ident(stmt.get("var"))
                or not isinstance(stmt.get("quantum"), str)
                or not isinstance(stmt.get("normalize"), bool)):
            errors.append("invalid_let_format")
        else:
            try:
                Decimal(stmt["quantum"])
            except InvalidOperation:
                errors.append("invalid_format_quantum")
        _validate_expr(stmt.get("expr"), tables, errors)
    elif op == "if":
        _validate_expr(stmt.get("cond"), tables, errors)
        for branch in ("then", "else"):
            body = stmt.get(branch, [])
            if not isinstance(body, list):
                errors.append(f"invalid_if_{branch}")
            else:
                for child in body:
                    count += _validate_statement(child, tables, errors, depth + 1)
    elif op == "loop":
        items = stmt.get("items")
        body = stmt.get("body")
        max_it = stmt.get("max_iterations", 256)
        if (not isinstance(body, list)
                or not _is_ident(stmt.get("var"))
                or ("index_var" in stmt and not _is_ident(stmt.get("index_var")))
                or not isinstance(max_it, int) or isinstance(max_it, bool)
                or not 1 <= max_it <= 256):
            errors.append("invalid_loop")
        else:
            _validate_expr(items, tables, errors)
            for child in body:
                count += _validate_statement(child, tables, errors, depth + 1)
    elif op == "try":
        body = stmt.get("body")
        catch = stmt.get("catch")
        if not isinstance(body, list) or not isinstance(catch, dict):
            errors.append("invalid_try")
        else:
            if not catch or any(
                k not in _ALLOWED_ERRORS or not isinstance(v, str)
                for k, v in catch.items()
            ):
                errors.append("invalid_try_catch")
            for child in body:
                count += _validate_statement(child, tables, errors, depth + 1)
    elif op == "fail":
        if not isinstance(stmt.get("reason"), str) or not stmt.get("reason"):
            errors.append("invalid_fail_reason")
    elif op == "return":
        if not _template_ok(stmt.get("derivation_template")):
            errors.append("invalid_return_template")
        _validate_expr(stmt.get("answer_expr"), tables, errors)
        extra = stmt.get("extra", {})
        if not isinstance(extra, dict):
            errors.append("invalid_return_extra")
        else:
            for name, sub in extra.items():
                if not _is_ident(name):
                    errors.append("invalid_return_extra_name")
                else:
                    _validate_expr(sub, tables, errors)
    return count


def validate_declarative_spec(spec: Any) -> dict[str, Any]:
    """Validate a declarative spec against the fixed safe DSL whitelist."""
    errors: list[str] = []
    if not isinstance(spec, dict):
        return {"valid": False, "errors": ["spec_must_be_dict"], "n_statements": 0}
    allowed_top = {"format", "core_id", "input", "tables", "program"}
    allowed_top_optional = allowed_top | {"limits"}
    if (not allowed_top <= set(spec) <= allowed_top_optional):
        errors.append(
            f"top_level_keys_invalid:missing={sorted(allowed_top - set(spec))}:"
            f"extra={sorted(set(spec) - allowed_top_optional)}"
        )
    limits = spec.get("limits", {})
    if (not isinstance(limits, dict)
            or set(limits) - {"max_loop_iterations", "max_steps"}
            or any(
                not isinstance(v, int) or isinstance(v, bool) or not 1 <= v <= 1024
                for v in limits.values()
            )):
        errors.append("invalid_limits")
    if spec.get("format") != FORMAT:
        errors.append("format_mismatch")
    if not _is_ident(spec.get("core_id")):
        errors.append("invalid_core_id")
    inp = spec.get("input")
    required_input = {"line", "field_regex"}
    allowed_input = {"line", "field_regex", "strip_nonempty", "empty_line_ok"}
    if (not isinstance(inp, dict)
            or not required_input <= set(inp) <= allowed_input
            or inp.get("line") != "first"
            or not isinstance(inp.get("field_regex"), str)
            or len(inp.get("field_regex", "")) > 512
            or ("strip_nonempty" in inp
                and not isinstance(inp["strip_nonempty"], bool))
            or ("empty_line_ok" in inp
                and not isinstance(inp["empty_line_ok"], bool))):
        errors.append("invalid_input")
    else:
        try:
            re.compile(inp["field_regex"])
        except re.error:
            errors.append("invalid_field_regex")
    tables = spec.get("tables")
    if not isinstance(tables, dict) or not tables:
        errors.append("invalid_tables")
        tables = {}
    else:
        for name, value in tables.items():
            if not _is_ident(name) or not _json_data_safe(value):
                errors.append(f"invalid_table:{name}")
    program = spec.get("program")
    count = 0
    if not isinstance(program, list) or not program or len(program) > 256:
        errors.append("invalid_program")
    else:
        for stmt in program:
            count += _validate_statement(stmt, tables, errors)
    safe = not errors
    return {
        "valid": safe,
        "safe": safe,
        "errors": errors,
        "n_statements": count,
        "operations_whitelisted": safe,
        "no_eval_exec_import": True,
    }


def declarative_spec_digest(spec: Any) -> str:
    return sha256_canonical(spec)


def _render_template(template: str, values: dict[str, Any]) -> str:
    def _replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name not in values:
            raise DslRuntimeError("KeyError", f"template:{name}")
        return str(values[name])
    return _TEMPLATE_VAR.sub(_replace, template)


def _to_decimal(value: Any) -> Decimal:
    if isinstance(value, Decimal):
        return value
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise DslRuntimeError("InvalidOperation", str(exc)) from exc


def _to_date(value: Any) -> datetime.date:
    if isinstance(value, datetime.date) and not isinstance(value, datetime.datetime):
        return value
    if not isinstance(value, str):
        raise DslRuntimeError("ValueError", "date_non_string")
    try:
        return datetime.date.fromisoformat(value)
    except ValueError as exc:
        raise DslRuntimeError("ValueError", "invalid_date") from exc


def _to_int(value: Any) -> int:
    if isinstance(value, bool):
        raise DslRuntimeError("ValueError", "int_from_bool")
    if isinstance(value, int):
        return value
    try:
        return int(str(value).strip())
    except ValueError as exc:
        raise DslRuntimeError("ValueError", "invalid_int") from exc


_ARITH_NUMBER = re.compile(
    r"(?:\d+\.\d*|\.\d+)(?:[eE][+-]?\d+)?|\d+[eE][+-]?\d+|\d+"
)


def _tokenize_arith(expr: str) -> list[tuple[str, Any]]:
    tokens: list[tuple[str, Any]] = []
    index = 0
    length = len(expr)
    while index < length:
        char = expr[index]
        if char.isspace():
            index += 1
            continue
        match = _ARITH_NUMBER.match(expr, index)
        if match:
            raw = match.group(0)
            value: Any = float(raw) if any(c in raw for c in ".eE") else int(raw)
            tokens.append(("num", value))
            index = match.end()
            continue
        if expr.startswith("//", index) or expr.startswith("**", index):
            tokens.append(("op", expr[index:index + 2]))
            index += 2
            continue
        if char in "+-*/%()":
            tokens.append(("op", char))
            index += 1
            continue
        if char.isalpha() or char == "_":
            end = index + 1
            while end < length and (expr[end].isalnum() or expr[end] == "_"):
                end += 1
            tokens.append(("name", expr[index:end]))
            index = end
            continue
        if char in "'\"":
            quote = char
            end = index + 1
            while end < length:
                if expr[end] == "\\":
                    end += 2
                    continue
                if expr[end] == quote:
                    break
                end += 1
            if end >= length:
                raise DslRuntimeError("SyntaxError", "unterminated_string")
            tokens.append(("str", expr[index:end + 1]))
            index = end + 1
            continue
        raise DslRuntimeError("SyntaxError", f"invalid_token:{char}")
    return tokens


class _ArithParser:
    def __init__(self, tokens: list[tuple[str, Any]]):
        self.tokens = tokens
        self.pos = 0

    def _peek(self) -> tuple[str, Any] | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _take_op(self) -> str | None:
        token = self._peek()
        if token is not None and token[0] == "op":
            self.pos += 1
            return token[1]
        return None

    def parse(self) -> Any:
        if not self.tokens:
            raise DslRuntimeError("SyntaxError", "empty_expression")
        node = self._parse_add()
        if self.pos != len(self.tokens):
            raise DslRuntimeError("SyntaxError", "trailing_tokens")
        return node

    def _parse_add(self) -> Any:
        node = self._parse_mul()
        while True:
            op = self._take_op()
            if op not in ("+", "-"):
                if op is not None:
                    self.pos -= 1
                return node
            node = ("binop", op, node, self._parse_mul())

    def _parse_mul(self) -> Any:
        node = self._parse_unary()
        while True:
            op = self._take_op()
            if op not in ("*", "/", "//", "%"):
                if op is not None:
                    self.pos -= 1
                return node
            node = ("binop", op, node, self._parse_unary())

    def _parse_unary(self) -> Any:
        op = self._take_op()
        if op in ("+", "-"):
            return ("unary", op, self._parse_unary())
        if op is not None:
            self.pos -= 1
        return self._parse_power()

    def _parse_power(self) -> Any:
        node = self._parse_atom()
        op = self._take_op()
        if op == "**":
            return ("binop", "**", node, self._parse_unary())
        if op is not None:
            self.pos -= 1
        return node

    def _parse_atom(self) -> Any:
        token = self._peek()
        if token is None:
            raise DslRuntimeError("SyntaxError", "unexpected_end")
        if token[0] == "num":
            self.pos += 1
            return ("num", token[1])
        if token == ("op", "("):
            self.pos += 1
            node = self._parse_add()
            closing = self._take_op()
            if closing != ")":
                raise DslRuntimeError("SyntaxError", "unbalanced_parentheses")
            return node
        if token == ("op", ")"):
            raise DslRuntimeError("SyntaxError", "unexpected_paren")
        if token[0] in ("name", "str"):
            raise DslRuntimeError("ValueError", f"unsupported_literal:{token[1]}")
        raise DslRuntimeError("SyntaxError", f"unexpected_token:{token[1]}")


def _eval_float_node(node: Any) -> float:
    kind = node[0]
    if kind == "num":
        return float(node[1])
    if kind == "unary":
        operand = _eval_float_node(node[2])
        return float(operand if node[1] == "+" else -operand)
    left = _eval_float_node(node[2])
    right = _eval_float_node(node[3])
    op = node[1]
    if op == "+":
        result = left + right
    elif op == "-":
        result = left - right
    elif op == "*":
        result = left * right
    elif op == "/":
        result = left / right
    elif op == "//":
        result = left // right
    elif op == "%":
        result = left % right
    elif op == "**":
        result = left ** right
    else:
        raise ValueError(f"unknown_arith_op:{op}")
    return float(result)


def _eval_fraction_node(node: Any) -> Any:
    kind = node[0]
    if kind == "num":
        return Fraction(str(node[1]))
    if kind == "unary":
        operand = _eval_fraction_node(node[2])
        return operand if node[1] == "+" else -operand
    left = _eval_fraction_node(node[2])
    right = _eval_fraction_node(node[3])
    op = node[1]
    if op == "+":
        return left + right
    if op == "-":
        return left - right
    if op == "*":
        return left * right
    if op == "/":
        return left / right
    if op == "//":
        return left // right
    if op == "%":
        return left % right
    if op == "**":
        if abs(right) > 8:
            raise ValueError("exponent too large")
        return left ** right
    raise ValueError(f"unknown_arith_op:{op}")


def _format_decimal6(value: str) -> str:
    rounded = Decimal(value).quantize(Decimal("0.000001"))
    return format(rounded.normalize(), "f")


def _safe_arith_eval(expr: str) -> dict[str, str]:
    if not isinstance(expr, str):
        raise DslRuntimeError("TypeError", "arith_non_string")
    node = _ArithParser(_tokenize_arith(expr)).parse()
    eval_error_types = (
        ValueError, TypeError, ZeroDivisionError, OverflowError,
    )
    try:
        ast_value = _eval_float_node(node)
    except eval_error_types as exc:
        raise DslRuntimeError(type(exc).__name__, str(exc)) from exc
    try:
        exact_value = float(_eval_fraction_node(node))
    except eval_error_types as exc:
        raise DslRuntimeError(type(exc).__name__, str(exc)) from exc
    if abs(ast_value - exact_value) > 1e-6:
        raise DslRuntimeError("EvaluatorDisagreement", "evaluator_disagreement")
    answer = _format_decimal6(str(exact_value))
    return {
        "ast_eval": _format_decimal6(str(ast_value)),
        "exact_eval": answer,
        "answer": answer,
    }


_BOOL_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_])(?:True|False|and|or|not)(?![A-Za-z0-9_])|[()]"
)


def _tokenize_bool(expr: Any) -> list[str]:
    if not isinstance(expr, str):
        raise DslRuntimeError("TypeError", "bool_non_string")
    tokens: list[str] = []
    pos = 0
    for match in _BOOL_TOKEN_RE.finditer(expr):
        if expr[pos:match.start()].strip():
            raise DslRuntimeError("SyntaxError", "invalid_boolean_token")
        tokens.append(match.group(0))
        pos = match.end()
    if expr[pos:].strip():
        raise DslRuntimeError("SyntaxError", "invalid_boolean_token")
    if not tokens:
        raise DslRuntimeError("SyntaxError", "empty_boolean_expression")
    return tokens


def _eval_bool_recursive_descent(tokens: list[str]) -> bool:
    pos = 0

    def peek() -> str | None:
        return tokens[pos] if pos < len(tokens) else None

    def parse_or() -> bool:
        nonlocal pos
        value = parse_and()
        while peek() == "or":
            pos += 1
            rhs = parse_and()
            value = bool(value or rhs)
        return value

    def parse_and() -> bool:
        nonlocal pos
        value = parse_not()
        while peek() == "and":
            pos += 1
            rhs = parse_not()
            value = bool(value and rhs)
        return value

    def parse_not() -> bool:
        nonlocal pos
        if peek() == "not":
            pos += 1
            return not parse_not()
        return parse_atom()

    def parse_atom() -> bool:
        nonlocal pos
        token = peek()
        if token == "True":
            pos += 1
            return True
        if token == "False":
            pos += 1
            return False
        if token == "(":
            pos += 1
            value = parse_or()
            if peek() != ")":
                raise DslRuntimeError("SyntaxError", "unbalanced_parentheses")
            pos += 1
            return value
        raise DslRuntimeError("SyntaxError", f"unexpected_boolean_token:{token}")

    value = parse_or()
    if pos != len(tokens):
        raise DslRuntimeError("SyntaxError", "trailing_boolean_tokens")
    return value


def _eval_bool_shunting_yard(tokens: list[str]) -> bool:
    precedence = {"or": 1, "and": 2, "not": 3}
    output: list[str] = []
    operators: list[str] = []
    for token in tokens:
        if token in {"True", "False"}:
            output.append(token)
        elif token == "not":
            while (operators and operators[-1] != "("
                   and precedence[operators[-1]] > precedence[token]):
                output.append(operators.pop())
            operators.append(token)
        elif token in {"and", "or"}:
            while (operators and operators[-1] != "("
                   and precedence[operators[-1]] >= precedence[token]):
                output.append(operators.pop())
            operators.append(token)
        elif token == "(":
            operators.append(token)
        elif token == ")":
            while operators and operators[-1] != "(":
                output.append(operators.pop())
            if not operators:
                raise DslRuntimeError("SyntaxError", "unbalanced_parentheses")
            operators.pop()
    while operators:
        if operators[-1] == "(":
            raise DslRuntimeError("SyntaxError", "unbalanced_parentheses")
        output.append(operators.pop())
    stack: list[bool] = []
    for token in output:
        if token == "True":
            stack.append(True)
        elif token == "False":
            stack.append(False)
        elif token == "not":
            if not stack:
                raise DslRuntimeError("SyntaxError", "missing_boolean_operand")
            stack.append(not stack.pop())
        else:
            if len(stack) < 2:
                raise DslRuntimeError("SyntaxError", "missing_boolean_operand")
            right = stack.pop()
            left = stack.pop()
            stack.append(bool(left and right) if token == "and" else bool(left or right))
    if len(stack) != 1:
        raise DslRuntimeError("SyntaxError", "invalid_boolean_expression")
    return stack[0]


def _safe_bool_eval(expr: Any) -> dict[str, str]:
    tokens = _tokenize_bool(expr)
    first = _eval_bool_recursive_descent(tokens)
    second = _eval_bool_shunting_yard(tokens)
    if first != second:
        raise DslRuntimeError("EvaluatorDisagreement", "evaluator_disagreement")
    answer = "True" if first else "False"
    return {
        "ast_eval": str(first),
        "independent_eval": str(second),
        "answer": answer,
    }


_CALENDAR_WEEKDAYS = [
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
    "Sunday",
]
_CALENDAR_WEEKDAY_INDEX = {
    name.lower(): i for i, name in enumerate(_CALENDAR_WEEKDAYS)
}
_MAX_BUSINESS_DAYS = 10000


def _calendar_weekday_index(value: Any) -> int:
    if not isinstance(value, str):
        raise DslRuntimeError("ValueError", "invalid_weekday")
    key = value.strip().lower()
    if key not in _CALENDAR_WEEKDAY_INDEX:
        raise DslRuntimeError("ValueError", "invalid_weekday")
    return _CALENDAR_WEEKDAY_INDEX[key]


def _calendar_year_month(year_raw: Any, month_raw: Any) -> tuple[int, int]:
    year = _to_int(year_raw)
    month = _to_int(month_raw)
    if not (1 <= year <= 9999) or not (1 <= month <= 12):
        raise DslRuntimeError("ValueError", "year_or_month_out_of_range")
    return year, month


def _calendar_add_business_days(start_raw: Any, days_raw: Any) -> str:
    current = _to_date(start_raw)
    days = _to_int(days_raw)
    if abs(days) > _MAX_BUSINESS_DAYS:
        raise DslRuntimeError("ValueError", "business_days_out_of_range")
    step = 1 if days >= 0 else -1
    remaining = abs(days)
    while remaining > 0:
        current += datetime.timedelta(days=step)
        if current.weekday() < 5:
            remaining -= 1
    return current.isoformat()


def _calendar_next_weekday(date_raw: Any, weekday_raw: Any) -> str:
    current = _to_date(date_raw)
    target = _calendar_weekday_index(weekday_raw)
    delta = (target - current.weekday()) % 7
    if delta == 0:
        delta = 7
    return (current + datetime.timedelta(days=delta)).isoformat()


def _calendar_nth_weekday(
    year_raw: Any, month_raw: Any, weekday_raw: Any, n_raw: Any
) -> str:
    year, month = _calendar_year_month(year_raw, month_raw)
    target = _calendar_weekday_index(weekday_raw)
    n = _to_int(n_raw)
    if n < 1:
        raise DslRuntimeError("ValueError", "nth_weekday_must_be_positive")
    first = datetime.date(year, month, 1)
    offset = (target - first.weekday()) % 7
    day = 1 + offset + 7 * (n - 1)
    if day > calendar.monthrange(year, month)[1]:
        raise DslRuntimeError("ValueError", "nth_weekday_out_of_month")
    return datetime.date(year, month, day).isoformat()


def _calendar_month_shift(date_raw: Any, months_raw: Any) -> str:
    base = _to_date(date_raw)
    months = _to_int(months_raw)
    total = base.year * 12 + (base.month - 1) + months
    year, month_zero = divmod(total, 12)
    month = month_zero + 1
    if not (1 <= year <= 9999):
        raise DslRuntimeError("ValueError", "shifted_year_out_of_range")
    day = min(base.day, calendar.monthrange(year, month)[1])
    return datetime.date(year, month, day).isoformat()


def _calendar_recurrence(
    start_raw: Any, rule_raw: Any, interval_raw: Any, count_raw: Any
) -> list[str]:
    start = _to_date(start_raw)
    if not isinstance(rule_raw, str):
        raise DslRuntimeError("ValueError", "invalid_recurrence_rule")
    rule = rule_raw.strip().lower()
    if rule not in {"daily", "weekly", "monthly", "yearly"}:
        raise DslRuntimeError("ValueError", "invalid_recurrence_rule")
    interval = _to_int(interval_raw)
    count = _to_int(count_raw)
    if not (1 <= interval <= 1000) or not (1 <= count <= 100):
        raise DslRuntimeError("ValueError", "recurrence_bounds")
    dates: list[str] = []
    for index in range(count):
        if rule == "daily":
            dates.append(
                (start + datetime.timedelta(days=interval * index)).isoformat()
            )
        elif rule == "weekly":
            dates.append(
                (start + datetime.timedelta(days=7 * interval * index)).isoformat()
            )
        elif rule == "monthly":
            dates.append(_calendar_month_shift(
                start.isoformat(), interval * index
            ))
        else:
            dates.append(_calendar_month_shift(
                start.isoformat(), 12 * interval * index
            ))
    return dates


def _safe_sql_exec(table: Any, rows_raw: Any, query: Any) -> dict[str, str]:
    if (not isinstance(table, str) or not table
            or rows_raw is not None and not isinstance(rows_raw, str)
            or query is not None and not isinstance(query, str)):
        raise DslRuntimeError("ValueError", "invalid_sql_input")
    if rows_raw is None or query is None:
        raise DslRuntimeError("ValueError", "missing_rows_or_query")
    try:
        rows = json.loads(rows_raw)
    except json.JSONDecodeError as exc:
        raise DslRuntimeError("JSONDecodeError", "invalid_json") from exc
    if not isinstance(rows, list) or not rows or not all(
        isinstance(row, dict) for row in rows
    ):
        raise DslRuntimeError("ValueError", "invalid_sql_rows")
    if not query or ";" in query or not re.match(r"(?is)^\s*(SELECT|WITH)\b", query):
        raise DslRuntimeError("ValueError", "only_select_allowed")
    if not _SQL_IDENT.match(table):
        raise DslRuntimeError("ValueError", "invalid_table")
    columns = list(rows[0])
    for column in columns:
        if not _SQL_IDENT.match(str(column)):
            raise DslRuntimeError("ValueError", "invalid_column")
    if any(list(row) != columns for row in rows):
        raise DslRuntimeError("ValueError", "mixed_columns")
    conn = sqlite3.connect(":memory:")
    try:
        col_defs = ", ".join(f'"{c}"' for c in columns)
        conn.execute(f'CREATE TABLE "{table}" ({col_defs})')
        placeholders = ", ".join("?" for _ in columns)
        conn.executemany(
            f'INSERT INTO "{table}" VALUES ({placeholders})',
            [[row[c] for c in columns] for row in rows],
        )

        def authorizer(action: int, arg1, arg2, dbname, source) -> int:  # noqa: ANN001
            if action in _SQL_ALLOWED_ACTIONS:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY

        conn.set_authorizer(authorizer)
        try:
            cursor = conn.execute(query)
            result_columns = [d[0] for d in (cursor.description or [])]
            result_rows = [list(row) for row in cursor.fetchall()]
        except sqlite3.DatabaseError as exc:
            raise DslRuntimeError("ValueError", f"sql_rejected:{exc}") from exc
    finally:
        conn.set_authorizer(None)
        conn.close()
    return {
        "columns": json.dumps(
            result_columns, separators=(",", ":"), ensure_ascii=False
        ),
        "rows": json.dumps(result_rows, separators=(",", ":"), ensure_ascii=False),
    }


def _eval_expr(expr: Any, env: dict[str, Any], tables: dict[str, Any]) -> Any:
    tag = expr[0]
    if tag == "var":
        name = expr[1]
        if name not in env:
            raise DslRuntimeError("KeyError", f"var:{name}")
        return env[name]
    if tag == "literal":
        return expr[1]
    if tag == "get":
        obj = _eval_expr(expr[1], env, tables)
        key = expr[2]
        if not isinstance(obj, dict) or key not in obj:
            raise DslRuntimeError("KeyError", f"key:{key}")
        return obj[key]
    if tag == "get_or":
        obj = _eval_expr(expr[1], env, tables)
        key = expr[2]
        if isinstance(obj, dict) and key in obj:
            return obj[key]
        return _eval_expr(expr[3], env, tables)
    if tag == "to_decimal":
        return _to_decimal(_eval_expr(expr[1], env, tables))
    if tag == "lower":
        value = _eval_expr(expr[1], env, tables)
        if not isinstance(value, str):
            raise DslRuntimeError("ValueError", "lower_non_string")
        return value.lower()
    if tag == "parse_date":
        return _to_date(_eval_expr(expr[1], env, tables))
    if tag in {"date_add", "date_sub"}:
        base = _to_date(_eval_expr(expr[1], env, tables))
        days = _to_int(_eval_expr(expr[2], env, tables))
        delta = datetime.timedelta(days=days)
        return base + delta if tag == "date_add" else base - delta
    if tag == "date_diff":
        start = _to_date(_eval_expr(expr[1], env, tables))
        end = _to_date(_eval_expr(expr[2], env, tables))
        return (end - start).days
    if tag == "date_weekday":
        return _CALENDAR_WEEKDAYS[_to_date(
            _eval_expr(expr[1], env, tables)
        ).weekday()]
    if tag == "month_days":
        year, month = _calendar_year_month(
            _eval_expr(expr[1], env, tables),
            _eval_expr(expr[2], env, tables),
        )
        return calendar.monthrange(year, month)[1]
    if tag == "add_business_days":
        return _calendar_add_business_days(
            _eval_expr(expr[1], env, tables),
            _eval_expr(expr[2], env, tables),
        )
    if tag == "next_weekday":
        return _calendar_next_weekday(
            _eval_expr(expr[1], env, tables),
            _eval_expr(expr[2], env, tables),
        )
    if tag == "nth_weekday":
        return _calendar_nth_weekday(
            _eval_expr(expr[1], env, tables),
            _eval_expr(expr[2], env, tables),
            _eval_expr(expr[3], env, tables),
            _eval_expr(expr[4], env, tables),
        )
    if tag == "month_shift":
        return _calendar_month_shift(
            _eval_expr(expr[1], env, tables),
            _eval_expr(expr[2], env, tables),
        )
    if tag == "date_recurrence":
        return _calendar_recurrence(
            _eval_expr(expr[1], env, tables),
            _eval_expr(expr[2], env, tables),
            _eval_expr(expr[3], env, tables),
            _eval_expr(expr[4], env, tables),
        )
    if tag == "arith":
        op = expr[1]
        left = _to_decimal(_eval_expr(expr[2], env, tables))
        right = _to_decimal(_eval_expr(expr[3], env, tables))
        if op == "add":
            return left + right
        if op == "sub":
            return left - right
        if op == "mul":
            return left * right
        if op == "div":
            if right == 0:
                raise DslRuntimeError("ZeroDivisionError", "division_by_zero")
            return left / right
        raise DslRuntimeError("ValueError", f"unknown_arith:{op}")
    if tag == "eq":
        return _eval_expr(expr[1], env, tables) == _eval_expr(expr[2], env, tables)
    if tag == "and":
        return bool(_eval_expr(expr[1], env, tables)
                    and _eval_expr(expr[2], env, tables))
    if tag == "or":
        return bool(_eval_expr(expr[1], env, tables)
                    or _eval_expr(expr[2], env, tables))
    if tag == "in_table":
        table = tables.get(expr[1])
        value = _eval_expr(expr[2], env, tables)
        if isinstance(table, dict):
            return value in table
        if isinstance(table, list):
            return value in table
        return False
    if tag == "template":
        bindings = {
            name: _eval_expr(sub, env, tables)
            for name, sub in expr[2].items()
        }
        return _render_template(expr[1], {**env, **bindings})
    if tag == "parse_json":
        raw = _eval_expr(expr[1], env, tables)
        if not isinstance(raw, str):
            raise DslRuntimeError("ValueError", "json_non_string")
        try:
            return json.loads(raw)
        except (ValueError, TypeError) as exc:
            kind = (
                "JSONDecodeError"
                if isinstance(exc, json.JSONDecodeError) else "ValueError"
            )
            raise DslRuntimeError(kind, "invalid_json") from exc
    if tag == "json_path":
        raw = _eval_expr(expr[1], env, tables)
        path = _eval_expr(expr[2], env, tables)
        if not isinstance(path, str):
            raise DslRuntimeError("ValueError", "path_non_string")
        cur: Any = raw
        for part in path.split(".") if path else []:
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            elif (isinstance(cur, list) and part.isdigit()
                    and int(part) < len(cur)):
                cur = cur[int(part)]
            else:
                raise DslRuntimeError("KeyError", "path_not_found")
        return cur
    if tag == "json_dumps":
        value = _eval_expr(expr[1], env, tables)
        try:
            return json.dumps(
                value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
            )
        except (ValueError, TypeError) as exc:
            raise DslRuntimeError("ValueError", "json_dumps_failed") from exc
    if tag == "first_line":
        return tables.get("__first_line__", "")
    if tag == "strip":
        value = _eval_expr(expr[1], env, tables)
        if not isinstance(value, str):
            raise DslRuntimeError("ValueError", "strip_non_string")
        return value.strip()
    if tag == "after":
        text = _eval_expr(expr[1], env, tables)
        marker = _eval_expr(expr[2], env, tables)
        if not isinstance(text, str) or not isinstance(marker, str):
            raise DslRuntimeError("ValueError", "after_non_string")
        return text.partition(marker)[2] if marker in text else ""
    if tag == "regex_findall":
        pattern = _eval_expr(expr[1], env, tables)
        text = _eval_expr(expr[2], env, tables)
        if not isinstance(pattern, str) or not isinstance(text, str):
            raise DslRuntimeError("ValueError", "regex_non_string")
        try:
            return re.findall(pattern, text)
        except re.error as exc:
            raise DslRuntimeError("ValueError", "invalid_regex") from exc
    if tag == "regex_findall_dict":
        pattern = _eval_expr(expr[1], env, tables)
        text = _eval_expr(expr[2], env, tables)
        if not isinstance(pattern, str) or not isinstance(text, str):
            raise DslRuntimeError("ValueError", "regex_non_string")
        try:
            return [m.groupdict() for m in re.finditer(pattern, text)]
        except re.error as exc:
            raise DslRuntimeError("ValueError", "invalid_regex") from exc
    if tag == "var_arith":
        template = _eval_expr(expr[1], env, tables)
        if not isinstance(template, str) or len(template) > 512:
            raise DslRuntimeError("ValueError", "var_arith_template")
        fields = env.get(expr[2])
        if not isinstance(fields, dict):
            raise DslRuntimeError("KeyError", f"var_arith:{expr[2]}")
        def _sub(match: re.Match[str]) -> str:
            name = match.group(0)
            if name not in fields:
                raise DslRuntimeError("KeyError", f"var:{name}")
            return str(_to_decimal(fields[name]))
        try:
            substituted = re.sub(r"[A-Za-z_][A-Za-z0-9_]*", _sub, template)
        except DslRuntimeError:
            raise
        try:
            node = _ArithParser(_tokenize_arith(substituted)).parse()
            frac = _eval_fraction_node(node)
        except DslRuntimeError:
            raise
        except Exception as exc:  # noqa: BLE001
            raise DslRuntimeError(type(exc).__name__, str(exc)) from exc
        return Decimal(frac.numerator) / Decimal(frac.denominator)
    if tag == "join":
        sep = _eval_expr(expr[1], env, tables)
        items = _eval_expr(expr[2], env, tables)
        if (not isinstance(sep, str) or not isinstance(items, list)
                or not all(isinstance(item, str) for item in items)):
            raise DslRuntimeError("ValueError", "invalid_join")
        return sep.join(items)
    if tag == "safe_arith":
        return _safe_arith_eval(_eval_expr(expr[1], env, tables))
    if tag == "safe_bool":
        return _safe_bool_eval(_eval_expr(expr[1], env, tables))
    if tag == "ip_network_info":
        cidr = _eval_expr(expr[1], env, tables)
        attr = _eval_expr(expr[2], env, tables)
        if not isinstance(cidr, str) or not isinstance(attr, str):
            raise DslRuntimeError("ValueError", "ip_network_non_string")
        try:
            network = ipaddress.ip_network(cidr, strict=False)
        except ValueError as exc:
            raise DslRuntimeError("ValueError", str(exc)) from exc
        if attr == "network":
            return str(network.network_address)
        if attr == "broadcast":
            return str(network.broadcast_address)
        if attr == "prefix":
            return str(network.prefixlen)
        if attr == "num_addresses":
            return str(network.num_addresses)
        raise DslRuntimeError("ValueError", f"unknown_network_attr:{attr}")
    if tag == "ip_contains":
        ip_text = _eval_expr(expr[1], env, tables)
        cidr = _eval_expr(expr[2], env, tables)
        if not isinstance(ip_text, str) or not isinstance(cidr, str):
            raise DslRuntimeError("ValueError", "ip_contains_non_string")
        try:
            return (
                ipaddress.ip_address(ip_text)
                in ipaddress.ip_network(cidr, strict=False)
            )
        except ValueError as exc:
            raise DslRuntimeError("ValueError", str(exc)) from exc
    if tag == "ip_overlaps":
        left = _eval_expr(expr[1], env, tables)
        right = _eval_expr(expr[2], env, tables)
        if not isinstance(left, str) or not isinstance(right, str):
            raise DslRuntimeError("ValueError", "ip_overlaps_non_string")
        try:
            return ipaddress.ip_network(left, strict=False).overlaps(
                ipaddress.ip_network(right, strict=False)
            )
        except ValueError as exc:
            raise DslRuntimeError("ValueError", str(exc)) from exc
    if tag == "ip_to_int":
        ip_text = _eval_expr(expr[1], env, tables)
        if not isinstance(ip_text, str):
            raise DslRuntimeError("ValueError", "ip_to_int_non_string")
        try:
            return int(ipaddress.ip_address(ip_text))
        except ValueError as exc:
            raise DslRuntimeError("ValueError", str(exc)) from exc
    if tag == "int_to_ip":
        value_raw = _eval_expr(expr[1], env, tables)
        version_raw = _eval_expr(expr[2], env, tables)
        try:
            value = int(str(value_raw))
            version = int(str(version_raw))
        except ValueError as exc:
            raise DslRuntimeError("ValueError", str(exc)) from exc
        if version == 4:
            if not (0 <= value < 2 ** 32):
                raise DslRuntimeError("ValueError", "IPv4 integer out of range")
            return str(ipaddress.IPv4Address(value))
        if version == 6:
            if not (0 <= value < 2 ** 128):
                raise DslRuntimeError("ValueError", "IPv6 integer out of range")
            return str(ipaddress.IPv6Address(value))
        raise DslRuntimeError("ValueError", "unsupported IP version")
    if tag == "ip_version":
        ip_text = _eval_expr(expr[1], env, tables)
        if not isinstance(ip_text, str):
            raise DslRuntimeError("ValueError", "ip_version_non_string")
        try:
            return ipaddress.ip_address(ip_text).version
        except ValueError as exc:
            raise DslRuntimeError("ValueError", str(exc)) from exc
    if tag == "sorted_kv_text":
        data = _eval_expr(expr[1], env, tables)
        skip = _eval_expr(expr[2], env, tables)
        if not isinstance(data, dict) or not isinstance(skip, str):
            raise DslRuntimeError("ValueError", "sorted_kv_invalid")
        return "\n".join(
            f"{key}: {data[key]}"
            for key in sorted(data)
            if key != skip
        )
    if tag == "sql_exec":
        return _safe_sql_exec(
            _eval_expr(expr[1], env, tables),
            _eval_expr(expr[2], env, tables),
            _eval_expr(expr[3], env, tables),
        )
    raise DslRuntimeError("ValueError", f"unknown_expr:{tag}")


def _apply_temp_ops(value: Decimal, ops: list[dict[str, Any]]) -> Decimal:
    cur = value
    for step in ops:
        op = str(step.get("op"))
        amount = _to_decimal(step.get("value"))
        if op == "add":
            cur = cur + amount
        elif op == "sub":
            cur = cur - amount
        elif op == "mul":
            cur = cur * amount
        elif op == "div":
            if amount == 0:
                raise DslRuntimeError("ZeroDivisionError", "temp_division_by_zero")
            cur = cur / amount
        else:
            raise DslRuntimeError("ValueError", f"unknown_temp_op:{op}")
    return cur


def _exec_statement(stmt: dict[str, Any], env: dict[str, Any],
                    tables: dict[str, Any], first_line: str) -> dict[str, Any] | None:
    budget = tables.setdefault("__budget__", {"steps": 0, "max_steps": 1024})
    budget["steps"] += 1
    if budget["steps"] > budget["max_steps"]:
        raise DslRuntimeError("ValueError", "step_budget_exceeded")
    op = stmt["op"]
    if op == "parse_fields":
        fields = dict(re.findall(tables.get("__field_regex__", ""), first_line))
        env["fields"] = fields
        return None
    if op == "parse_payload":
        prefix = stmt["prefix"]
        for line in tables.get("__lines__", [first_line])[1:]:
            if line.startswith(prefix):
                env[stmt["var"]] = line[len(prefix):].strip()
                return None
        env[stmt["var"]] = ""
        return None
    if op == "parse_optional_payload":
        prefix = stmt["prefix"]
        env[stmt["var"]] = None
        for line in tables.get("__lines__", [first_line])[1:]:
            if line.startswith(prefix):
                env[stmt["var"]] = line[len(prefix):].strip()
                break
        return None
    if op == "find_line":
        lines = list(tables.get("__lines__", [first_line]))
        if stmt.get("direction", "first") == "last":
            lines.reverse()
        exclude = [
            str(prefix).lower() for prefix in stmt.get("exclude_prefixes", [])
        ]
        suffix = stmt.get("strip_suffix_regex")
        patterns = [re.compile(p) for p in stmt["patterns"]]
        env[stmt["var"]] = ""
        for line in lines:
            candidate = line.strip()
            lowered = candidate.lower()
            if any(lowered.startswith(prefix) for prefix in exclude):
                continue
            if all(pattern.search(candidate) for pattern in patterns):
                if suffix is not None:
                    candidate = re.sub(suffix, "", candidate).strip()
                env[stmt["var"]] = candidate
                break
        return None
    if op == "let":
        env[stmt["var"]] = _eval_expr(stmt["expr"], env, tables)
        return None
    if op == "let_template":
        bindings = {
            name: _eval_expr(sub, env, tables)
            for name, sub in stmt["bindings"].items()
        }
        env[stmt["var"]] = _render_template(
            stmt["template"], {**env, **bindings}
        )
        return None
    if op == "lookup":
        table = tables.get(stmt["table"])
        key = _eval_expr(stmt["key_expr"], env, tables)
        if not isinstance(table, dict) or key not in table:
            return {"solved": False, "reason": stmt["on_missing"]}
        env[stmt["var"]] = table[key]
        return None
    if op == "apply_temp":
        src = env[stmt["src"]]
        dst = env[stmt["dst"]]
        value = _to_decimal(env[stmt["value"]])
        to_c = tables["temp_to_c"].get(src)
        from_c = tables["temp_from_c"].get(dst)
        if not isinstance(to_c, list) or not isinstance(from_c, list):
            raise DslRuntimeError("KeyError", "temp_unit")
        cur = _apply_temp_ops(value, to_c)
        cur = _apply_temp_ops(cur, from_c)
        env[stmt["var"]] = cur
        return None
    if op == "let_format":
        value = _to_decimal(_eval_expr(stmt["expr"], env, tables))
        rounded = value.quantize(Decimal(stmt["quantum"]))
        env[stmt["var"]] = format(
            rounded.normalize() if stmt["normalize"] else rounded, "f"
        )
        return None
    if op == "if":
        cond = bool(_eval_expr(stmt["cond"], env, tables))
        branch = stmt.get("then" if cond else "else", [])
        for child in branch:
            result = _exec_statement(child, env, tables, first_line)
            if result is not None:
                return result
        return None
    if op == "loop":
        items = _eval_expr(stmt["items"], env, tables)
        if not isinstance(items, list):
            raise DslRuntimeError("ValueError", "loop_items_not_list")
        max_it = min(int(stmt.get("max_iterations", 256)), 256,
                     tables.get("__max_loop_iterations__", 256))
        if len(items) > max_it:
            raise DslRuntimeError("ValueError", "loop_bound_exceeded")
        index_var = stmt.get("index_var")
        for index, item in enumerate(items, 1):
            env[stmt["var"]] = item
            if index_var:
                env[index_var] = index
            for child in stmt["body"]:
                result = _exec_statement(child, env, tables, first_line)
                if result is not None:
                    return result
        return None
    if op == "try":
        try:
            for child in stmt["body"]:
                result = _exec_statement(child, env, tables, first_line)
                if result is not None:
                    return result
        except DslRuntimeError as exc:
            if exc.kind in stmt["catch"]:
                return {"solved": False, "reason": stmt["catch"][exc.kind]}
            raise
        return None
    if op == "fail":
        return {"solved": False, "reason": stmt["reason"]}
    if op == "return":
        answer = _eval_expr(stmt["answer_expr"], env, tables)
        derivation = _render_template(stmt["derivation_template"], env)
        result = {
            "solved": True,
            "answer": str(answer),
            "derivation": derivation,
        }
        extra = stmt.get("extra", {})
        for name, sub in extra.items():
            result[name] = _eval_expr(sub, env, tables)
        return result
    raise DslRuntimeError("ValueError", f"unknown_statement:{op}")


def execute_declarative_core(spec: dict[str, Any], prompt: str) -> dict[str, Any]:
    """Execute a validated declarative spec on a prompt."""
    validation = validate_declarative_spec(spec)
    if not validation["valid"]:
        raise ValueError(f"Invalid declarative core spec: {validation['errors']}")
    lines = prompt.splitlines()
    if spec["input"].get("strip_nonempty"):
        lines = [line.strip() for line in lines if line.strip()]
    if not lines and spec["input"].get("empty_line_ok"):
        first_line = ""
    else:
        first_line = lines[0]
    tables = dict(spec["tables"])
    tables["__field_regex__"] = spec["input"]["field_regex"]
    tables["__lines__"] = lines
    tables["__first_line__"] = first_line
    limits = spec.get("limits", {})
    tables["__max_loop_iterations__"] = int(limits.get("max_loop_iterations", 256))
    tables["__budget__"] = {"steps": 0, "max_steps": int(limits.get("max_steps", 1024))}
    env: dict[str, Any] = {}
    for stmt in spec["program"]:
        result = _exec_statement(stmt, env, tables, first_line)
        if result is not None:
            return result
    raise DslRuntimeError("ValueError", "program_fell_through")


def declarative_certify(spec: dict[str, Any], prompt: str, derivation: str,
                        expected: str) -> dict[str, Any]:
    """Replay a declarative core and verify key/value derivation steps."""
    res = execute_declarative_core(spec, prompt)
    base = {"reason": "derivation_rejected", "certified": False, "answer": expected}
    if not res["solved"] or str(res["answer"]).strip() != str(expected).strip():
        return {**base, "reason": "expected_answer_mismatch"}
    lines = {
        ln.split(":", 1)[0].strip(): ln.split(":", 1)[1].strip()
        for ln in derivation.splitlines() if ":" in ln
    }
    expected_lines = {
        ln.split(":", 1)[0].strip(): ln.split(":", 1)[1].strip()
        for ln in res["derivation"].splitlines() if ":" in ln
    }
    ok = (
        lines.get("answer", "") == str(expected).strip()
        and all(lines.get(k) == v for k, v in expected_lines.items())
    )
    return {
        "reason": "exact_replay_certified" if ok else "derivation_rejected",
        "certified": ok,
        "answer": str(expected).strip(),
    }


def unit_convert_declarative_spec() -> dict[str, Any]:
    """Declarative expression of the existing `unit_convert` exact core."""
    return {
        "format": FORMAT,
        "core_id": "unit_convert",
        "input": {"line": "first", "field_regex": r"([A-Za-z_]+)=([^\s;]+)"},
        "tables": {
            "units": {
                "m": {"group": "length", "factor": "1"},
                "km": {"group": "length", "factor": "1000"},
                "cm": {"group": "length", "factor": "0.01"},
                "mm": {"group": "length", "factor": "0.001"},
                "mi": {"group": "length", "factor": "1609.344"},
                "ft": {"group": "length", "factor": "0.3048"},
                "in": {"group": "length", "factor": "0.0254"},
                "yd": {"group": "length", "factor": "0.9144"},
                "kg": {"group": "mass", "factor": "1"},
                "g": {"group": "mass", "factor": "0.001"},
                "mg": {"group": "mass", "factor": "0.000001"},
                "lb": {"group": "mass", "factor": "0.45359237"},
                "oz": {"group": "mass", "factor": "0.028349523125"},
                "s": {"group": "time", "factor": "1"},
                "min": {"group": "time", "factor": "60"},
                "h": {"group": "time", "factor": "3600"},
                "day": {"group": "time", "factor": "86400"},
            },
            "temp_units": ["c", "f", "k"],
            "temp_to_c": {
                "c": [],
                "f": [
                    {"op": "sub", "value": "32"},
                    {"op": "mul", "value": "5"},
                    {"op": "div", "value": "9"},
                ],
                "k": [{"op": "sub", "value": "273.15"}],
            },
            "temp_from_c": {
                "c": [],
                "f": [
                    {"op": "mul", "value": "9"},
                    {"op": "div", "value": "5"},
                    {"op": "add", "value": "32"},
                ],
                "k": [{"op": "add", "value": "273.15"}],
            },
        },
        "program": [
            {"op": "parse_fields"},
            {
                "op": "try",
                "catch": {
                    "KeyError": "parse_failed:KeyError",
                    "InvalidOperation": "parse_failed:InvalidOperation",
                },
                "body": [
                    {"op": "let", "var": "value",
                     "expr": ["to_decimal", ["get", ["var", "fields"], "value"]]},
                    {"op": "let", "var": "src",
                     "expr": ["lower", ["get", ["var", "fields"], "from"]]},
                    {"op": "let", "var": "dst",
                     "expr": ["lower", ["get", ["var", "fields"], "to"]]},
                ],
            },
            {
                "op": "if",
                "cond": [
                    "or",
                    ["in_table", "temp_units", ["var", "src"]],
                    ["in_table", "temp_units", ["var", "dst"]],
                ],
                "then": [
                    {
                        "op": "if",
                        "cond": [
                            "and",
                            ["in_table", "temp_units", ["var", "src"]],
                            ["in_table", "temp_units", ["var", "dst"]],
                        ],
                        "then": [],
                        "else": [{"op": "fail",
                                  "reason": "temperature_unit_mismatch"}],
                    },
                    {"op": "apply_temp", "var": "result", "src": "src",
                     "dst": "dst", "value": "value"},
                    {"op": "let_template", "var": "rule",
                     "template": "{src}->C-> {dst}", "bindings": {}},
                ],
                "else": [
                    {"op": "lookup", "var": "src_entry", "table": "units",
                     "key_expr": ["var", "src"],
                     "on_missing": "unknown_or_incompatible_unit"},
                    {"op": "lookup", "var": "dst_entry", "table": "units",
                     "key_expr": ["var", "dst"],
                     "on_missing": "unknown_or_incompatible_unit"},
                    {
                        "op": "if",
                        "cond": [
                            "eq",
                            ["get", ["var", "src_entry"], "group"],
                            ["get", ["var", "dst_entry"], "group"],
                        ],
                        "then": [],
                        "else": [{"op": "fail",
                                  "reason": "unknown_or_incompatible_unit"}],
                    },
                    {
                        "op": "let",
                        "var": "result",
                        "expr": [
                            "arith", "div",
                            ["arith", "mul", ["var", "value"],
                             ["to_decimal",
                              ["get", ["var", "src_entry"], "factor"]]],
                            ["to_decimal",
                             ["get", ["var", "dst_entry"], "factor"]],
                        ],
                    },
                    {
                        "op": "let_template",
                        "var": "rule",
                        "template": "{src_factor}/{dst_factor}",
                        "bindings": {
                            "src_factor": ["get", ["var", "src_entry"], "factor"],
                            "dst_factor": ["get", ["var", "dst_entry"], "factor"],
                        },
                    },
                ],
            },
            {"op": "let_format", "var": "answer", "expr": ["var", "result"],
             "quantum": "0.000001", "normalize": True},
            {
                "op": "return",
                "answer_expr": ["var", "answer"],
                "derivation_template": (
                    "from: {src}\nto: {dst}\nrule: {rule}\n"
                    "value: {answer}\nanswer: {answer}"
                ),
                "extra": {"rule": ["var", "rule"]},
            },
        ],
    }


def date_arith_declarative_spec() -> dict[str, Any]:
    """Declarative expression of the existing `date_arith` exact core."""
    return {
        "format": FORMAT,
        "core_id": "date_arith",
        "input": {"line": "first", "field_regex": r"([A-Za-z_]+)=([^\s;]+)"},
        "tables": {
            "ops": ["days_between", "add_days", "sub_days"],
        },
        "program": [
            {"op": "parse_fields"},
            {
                "op": "try",
                "catch": {
                    "KeyError": "parse_failed:KeyError",
                    "ValueError": "parse_failed:ValueError",
                },
                "body": [
                    {"op": "let", "var": "start",
                     "expr": ["parse_date",
                              ["get", ["var", "fields"], "start"]]},
                    {"op": "let", "var": "op",
                     "expr": ["get", ["var", "fields"], "op"]},
                    {
                        "op": "if",
                        "cond": ["in_table", "ops", ["var", "op"]],
                        "then": [
                            {
                                "op": "if",
                                "cond": ["eq", ["var", "op"],
                                         ["literal", "days_between"]],
                                "then": [
                                    {"op": "let", "var": "end",
                                     "expr": ["parse_date",
                                              ["get", ["var", "fields"],
                                               "end"]]},
                                    {"op": "let", "var": "result",
                                     "expr": ["date_diff", ["var", "start"],
                                              ["var", "end"]]},
                                    {"op": "let", "var": "value_str",
                                     "expr": ["get", ["var", "fields"],
                                              "end"]},
                                ],
                                "else": [
                                    {"op": "let", "var": "value_str",
                                     "expr": ["get", ["var", "fields"],
                                              "value"]},
                                    {
                                        "op": "if",
                                        "cond": ["eq", ["var", "op"],
                                                 ["literal", "add_days"]],
                                        "then": [
                                            {"op": "let", "var": "result",
                                             "expr": ["date_add",
                                                      ["var", "start"],
                                                      ["var", "value_str"]]},
                                        ],
                                        "else": [
                                            {"op": "let", "var": "result",
                                             "expr": ["date_sub",
                                                      ["var", "start"],
                                                      ["var", "value_str"]]},
                                        ],
                                    },
                                ],
                            },
                        ],
                        "else": [{"op": "fail", "reason": "unknown_op"}],
                    },
                    {"op": "let_template", "var": "answer",
                     "template": "{result}", "bindings": {}},
                    {
                        "op": "return",
                        "answer_expr": ["var", "answer"],
                        "derivation_template": (
                            "start: {start}\nop: {op}\nvalue: {value_str}\n"
                            "result: {result}\nanswer: {answer}"
                        ),
                    },
                ],
            },
        ],
    }


def json_query_declarative_spec() -> dict[str, Any]:
    """Declarative expression of the existing `json_query` exact core."""
    return {
        "format": FORMAT,
        "core_id": "json_query",
        "input": {
            "line": "first",
            "field_regex": r"([A-Za-z_]+)=([^\s;]+)",
            "strip_nonempty": True,
        },
        "tables": {
            "payload_prefixes": ["json:"],
        },
        "program": [
            {"op": "parse_fields"},
            {"op": "parse_payload", "var": "raw", "prefix": "json:"},
            {"op": "let", "var": "path",
             "expr": ["get_or", ["var", "fields"], "path", ["literal", ""]]},
            {
                "op": "try",
                "catch": {
                    "JSONDecodeError": "parse_failed:JSONDecodeError",
                    "ValueError": "parse_failed:ValueError",
                },
                "body": [
                    {"op": "let", "var": "doc",
                     "expr": ["parse_json", ["var", "raw"]]},
                ],
            },
            {
                "op": "try",
                "catch": {"KeyError": "path_not_found"},
                "body": [
                    {"op": "let", "var": "value",
                     "expr": ["json_path", ["var", "doc"], ["var", "path"]]},
                ],
            },
            {"op": "let", "var": "answer",
             "expr": ["json_dumps", ["var", "value"]]},
            {
                "op": "return",
                "answer_expr": ["var", "answer"],
                "derivation_template": (
                    "path: {path}\nvalue: {answer}\nanswer: {answer}"
                ),
            },
        ],
    }


def regex_extract_declarative_spec() -> dict[str, Any]:
    """Declarative expression of the existing `regex_extract` exact core."""
    return {
        "format": FORMAT,
        "core_id": "regex_extract",
        "input": {
            "line": "first",
            "field_regex": r"([A-Za-z_]+)=([^\s;]+)",
        },
        "tables": {
            "patterns": {
                "integer": {"regex": r"-?\d+"},
                "iso_date": {"regex": r"\d{4}-\d{2}-\d{2}"},
                "hex_color": {"regex": r"#[0-9a-fA-F]{6}\b"},
                "email": {
                    "regex": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
                },
                "word": {"regex": r"[A-Za-z]{4,}"},
            },
        },
        "program": [
            {"op": "parse_fields"},
            {"op": "let", "var": "pid",
             "expr": ["get_or", ["var", "fields"], "pattern", ["literal", ""]]},
            {"op": "lookup", "var": "pattern_entry", "table": "patterns",
             "key_expr": ["var", "pid"], "on_missing": "unknown_pattern"},
            {"op": "let", "var": "text",
             "expr": ["strip", ["after", ["first_line"], ["literal", "text="]]]},
            {"op": "let", "var": "matches",
             "expr": ["regex_findall",
                      ["get", ["var", "pattern_entry"], "regex"],
                      ["var", "text"]]},
            {
                "op": "if",
                "cond": ["eq", ["var", "matches"], ["literal", []]],
                "then": [
                    {"op": "let", "var": "joined", "expr": ["literal", ""]},
                    {"op": "let", "var": "answer", "expr": ["literal", "NONE"]},
                ],
                "else": [
                    {"op": "let", "var": "joined",
                     "expr": ["join", ["literal", ","], ["var", "matches"]]},
                    {"op": "let", "var": "answer", "expr": ["var", "joined"]},
                ],
            },
            {
                "op": "return",
                "answer_expr": ["var", "answer"],
                "derivation_template": (
                    "pattern: {pid}\nmatches: {joined}\nanswer: {answer}"
                ),
            },
        ],
    }


def py_ast_eval_declarative_spec() -> dict[str, Any]:
    """Declarative expression of the existing `py_ast_eval` exact core."""
    return {
        "format": FORMAT,
        "core_id": "py_ast_eval",
        "input": {
            "line": "first",
            "field_regex": r"([A-Za-z_]+)=([^\s;]+)",
        },
        "tables": {
            "constants": {
                "quantum": "0.000001",
                "marker": "expr=",
            },
        },
        "program": [
            {"op": "parse_fields"},
            {"op": "let", "var": "expr",
             "expr": ["strip", ["after", ["first_line"], ["literal", "expr="]]]},
            {
                "op": "try",
                "catch": {
                    "SyntaxError": "eval_failed:SyntaxError",
                    "ValueError": "eval_failed:ValueError",
                    "TypeError": "eval_failed:TypeError",
                    "ZeroDivisionError": "eval_failed:ZeroDivisionError",
                    "OverflowError": "eval_failed:OverflowError",
                    "EvaluatorDisagreement": "evaluator_disagreement",
                },
                "body": [
                    {"op": "let", "var": "evaluation",
                     "expr": ["safe_arith", ["var", "expr"]]},
                ],
            },
            {"op": "let", "var": "ast_eval",
             "expr": ["get", ["var", "evaluation"], "ast_eval"]},
            {"op": "let", "var": "exact_eval",
             "expr": ["get", ["var", "evaluation"], "exact_eval"]},
            {"op": "let", "var": "answer",
             "expr": ["get", ["var", "evaluation"], "answer"]},
            {
                "op": "return",
                "answer_expr": ["var", "answer"],
                "derivation_template": (
                    "expr: {expr}\nast_eval: {ast_eval}\n"
                    "exact_eval: {exact_eval}\nanswer: {answer}"
                ),
            },
        ],
    }


def cidr_arith_declarative_spec() -> dict[str, Any]:
    """Declarative expression of the existing `cidr_arith` exact core."""
    branches: list[tuple[str, Any]] = [
        ("network", ["ip_network_info",
                     ["get", ["var", "fields"], "cidr"],
                     ["literal", "network"]]),
        ("broadcast", ["ip_network_info",
                       ["get", ["var", "fields"], "cidr"],
                       ["literal", "broadcast"]]),
        ("prefix", ["ip_network_info",
                    ["get", ["var", "fields"], "cidr"],
                    ["literal", "prefix"]]),
        ("num_addresses", ["ip_network_info",
                           ["get", ["var", "fields"], "cidr"],
                           ["literal", "num_addresses"]]),
        ("contains", ["ip_contains",
                      ["get", ["var", "fields"], "ip"],
                      ["get", ["var", "fields"], "cidr"]]),
        ("overlaps", ["ip_overlaps",
                      ["get", ["var", "fields"], "a"],
                      ["get", ["var", "fields"], "b"]]),
        ("ip_to_int", ["ip_to_int", ["get", ["var", "fields"], "ip"]]),
        ("int_to_ip", ["int_to_ip",
                       ["get", ["var", "fields"], "value"],
                       ["get_or", ["var", "fields"], "version",
                        ["literal", "4"]]]),
        ("ip_version", ["ip_version", ["get", ["var", "fields"], "ip"]]),
    ]

    def branch(index: int) -> list[dict[str, Any]]:
        if index >= len(branches):
            return [{"op": "fail", "reason": "unknown_op"}]
        name, expr = branches[index]
        return [{
            "op": "if",
            "cond": ["eq", ["var", "op"], ["literal", name]],
            "then": [{"op": "let", "var": "result", "expr": expr}],
            "else": branch(index + 1),
        }]

    return {
        "format": FORMAT,
        "core_id": "cidr_arith",
        "input": {
            "line": "first",
            "field_regex": r"([A-Za-z_]+)=([^\s;]+)",
        },
        "tables": {
            "ops": [name for name, _ in branches],
        },
        "program": [
            {"op": "parse_fields"},
            {
                "op": "try",
                "catch": {
                    "KeyError": "cidr_error:KeyError",
                    "ValueError": "cidr_error:ValueError",
                },
                "body": [
                    {"op": "let", "var": "op",
                     "expr": ["get_or", ["var", "fields"], "op",
                              ["literal", ""]]},
                    *branch(0),
                    {"op": "let", "var": "other_fields",
                     "expr": ["sorted_kv_text", ["var", "fields"],
                              ["literal", "op"]]},
                    {
                        "op": "return",
                        "answer_expr": ["var", "result"],
                        "derivation_template": (
                            "op: {op}\n{other_fields}\n"
                            "result: {result}\nanswer: {result}"
                        ),
                    },
                ],
            },
        ],
    }


def sql_query_declarative_spec() -> dict[str, Any]:
    """Declarative expression of the existing `sql_query` exact core."""
    return {
        "format": FORMAT,
        "core_id": "sql_query",
        "input": {
            "line": "first",
            "field_regex": r"([A-Za-z_]+)=([^\s;]+)",
            "strip_nonempty": True,
            "empty_line_ok": True,
        },
        "tables": {
            "constants": {"error_prefix": "sql_error:"},
        },
        "program": [
            {"op": "parse_fields"},
            {"op": "parse_optional_payload", "var": "rows_raw", "prefix": "rows:"},
            {"op": "parse_optional_payload", "var": "query", "prefix": "query:"},
            {
                "op": "try",
                "catch": {
                    "KeyError": "sql_error:KeyError",
                    "TypeError": "sql_error:TypeError",
                    "JSONDecodeError": "sql_error:JSONDecodeError",
                    "ValueError": "sql_error:ValueError",
                },
                "body": [
                    {"op": "let", "var": "table",
                     "expr": ["get_or", ["var", "fields"], "table",
                              ["literal", ""]]},
                    {"op": "let", "var": "result",
                     "expr": ["sql_exec", ["var", "table"],
                              ["var", "rows_raw"], ["var", "query"]]},
                    {"op": "let", "var": "columns",
                     "expr": ["get", ["var", "result"], "columns"]},
                    {"op": "let", "var": "answer",
                     "expr": ["get", ["var", "result"], "rows"]},
                    {
                        "op": "return",
                        "answer_expr": ["var", "answer"],
                        "derivation_template": (
                            "query: {query}\ncolumns: {columns}\n"
                            "rows: {answer}\nanswer: {answer}"
                        ),
                    },
                ],
            },
        ],
    }


def _boolean_declarative_spec(
    core_id: str, find_config: dict[str, Any]
) -> dict[str, Any]:
    return {
        "format": FORMAT,
        "core_id": core_id,
        "input": {
            "line": "first",
            "field_regex": r"([A-Za-z_]+)=([^\s;]+)",
            "strip_nonempty": True,
            "empty_line_ok": True,
        },
        "tables": {
            "constants": {
                "evaluate_prefix": "Evaluate:",
                "error_prefix": "eval_failed",
            },
        },
        "program": [
            {"op": "parse_fields"},
            {"op": "find_line", "var": "expr_line", **find_config},
            {
                "op": "if",
                "cond": ["eq", ["var", "expr_line"], ["literal", ""]],
                "then": [{"op": "fail", "reason": "parse_failed"}],
                "else": [],
            },
            {
                "op": "try",
                "catch": {
                    "SyntaxError": "eval_failed",
                    "ValueError": "eval_failed",
                    "TypeError": "eval_failed",
                    "EvaluatorDisagreement": "evaluator_disagreement",
                },
                "body": [
                    {"op": "let", "var": "evaluation",
                     "expr": ["safe_bool", ["var", "expr_line"]]},
                ],
            },
            {"op": "let", "var": "ast_eval",
             "expr": ["get", ["var", "evaluation"], "ast_eval"]},
            {"op": "let", "var": "independent_eval",
             "expr": ["get", ["var", "evaluation"], "independent_eval"]},
            {"op": "let", "var": "answer",
             "expr": ["get", ["var", "evaluation"], "answer"]},
            {
                "op": "return",
                "answer_expr": ["var", "answer"],
                "derivation_template": (
                    "expr: {expr_line}\nast_eval: {ast_eval}\n"
                    "independent_eval: {independent_eval}\nanswer: {answer}"
                ),
            },
        ],
    }


def ast_boolean_declarative_spec() -> dict[str, Any]:
    """Declarative expression of the existing `ast_boolean` exact core."""
    return _boolean_declarative_spec("ast_boolean", {
        "patterns": [r"\b(True|False)\b", r"\b(and|or|not)\b"],
        "exclude_prefixes": ["end with", "answer"],
        "strip_suffix_regex": r"\s+is\s*$",
    })


def bbh_boolean_declarative_spec() -> dict[str, Any]:
    """Declarative expression of the existing `bbh_boolean` exact core."""
    return _boolean_declarative_spec("bbh_boolean", {
        "patterns": [r"\b(True|False)\b", r"\b(and|or|not)\b"],
        "exclude_prefixes": ["answer"],
        "direction": "last",
        "strip_suffix_regex": r"\s+is\s*$",
    })


def calendar_arith_declarative_spec() -> dict[str, Any]:
    """Declarative expression of the calendar/recurrence core."""
    branches: list[tuple[str, Any]] = [
        ("weekday", ["date_weekday", ["get", ["var", "fields"], "date"]]),
        ("month_days", [
            "month_days",
            ["get", ["var", "fields"], "year"],
            ["get", ["var", "fields"], "month"],
        ]),
        ("add_business_days", [
            "add_business_days",
            ["get", ["var", "fields"], "start"],
            ["get", ["var", "fields"], "days"],
        ]),
        ("next_weekday", [
            "next_weekday",
            ["get", ["var", "fields"], "date"],
            ["get", ["var", "fields"], "weekday"],
        ]),
        ("nth_weekday", [
            "nth_weekday",
            ["get", ["var", "fields"], "year"],
            ["get", ["var", "fields"], "month"],
            ["get", ["var", "fields"], "weekday"],
            ["get", ["var", "fields"], "n"],
        ]),
        ("month_shift", [
            "month_shift",
            ["get", ["var", "fields"], "date"],
            ["get", ["var", "fields"], "months"],
        ]),
        ("recurrence", [
            "join", ["literal", ","],
            ["date_recurrence",
             ["get", ["var", "fields"], "start"],
             ["get", ["var", "fields"], "rule"],
             ["get_or", ["var", "fields"], "interval", ["literal", "1"]],
             ["get", ["var", "fields"], "count"]],
        ]),
    ]

    def branch(index: int) -> list[dict[str, Any]]:
        if index >= len(branches):
            return [{"op": "fail", "reason": "unknown_op"}]
        name, expr = branches[index]
        return [{
            "op": "if",
            "cond": ["eq", ["var", "op"], ["literal", name]],
            "then": [{"op": "let", "var": "result", "expr": expr}],
            "else": branch(index + 1),
        }]

    return {
        "format": FORMAT,
        "core_id": "calendar_arith",
        "input": {
            "line": "first",
            "field_regex": r"([A-Za-z_]+)=([^\s;]+)",
            "empty_line_ok": True,
        },
        "tables": {
            "ops": [name for name, _ in branches],
        },
        "program": [
            {"op": "parse_fields"},
            {
                "op": "try",
                "catch": {
                    "KeyError": "calendar_error:KeyError",
                    "ValueError": "calendar_error:ValueError",
                    "TypeError": "calendar_error:TypeError",
                },
                "body": [
                    {"op": "let", "var": "op",
                     "expr": ["get_or", ["var", "fields"], "op",
                              ["literal", ""]]},
                    *branch(0),
                    {"op": "let", "var": "other_fields",
                     "expr": ["sorted_kv_text", ["var", "fields"],
                              ["literal", "op"]]},
                    {
                        "op": "return",
                        "answer_expr": ["var", "result"],
                        "derivation_template": (
                            "op: {op}\n{other_fields}\n"
                            "result: {result}\nanswer: {result}"
                        ),
                    },
                ],
            },
        ],
    }


def z4_kv_arith_declarative_spec() -> dict[str, Any]:
    return {
        "format": FORMAT,
        "core_id": "z4_kv_arith",
        "input": {
            "line": "first",
            "field_regex": r"([A-Za-z_][A-Za-z0-9_]*)=([^;]+)",
            "strip_nonempty": True,
        },
        "tables": {"constants": {"q9": "0.000000001"}},
        "limits": {"max_loop_iterations": 32, "max_steps": 64},
        "program": [
            {"op": "parse_fields"},
            {"op": "let", "var": "expr",
             "expr": ["get", ["var", "fields"], "compute"]},
            {"op": "let", "var": "value",
             "expr": ["var_arith", ["var", "expr"], "fields"]},
            {"op": "let_format", "var": "answer", "expr": ["var", "value"],
             "quantum": "0.000000001", "normalize": False},
            {"op": "return", "answer_expr": ["var", "answer"],
             "derivation_template": "answer: {answer}"},
        ],
    }


def z8_ledger_declarative_spec() -> dict[str, Any]:
    return {
        "format": FORMAT,
        "core_id": "z8_ledger",
        "input": {
            "line": "first",
            "field_regex": r"([A-Za-z_][A-Za-z0-9_]*)=([^;]+)",
            "strip_nonempty": True,
        },
        "tables": {"constants": {"one": "1"}},
        "limits": {"max_loop_iterations": 64, "max_steps": 256},
        "program": [
            {"op": "parse_fields"},
            {"op": "let", "var": "balance",
             "expr": ["to_decimal",
                      ["get", ["var", "fields"], "balance"]]},
            {"op": "let", "var": "result", "expr": ["var", "balance"]},
            {"op": "let", "var": "target",
             "expr": ["get", ["var", "fields"], "question"]},
            {"op": "loop",
             "items": ["regex_findall_dict",
                       ["literal", "(?P<op>DEPOSIT|WITHDRAW) (?P<amount>-?[0-9]+)"],
                       ["first_line"]],
             "var": "op_item", "index_var": "step", "max_iterations": 64,
             "body": [
                 {"op": "if",
                  "cond": ["eq", ["get", ["var", "op_item"], "op"],
                           ["literal", "DEPOSIT"]],
                  "then": [
                      {"op": "let", "var": "balance",
                       "expr": ["arith", "add", ["var", "balance"],
                                ["to_decimal",
                                 ["get", ["var", "op_item"], "amount"]]]},
                  ],
                  "else": [
                      {"op": "let", "var": "balance",
                       "expr": ["arith", "sub", ["var", "balance"],
                                ["to_decimal",
                                 ["get", ["var", "op_item"], "amount"]]]},
                  ]},
                 {"op": "if",
                  "cond": ["eq",
                           ["template", "balance_after_step_{step}",
                            {"step": ["var", "step"]}],
                           ["var", "target"]],
                  "then": [{"op": "let", "var": "result",
                            "expr": ["var", "balance"]}],
                  "else": []},
             ]},
            {"op": "if",
             "cond": ["eq", ["var", "target"], ["literal", "final_balance"]],
             "then": [{"op": "let", "var": "result",
                       "expr": ["var", "balance"]}],
             "else": []},
            {"op": "let_format", "var": "answer",
             "expr": ["var", "result"], "quantum": "1", "normalize": True},
            {"op": "return", "answer_expr": ["var", "answer"],
             "derivation_template": "answer: {answer}"},
        ],
    }


DECLARATIVE_SPEC_FACTORIES = {
    "unit_convert": unit_convert_declarative_spec,
    "date_arith": date_arith_declarative_spec,
    "json_query": json_query_declarative_spec,
    "regex_extract": regex_extract_declarative_spec,
    "py_ast_eval": py_ast_eval_declarative_spec,
    "cidr_arith": cidr_arith_declarative_spec,
    "sql_query": sql_query_declarative_spec,
    "ast_boolean": ast_boolean_declarative_spec,
    "bbh_boolean": bbh_boolean_declarative_spec,
    "calendar_arith": calendar_arith_declarative_spec,
    "z4_kv_arith": z4_kv_arith_declarative_spec,
    "z8_ledger": z8_ledger_declarative_spec,
}


def default_declarative_spec(core_id: str) -> dict[str, Any]:
    factory = DECLARATIVE_SPEC_FACTORIES.get(core_id)
    if factory is None:
        raise ValueError(f"no declarative spec for core: {core_id!r}")
    return factory()


__all__ = [
    "DECLARATIVE_SPEC_FACTORIES", "FORMAT", "DslRuntimeError",
    "ast_boolean_declarative_spec", "bbh_boolean_declarative_spec",
    "calendar_arith_declarative_spec", "cidr_arith_declarative_spec",
    "date_arith_declarative_spec", "declarative_certify",
    "declarative_spec_digest", "default_declarative_spec",
    "execute_declarative_core", "json_query_declarative_spec",
    "py_ast_eval_declarative_spec", "regex_extract_declarative_spec",
    "sql_query_declarative_spec", "unit_convert_declarative_spec",
    "validate_declarative_spec",
]
