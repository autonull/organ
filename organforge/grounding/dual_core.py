"""Independent second execution paths for every exact core (TODO10 W0-T6).

Each core keeps its existing solver and certification path.  This module adds a
separate, pure-stdlib implementation of the same domain and compares the two
answers.  Any disagreement or error in either path makes `certify_core`
abstain (return non-certified with a named reason).  Existing core specs and
their digests are unchanged.
"""
from __future__ import annotations

import json
import re
from fractions import Fraction
from typing import Any

_FORCED_DISAGREEMENT: set[str] = set()


def force_disagreement(core_id: str) -> None:
    """Synthetic test hook: force the dual path to disagree for one core."""
    _FORCED_DISAGREEMENT.add(core_id)


def clear_forced_disagreement() -> None:
    _FORCED_DISAGREEMENT.clear()


def _tokenize_arith(expr: str) -> list[str]:
    tokens = re.findall(r"\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_]*|//|\*\*|[+\-*/%()]", expr)
    residue = re.sub(r"\d+(?:\.\d+)?|[A-Za-z_][A-Za-z0-9_]*|//|\*\*|[+\-*/%()]", "", expr)
    if residue.strip():
        raise ValueError(f"unsupported arithmetic token: {residue!r}")
    return tokens


class _ArithParser:
    """Recursive-descent arithmetic evaluator returning exact Fractions."""

    def __init__(self, tokens: list[str], env: dict[str, Fraction] | None = None):
        self.tokens = tokens
        self.pos = 0
        self.env = env or {}

    def _peek(self) -> str | None:
        return self.tokens[self.pos] if self.pos < len(self.tokens) else None

    def _take(self, expected: str | None = None) -> str:
        tok = self._peek()
        if tok is None or (expected is not None and tok != expected):
            raise ValueError(f"expected {expected!r}, got {tok!r}")
        self.pos += 1
        return tok

    def parse(self) -> Fraction:
        value = self._expr()
        if self._peek() is not None:
            raise ValueError(f"trailing token: {self._peek()!r}")
        return value

    def _expr(self) -> Fraction:
        value = self._term()
        while self._peek() in ("+", "-"):
            op = self._take()
            rhs = self._term()
            value = value + rhs if op == "+" else value - rhs
        return value

    def _term(self) -> Fraction:
        value = self._unary()
        while self._peek() in ("*", "/", "//", "%"):
            op = self._take()
            rhs = self._unary()
            if op == "*":
                value = value * rhs
            elif op == "/":
                value = value / rhs
            elif op == "//":
                value = value // rhs
            else:
                value = value % rhs
        return value

    def _unary(self) -> Fraction:
        if self._peek() in ("+", "-"):
            op = self._take()
            value = self._unary()
            return value if op == "+" else -value
        return self._power()

    def _power(self) -> Fraction:
        base = self._atom()
        if self._peek() == "**":
            self._take()
            exponent = self._unary()
            if abs(exponent) > 8:
                raise ValueError("exponent too large")
            return base ** exponent
        return base

    def _atom(self) -> Fraction:
        tok = self._peek()
        if tok is None:
            raise ValueError("unexpected end of expression")
        if tok == "(":
            self._take()
            value = self._expr()
            self._take(")")
            return value
        if re.fullmatch(r"\d+(?:\.\d+)?", tok):
            self._take()
            return Fraction(tok)
        if re.fullmatch(r"[A-Za-z_][A-Za-z0-9_]*", tok):
            self._take()
            if tok not in self.env:
                raise ValueError(f"unknown variable: {tok}")
            return self.env[tok]
        raise ValueError(f"unexpected token: {tok!r}")


def _eval_arith(expr: str, env: dict[str, Fraction] | None = None) -> Fraction:
    return _ArithParser(_tokenize_arith(expr), env).parse()


def _tokenize_bool(expr: str) -> list[str]:
    tokens = re.findall(r"\(|\)|\band\b|\bor\b|\bnot\b|\bTrue\b|\bFalse\b", expr)
    residue = re.sub(r"\(|\)|\b(?:and|or|not|True|False)\b", "", expr)
    if residue.strip():
        raise ValueError(f"unsupported boolean token: {residue!r}")
    return tokens


def _eval_bool(expr: str) -> bool:
    """Stack shunting-yard evaluator (independent of AST and recursive descent)."""
    tokens = _tokenize_bool(expr)
    prec = {"or": 1, "and": 2, "not": 3}
    output: list[str] = []
    ops: list[str] = []
    for tok in tokens:
        if tok in ("True", "False"):
            output.append(tok)
        elif tok == "not":
            ops.append(tok)
        elif tok in ("and", "or"):
            while (ops and ops[-1] != "("
                   and prec[ops[-1]] >= prec[tok]):
                output.append(ops.pop())
            ops.append(tok)
        elif tok == "(":
            ops.append(tok)
        elif tok == ")":
            while ops and ops[-1] != "(":
                output.append(ops.pop())
            if not ops:
                raise ValueError("unbalanced parentheses")
            ops.pop()
    while ops:
        top = ops.pop()
        if top == "(":
            raise ValueError("unbalanced parentheses")
        output.append(top)
    stack: list[bool] = []
    for tok in output:
        if tok == "True":
            stack.append(True)
        elif tok == "False":
            stack.append(False)
        elif tok == "not":
            if not stack:
                raise ValueError("not without operand")
            stack.append(not stack.pop())
        else:
            if len(stack) < 2:
                raise ValueError(f"{tok} without two operands")
            rhs, lhs = stack.pop(), stack.pop()
            stack.append((lhs and rhs) if tok == "and" else (lhs or rhs))
    if len(stack) != 1:
        raise ValueError("invalid boolean expression")
    return stack[0]


def _bool_expr_line(prompt: str) -> str:
    for line in prompt.splitlines():
        stripped = line.strip()
        if not stripped or stripped.lower().startswith(("answer", "end with")):
            continue
        if (re.search(r"\b(?:True|False)\b", stripped)
                and re.search(r"\b(?:and|or|not)\b", stripped)):
            return re.sub(r"\s+is\s*$", "", stripped).strip()
    raise ValueError("no boolean expression in prompt")


def _dual_z8_ledger(prompt: str) -> str:
    first = prompt.splitlines()[0]
    initial_m = re.search(r"\bbalance=(-?\d+)", first)
    if not initial_m:
        raise ValueError("missing initial balance")
    initial = int(initial_m.group(1))
    question_m = re.search(r"question=([A-Za-z0-9_]+)", first)
    question = question_m.group(1) if question_m else "final_balance"
    operations: list[tuple[str, int]] = []
    for chunk in first.split(";"):
        m = re.fullmatch(r"\s*(DEPOSIT|WITHDRAW)\s+(-?\d+)\s*", chunk)
        if m:
            operations.append((m.group(1), int(m.group(2))))
    balances = [initial]
    for op, amount in operations:
        balances.append(balances[-1] + amount if op == "DEPOSIT" else balances[-1] - amount)
    if question == "final_balance":
        return str(balances[-1])
    m = re.fullmatch(r"balance_after_step_(\d+)", question)
    if not m:
        raise ValueError(f"unknown question: {question}")
    step = int(m.group(1))
    if step < 0 or step >= len(balances):
        raise ValueError("step out of range")
    return str(balances[step])


def _dual_z4_kv_arith(prompt: str) -> str:
    first = prompt.splitlines()[0]
    fields: dict[str, Fraction] = {}
    compute = ""
    for chunk in first.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        if chunk.startswith("compute="):
            compute = chunk[len("compute="):].strip()
        elif "=" in chunk:
            key, value = chunk.split("=", 1)
            fields[key.strip()] = Fraction(value.strip())
    if not compute:
        raise ValueError("missing compute expression")
    value = _eval_arith(compute, fields)
    # Match the canonical six-decimal presentation used by the primary path.
    rounded = float(value)
    return str(round(rounded, 6))


def _dual_ast_boolean(prompt: str) -> str:
    return "True" if _eval_bool(_bool_expr_line(prompt)) else "False"


def _dual_bbh_boolean(prompt: str) -> str:
    expr = _bool_expr_line(prompt)
    return "True" if _eval_bool(expr) else "False"


def _dual_gsm8k(derivation: str) -> str:
    steps = re.findall(r"<<([^=<>]+)=([^<>]+)>>", derivation)
    if not steps:
        raise ValueError("no annotated steps")
    last: Fraction | None = None
    for expr, claimed in steps:
        expected = _eval_arith(expr.strip())
        claimed_value = _eval_arith(claimed.strip().replace(",", ""))
        if expected != claimed_value:
            raise ValueError("annotated step mismatch")
        last = expected
    assert last is not None
    return f"{float(last):g}"


_UNIT_FACTORS: dict[str, tuple[str, Fraction]] = {
    "m": ("length", Fraction(1)),
    "km": ("length", Fraction(1000)),
    "cm": ("length", Fraction(1, 100)),
    "mm": ("length", Fraction(1, 1000)),
    "mi": ("length", Fraction("1609.344")),
    "ft": ("length", Fraction("0.3048")),
    "in": ("length", Fraction("0.0254")),
    "yd": ("length", Fraction("0.9144")),
    "kg": ("mass", Fraction(1)),
    "g": ("mass", Fraction(1, 1000)),
    "mg": ("mass", Fraction(1, 1_000_000)),
    "lb": ("mass", Fraction("0.45359237")),
    "oz": ("mass", Fraction("0.028349523125")),
    "s": ("time", Fraction(1)),
    "min": ("time", Fraction(60)),
    "h": ("time", Fraction(3600)),
    "day": ("time", Fraction(86400)),
}


def _format_fraction6(value: Fraction) -> str:
    scaled = value * 1_000_000
    numerator, denominator = scaled.numerator, scaled.denominator
    sign = -1 if numerator < 0 else 1
    quotient, remainder = divmod(abs(numerator), denominator)
    twice = 2 * remainder
    if twice > denominator or (twice == denominator and quotient % 2 == 1):
        quotient += 1
    if quotient == 0:
        return "0"
    prefix = "-" if sign < 0 else ""
    whole, fraction = divmod(quotient, 1_000_000)
    if fraction == 0:
        return f"{prefix}{whole}"
    return f"{prefix}{whole}.{fraction:06d}".rstrip("0")


def _dual_unit_convert(prompt: str) -> str:
    first = prompt.splitlines()[0]
    fields = dict(re.findall(r"(?<![A-Za-z_])([A-Za-z_]+)=([^\s;]+)", first))
    value = Fraction(fields["value"])
    src = fields["from"].lower()
    dst = fields["to"].lower()
    temps = {"c", "f", "k"}
    if src in temps or dst in temps:
        if src not in temps or dst not in temps:
            raise ValueError("temperature unit mismatch")
        if src == "c":
            celsius = value
        elif src == "f":
            celsius = (value - 32) * Fraction(5, 9)
        else:
            celsius = value - Fraction("273.15")
        if dst == "c":
            result = celsius
        elif dst == "f":
            result = celsius * Fraction(9, 5) + 32
        else:
            result = celsius + Fraction("273.15")
    else:
        if src not in _UNIT_FACTORS or dst not in _UNIT_FACTORS:
            raise ValueError("unknown unit")
        if _UNIT_FACTORS[src][0] != _UNIT_FACTORS[dst][0]:
            raise ValueError("incompatible units")
        result = value * _UNIT_FACTORS[src][1] / _UNIT_FACTORS[dst][1]
    return _format_fraction6(result)


def _parse_iso_date(text: str) -> tuple[int, int, int]:
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", text.strip())
    if not m:
        raise ValueError(f"invalid date: {text!r}")
    year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    ordinal = _days_from_civil(year, month, day)
    if _civil_from_days(ordinal) != (year, month, day):
        raise ValueError(f"invalid calendar date: {text!r}")
    return year, month, day


def _days_from_civil(year: int, month: int, day: int) -> int:
    if not (1 <= month <= 12 and 1 <= day <= 31):
        raise ValueError("date field out of range")
    y = year - (1 if month <= 2 else 0)
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    doy = (153 * (month + (-3 if month > 2 else 9)) + 2) // 5 + day - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _civil_from_days(days: int) -> tuple[int, int, int]:
    z = days + 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    year = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    day = doy - (153 * mp + 2) // 5 + 1
    month = mp + (3 if mp < 10 else -9)
    year += 1 if month <= 2 else 0
    return year, month, day


def _dual_date_arith(prompt: str) -> str:
    first = prompt.splitlines()[0]
    fields = dict(re.findall(r"([A-Za-z_]+)=([^\s;]+)", first))
    start_ordinal = _days_from_civil(*_parse_iso_date(fields["start"]))
    op = fields["op"]
    if op == "days_between":
        end_ordinal = _days_from_civil(*_parse_iso_date(fields["end"]))
        return str(end_ordinal - start_ordinal)
    if op not in ("add_days", "sub_days"):
        raise ValueError(f"unknown op: {op}")
    delta = int(fields["value"])
    if op == "sub_days":
        delta = -delta
    year, month, day = _civil_from_days(start_ordinal + delta)
    return f"{year:04d}-{month:02d}-{day:02d}"


def _flatten_json(value: Any, path: str, out: dict[str, Any]) -> None:
    if path:
        out[path] = value
    if isinstance(value, dict):
        for key, child in value.items():
            _flatten_json(child, f"{path}.{key}" if path else str(key), out)
    elif isinstance(value, list):
        for index, child in enumerate(value):
            _flatten_json(child, f"{path}.{index}" if path else str(index), out)


def _dual_json_query(prompt: str) -> str:
    lines = [ln.strip() for ln in prompt.splitlines() if ln.strip()]
    first = lines[0]
    path_m = re.search(r"(?:^|\s)path=([^\s;]+)", first)
    if not path_m:
        raise ValueError("missing path")
    path = path_m.group(1)
    raw = ""
    for line in lines[1:]:
        if line.startswith("json:"):
            raw = line[len("json:"):].strip()
            break
    if not raw:
        raise ValueError("missing json payload")
    document = json.loads(raw)
    flat: dict[str, Any] = {}
    _flatten_json(document, "", flat)
    if path not in flat:
        raise ValueError("path not found")
    return json.dumps(flat[path], sort_keys=True, separators=(",", ":"),
                      ensure_ascii=False)


def _dual_py_ast_eval(prompt: str) -> str:
    first = prompt.splitlines()[0]
    if "expr=" in first:
        expr = first.partition("expr=")[2].strip()
    else:
        fields = dict(re.findall(r"([A-Za-z_]+)=([^\s;]+)", first))
        expr = fields.get("expr", "")
    if not expr:
        raise ValueError("missing expression")
    value = _eval_arith(expr)
    return _format_fraction6(value)


_DUAL_REGEX_PATTERNS = {
    "integer": r"-?\d+",
    "iso_date": r"\d{4}-\d{2}-\d{2}",
    "hex_color": r"#[0-9a-fA-F]{6}\b",
    "email": r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}",
    "word": r"[A-Za-z]{4,}",
}


def _dual_regex_extract(prompt: str) -> str:
    first = prompt.splitlines()[0]
    fields = dict(re.findall(r"([A-Za-z_]+)=([^\s;]+)", first))
    pattern_id = fields.get("pattern", "")
    if pattern_id not in _DUAL_REGEX_PATTERNS:
        raise ValueError("unknown pattern")
    text = first.partition("text=")[2].strip() if "text=" in first else ""
    matches = [m.group(0) for m in re.finditer(_DUAL_REGEX_PATTERNS[pattern_id], text)]
    return ",".join(matches) if matches else "NONE"


def _split_top_level(text: str, separator: str = ",") -> list[str]:
    parts: list[str] = []
    depth = 0
    quoted = False
    start = 0
    for index, char in enumerate(text):
        if char == "'":
            quoted = not quoted
        elif not quoted and char == "(":
            depth += 1
        elif not quoted and char == ")":
            depth -= 1
        elif not quoted and depth == 0 and char == separator:
            parts.append(text[start:index].strip())
            start = index + 1
    parts.append(text[start:].strip())
    return [part for part in parts if part]


def _sql_literal(text: str) -> Any:
    stripped = text.strip()
    if len(stripped) >= 2 and stripped[0] == stripped[-1] == "'":
        return stripped[1:-1]
    if re.fullmatch(r"-?\d+", stripped):
        return int(stripped)
    if re.fullmatch(r"-?\d+\.\d+", stripped):
        return float(stripped)
    raise ValueError(f"unsupported literal: {text!r}")


def _like_match(value: Any, pattern: str) -> bool:
    regex = "^" + re.escape(str(value)).replace("%", ".*") + "$"
    return re.fullmatch(regex, str(pattern)) is not None


def _dual_sql_query(prompt: str) -> str:
    lines = [line.strip() for line in prompt.splitlines() if line.strip()]
    first = lines[0]
    table_m = re.search(r"(?<![A-Za-z_])table=([A-Za-z_][A-Za-z0-9_]*)", first)
    if not table_m:
        raise ValueError("missing table")
    rows_raw = next((ln[len("rows:"):].strip() for ln in lines[1:]
                     if ln.startswith("rows:")), "")
    query = next((ln[len("query:"):].strip() for ln in lines[1:]
                  if ln.startswith("query:")), "")
    if not rows_raw or not query or ";" in query:
        raise ValueError("invalid SQL prompt")
    rows = json.loads(rows_raw)
    if not isinstance(rows, list) or not rows:
        raise ValueError("no table rows")
    m = re.match(
        r"(?is)^\s*SELECT\s+(?P<select>.+?)\s+FROM\s+"
        r"(?P<table>[A-Za-z_][A-Za-z0-9_]*)"
        r"(?:\s+WHERE\s+(?P<where>.+?))?"
        r"(?:\s+GROUP\s+BY\s+(?P<group>[A-Za-z_][A-Za-z0-9_]*))?"
        r"(?:\s+ORDER\s+BY\s+(?P<order>.+?))?"
        r"(?:\s+LIMIT\s+(?P<limit>\d+))?\s*$",
        query,
    )
    if not m or m.group("table") != table_m.group(1):
        raise ValueError("unsupported SQL query")
    select_items: list[dict[str, Any]] = []
    for raw_item in _split_top_level(m.group("select")):
        agg = re.fullmatch(
            r"(?i)(COUNT|SUM|MIN|MAX|AVG)\(\s*(\*|[A-Za-z_][A-Za-z0-9_]*)\s*\)"
            r"(?:\s+AS\s+([A-Za-z_][A-Za-z0-9_]*))?",
            raw_item,
        )
        if agg:
            select_items.append({
                "kind": "agg", "func": agg.group(1).upper(), "column": agg.group(2),
                "alias": agg.group(3) or f"{agg.group(1).lower()}({agg.group(2)})",
            })
            continue
        col = re.fullmatch(
            r"(?i)([A-Za-z_][A-Za-z0-9_]*)(?:\s+AS\s+([A-Za-z_][A-Za-z0-9_]*))?",
            raw_item,
        )
        if not col:
            raise ValueError(f"unsupported select item: {raw_item!r}")
        select_items.append({
            "kind": "col", "column": col.group(1), "alias": col.group(2) or col.group(1),
        })

    filtered = list(rows)
    where = m.group("where")
    if where:
        cond = re.fullmatch(
            r"(?is)([A-Za-z_][A-Za-z0-9_]*)\s*(>=|<=|!=|<>|=|>|<|LIKE)\s*(.+)",
            where.strip(),
        )
        if not cond:
            raise ValueError(f"unsupported WHERE: {where!r}")
        column, op, raw_value = cond.group(1), cond.group(2).upper(), cond.group(3)
        value = _sql_literal(raw_value)

        def keep(row: dict[str, Any]) -> bool:
            actual = row[column]
            if op == "LIKE":
                return _like_match(value, str(actual))
            if op == "=":
                return actual == value
            if op in ("!=", "<>"):
                return actual != value
            if op == ">=":
                return actual >= value
            if op == "<=":
                return actual <= value
            if op == ">":
                return actual > value
            return actual < value

        filtered = [row for row in filtered if keep(row)]

    group_column = m.group("group")
    has_agg = any(item["kind"] == "agg" for item in select_items)
    grouped: list[list[dict[str, Any]]]
    if group_column:
        buckets: dict[Any, list[dict[str, Any]]] = {}
        for row in filtered:
            buckets.setdefault(row[group_column], []).append(row)
        grouped = [buckets[key] for key in sorted(buckets)]
    elif has_agg:
        grouped = [filtered]
    else:
        grouped = None

    def aggregate(func: str, column: str, group: list[dict[str, Any]]) -> Any:
        if func == "COUNT":
            return len(group) if column == "*" else sum(
                1 for row in group if row.get(column) is not None
            )
        values = [row[column] for row in group if row.get(column) is not None]
        if not values:
            return None
        if func == "SUM":
            return sum(values)
        if func == "MIN":
            return min(values)
        if func == "MAX":
            return max(values)
        return sum(values) / len(values)

    result_pairs: list[tuple[list[Any], dict[str, Any]]] = []
    if grouped is None:
        for row in filtered:
            payload = [row[item["column"]] for item in select_items]
            named = {item["alias"]: row[item["column"]] for item in select_items}
            named.update({item["column"]: row[item["column"]] for item in select_items})
            result_pairs.append((payload, named))
    else:
        for group in grouped:
            if group_column and not group:
                continue
            payload: list[Any] = []
            named: dict[str, Any] = {}
            for item in select_items:
                if item["kind"] == "agg":
                    value = aggregate(item["func"], item["column"], group)
                else:
                    value = group[0][item["column"]]
                payload.append(value)
                named[item["alias"]] = value
                named.setdefault(item["column"], value)
            result_pairs.append((payload, named))

    order = m.group("order")
    if order:
        terms = []
        for raw_term in _split_top_level(order):
            term = re.fullmatch(
                r"(?i)([A-Za-z_][A-Za-z0-9_]*)(?:\s+(ASC|DESC))?", raw_term
            )
            if not term:
                raise ValueError(f"unsupported ORDER BY term: {raw_term!r}")
            terms.append((term.group(1), (term.group(2) or "ASC").upper() == "DESC"))
        for column, descending in reversed(terms):
            result_pairs.sort(
                key=lambda pair: (pair[1][column] is None, pair[1][column]),
                reverse=descending,
            )
    limit = m.group("limit")
    if limit is not None:
        result_pairs = result_pairs[:int(limit)]
    return json.dumps([payload for payload, _ in result_pairs],
                      separators=(",", ":"), ensure_ascii=False)


def _dual_ip_parse(text: str) -> tuple[int, int]:
    if "." in text and ":" not in text:
        octets = text.split(".")
        if len(octets) != 4 or any(not re.fullmatch(r"\d{1,3}", part) for part in octets):
            raise ValueError("invalid IPv4 address")
        values = [int(part) for part in octets]
        if any(value < 0 or value > 255 for value in values):
            raise ValueError("IPv4 octet out of range")
        number = 0
        for value in values:
            number = (number << 8) | value
        return 4, number
    if ":" in text and "." not in text and "%" not in text:
        if text.count("::") > 1:
            raise ValueError("invalid IPv6 address")
        if "::" in text:
            left, right = text.split("::")
            left_groups = left.split(":") if left else []
            right_groups = right.split(":") if right else []
            if len(left_groups) + len(right_groups) > 7:
                raise ValueError("invalid IPv6 compression")
            groups = (left_groups + ["0"] * (8 - len(left_groups) - len(right_groups))
                      + right_groups)
        else:
            groups = text.split(":")
            if len(groups) != 8:
                raise ValueError("IPv6 must have eight groups")
        number = 0
        for group in groups:
            if not re.fullmatch(r"[0-9a-fA-F]{1,4}", group):
                raise ValueError("invalid IPv6 group")
            number = (number << 16) | int(group, 16)
        return 6, number
    raise ValueError("invalid IP address")


def _dual_ip_format(version: int, value: int) -> str:
    if version == 4:
        return ".".join(str((value >> shift) & 255) for shift in (24, 16, 8, 0))
    if version != 6 or value < 0 or value >= 2 ** 128:
        raise ValueError("invalid IPv6 integer")
    groups = [(value >> shift) & 0xFFFF for shift in range(112, -1, -16)]
    best_start, best_len = -1, 0
    current_start, current_len = -1, 0
    for index, group in enumerate(groups):
        if group == 0:
            if current_len == 0:
                current_start = index
            current_len += 1
            if current_len > best_len:
                best_start, best_len = current_start, current_len
        else:
            current_len = 0
    if best_len < 2:
        return ":".join(f"{group:x}" for group in groups)
    left = ":".join(f"{group:x}" for group in groups[:best_start])
    right = ":".join(f"{group:x}" for group in groups[best_start + best_len:])
    if not left and not right:
        return "::"
    if not left:
        return "::" + right
    if not right:
        return left + "::"
    return left + "::" + right


def _dual_parse_cidr(text: str, *, with_prefix: bool) -> tuple[int, int, int] | tuple[int, int]:
    if with_prefix:
        if "/" not in text:
            raise ValueError("missing CIDR prefix")
        address_text, prefix_text = text.split("/", 1)
        version, address = _dual_ip_parse(address_text)
        prefix = int(prefix_text)
        bits = 32 if version == 4 else 128
        if prefix < 0 or prefix > bits:
            raise ValueError("prefix out of range")
        return version, address, prefix
    return _dual_ip_parse(text)


def _network_bounds(version: int, address: int, prefix: int) -> tuple[int, int, int]:
    bits = 32 if version == 4 else 128
    host_bits = bits - prefix
    mask = ((1 << bits) - 1) ^ ((1 << host_bits) - 1)
    network = address & mask
    broadcast = network | ((1 << host_bits) - 1)
    return network, broadcast, bits


def _dual_cidr_arith(prompt: str) -> str:
    first = prompt.splitlines()[0]
    fields = dict(re.findall(r"([A-Za-z_]+)=([^\s;]+)", first))
    op = fields.get("op", "")
    if op in ("network", "broadcast", "prefix", "num_addresses"):
        version, address, prefix = _dual_parse_cidr(fields["cidr"], with_prefix=True)
        network, broadcast, bits = _network_bounds(version, address, prefix)
        if op == "network":
            return _dual_ip_format(version, network)
        if op == "broadcast":
            return _dual_ip_format(version, broadcast)
        if op == "prefix":
            return str(prefix)
        return str(1 << (bits - prefix))
    if op == "contains":
        cidr_version, cidr_address, prefix = _dual_parse_cidr(
            fields["cidr"], with_prefix=True
        )
        ip_version, ip_address = _dual_parse_cidr(fields["ip"], with_prefix=False)
        if ip_version != cidr_version:
            return "False"
        network, broadcast, _ = _network_bounds(cidr_version, cidr_address, prefix)
        return str(network <= ip_address <= broadcast)
    if op == "overlaps":
        a_version, a_address, a_prefix = _dual_parse_cidr(fields["a"], with_prefix=True)
        b_version, b_address, b_prefix = _dual_parse_cidr(fields["b"], with_prefix=True)
        if a_version != b_version:
            return "False"
        a_net, a_bc, _ = _network_bounds(a_version, a_address, a_prefix)
        b_net, b_bc, _ = _network_bounds(b_version, b_address, b_prefix)
        return str(a_net <= b_bc and b_net <= a_bc)
    if op == "ip_to_int":
        _, address = _dual_parse_cidr(fields["ip"], with_prefix=False)
        return str(address)
    if op == "int_to_ip":
        value = int(fields["value"])
        version = int(fields.get("version", "4"))
        return _dual_ip_format(version, value)
    if op == "ip_version":
        version, _ = _dual_parse_cidr(fields["ip"], with_prefix=False)
        return str(version)
    raise ValueError(f"unknown op: {op}")


_CALENDAR_NAMES = [
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
    "Sunday",
]
_CALENDAR_NAME_INDEX = {name.lower(): i for i, name in enumerate(_CALENDAR_NAMES)}


def _dual_calendar_civil_to_days(year: int, month: int, day: int) -> int:
    y = year - (1 if month <= 2 else 0)
    era = (y if y >= 0 else y - 399) // 400
    yoe = y - era * 400
    shifted_month = month - 3 if month > 2 else month + 9
    doy = (153 * shifted_month + 2) // 5 + day - 1
    doe = yoe * 365 + yoe // 4 - yoe // 100 + doy
    return era * 146097 + doe - 719468


def _dual_calendar_days_to_civil(days: int) -> tuple[int, int, int]:
    z = days + 719468
    era = (z if z >= 0 else z - 146096) // 146097
    doe = z - era * 146097
    yoe = (doe - doe // 1460 + doe // 36524 - doe // 146096) // 365
    year = yoe + era * 400
    doy = doe - (365 * yoe + yoe // 4 - yoe // 100)
    mp = (5 * doy + 2) // 153
    day = doy - (153 * mp + 2) // 5 + 1
    month = mp + (3 if mp < 10 else -9)
    if month <= 2:
        year += 1
    return year, month, day


def _dual_calendar_month_days(year: int, month: int) -> int:
    if not (1 <= year <= 9999) or not (1 <= month <= 12):
        raise ValueError("year or month out of range")
    if month == 2:
        leap = year % 4 == 0 and (year % 100 != 0 or year % 400 == 0)
        return 29 if leap else 28
    if month in (4, 6, 9, 11):
        return 30
    return 31


def _dual_calendar_parse_date(text: str) -> tuple[int, int, int]:
    m = re.fullmatch(r"(\d{4})-(\d{2})-(\d{2})", str(text).strip())
    if not m:
        raise ValueError("invalid date")
    year, month, day = int(m.group(1)), int(m.group(2)), int(m.group(3))
    if not (1 <= year <= 9999) or not (1 <= month <= 12):
        raise ValueError("date out of range")
    if day < 1 or day > _dual_calendar_month_days(year, month):
        raise ValueError("day out of range")
    return year, month, day


def _dual_calendar_format_date(year: int, month: int, day: int) -> str:
    if not (1 <= year <= 9999):
        raise ValueError("year out of range")
    _dual_calendar_month_days(year, month)
    if day < 1 or day > _dual_calendar_month_days(year, month):
        raise ValueError("day out of range")
    return f"{year:04d}-{month:02d}-{day:02d}"


def _dual_calendar_weekday_index(text: str) -> int:
    key = str(text).strip().lower()
    if key not in _CALENDAR_NAME_INDEX:
        raise ValueError("invalid weekday")
    return _CALENDAR_NAME_INDEX[key]


def _dual_calendar_month_shift(date_text: str, months: int) -> str:
    year, month, day = _dual_calendar_parse_date(date_text)
    total = year * 12 + (month - 1) + months
    year, month_zero = divmod(total, 12)
    month = month_zero + 1
    if not (1 <= year <= 9999):
        raise ValueError("shifted year out of range")
    day = min(day, _dual_calendar_month_days(year, month))
    return _dual_calendar_format_date(year, month, day)


def _dual_calendar_arith(prompt: str) -> str:
    lines = prompt.splitlines()
    first = lines[0] if lines else ""
    fields = dict(re.findall(r"([A-Za-z_]+)=([^\s;]+)", first))
    op = fields.get("op", "")
    if op == "weekday":
        year, month, day = _dual_calendar_parse_date(fields["date"])
        days = _dual_calendar_civil_to_days(year, month, day)
        return _CALENDAR_NAMES[(days + 3) % 7]
    if op == "month_days":
        year, month = int(fields["year"]), int(fields["month"])
        return str(_dual_calendar_month_days(year, month))
    if op == "add_business_days":
        year, month, day = _dual_calendar_parse_date(fields["start"])
        days = int(fields["days"])
        if abs(days) > 10000:
            raise ValueError("business days out of range")
        current = _dual_calendar_civil_to_days(year, month, day)
        step = 1 if days >= 0 else -1
        remaining = abs(days)
        while remaining > 0:
            current += step
            if (current + 3) % 7 < 5:
                remaining -= 1
        return _dual_calendar_format_date(*_dual_calendar_days_to_civil(current))
    if op == "next_weekday":
        year, month, day = _dual_calendar_parse_date(fields["date"])
        current_days = _dual_calendar_civil_to_days(year, month, day)
        target = _dual_calendar_weekday_index(fields["weekday"])
        current_weekday = (current_days + 3) % 7
        delta = (target - current_weekday) % 7
        if delta == 0:
            delta = 7
        return _dual_calendar_format_date(
            *_dual_calendar_days_to_civil(current_days + delta)
        )
    if op == "nth_weekday":
        year, month = int(fields["year"]), int(fields["month"])
        target = _dual_calendar_weekday_index(fields["weekday"])
        n = int(fields["n"])
        if n < 1:
            raise ValueError("nth weekday must be positive")
        first_days = _dual_calendar_civil_to_days(year, month, 1)
        offset = (target - (first_days + 3) % 7) % 7
        day = 1 + offset + 7 * (n - 1)
        if day > _dual_calendar_month_days(year, month):
            raise ValueError("nth weekday out of month")
        return _dual_calendar_format_date(year, month, day)
    if op == "month_shift":
        return _dual_calendar_month_shift(fields["date"], int(fields["months"]))
    if op == "recurrence":
        start = _dual_calendar_parse_date(fields["start"])
        rule = fields["rule"].strip().lower()
        interval = int(fields.get("interval", "1"))
        count = int(fields["count"])
        if rule not in {"daily", "weekly", "monthly", "yearly"}:
            raise ValueError("invalid recurrence rule")
        if not (1 <= interval <= 1000) or not (1 <= count <= 100):
            raise ValueError("recurrence bounds")
        start_days = _dual_calendar_civil_to_days(*start)
        dates: list[str] = []
        for index in range(count):
            if rule == "daily":
                dates.append(_dual_calendar_format_date(
                    *_dual_calendar_days_to_civil(start_days + interval * index)
                ))
            elif rule == "weekly":
                dates.append(_dual_calendar_format_date(
                    *_dual_calendar_days_to_civil(
                        start_days + 7 * interval * index
                    )
                ))
            elif rule == "monthly":
                dates.append(_dual_calendar_month_shift(
                    fields["start"], interval * index
                ))
            else:
                dates.append(_dual_calendar_month_shift(
                    fields["start"], 12 * interval * index
                ))
        return ",".join(dates)
    raise ValueError(f"unknown op: {op!r}")


_DUAL_PATHS = {
    "calendar_arith": _dual_calendar_arith,
    "z8_ledger": _dual_z8_ledger,
    "z4_kv_arith": _dual_z4_kv_arith,
    "ast_boolean": _dual_ast_boolean,
    "bbh_boolean": _dual_bbh_boolean,
    "gsm8k_arith": _dual_gsm8k,
    "unit_convert": _dual_unit_convert,
    "date_arith": _dual_date_arith,
    "json_query": _dual_json_query,
    "py_ast_eval": _dual_py_ast_eval,
    "regex_extract": _dual_regex_extract,
    "sql_query": _dual_sql_query,
    "cidr_arith": _dual_cidr_arith,
}


def dual_answer(core_id: str, prompt: str, *, derivation: str | None = None,
                gold_answer: str | None = None) -> dict[str, Any]:
    handler = _DUAL_PATHS.get(core_id)
    if handler is None:
        return {"solved": False, "reason": "unknown_core", "answer": ""}
    try:
        answer = handler(derivation if core_id == "gsm8k_arith" else prompt)
    except Exception as exc:  # noqa: BLE001 - any dual-path failure abstains
        return {"solved": False, "reason": f"{type(exc).__name__}:{exc}", "answer": ""}
    return {"solved": True, "reason": "dual_core", "answer": str(answer)}


def answers_agree(core_id: str, left: str, right: str) -> bool:
    numeric_tolerance = {
        "z4_kv_arith": 1e-4,
        "gsm8k_arith": 1e-6,
        "unit_convert": 1e-6,
        "py_ast_eval": 1e-6,
    }.get(core_id)
    if numeric_tolerance is not None:
        try:
            a = float(str(left).replace(",", ""))
            b = float(str(right).replace(",", ""))
        except ValueError:
            return str(left).strip() == str(right).strip()
        return abs(a - b) <= numeric_tolerance
    return str(left).strip() == str(right).strip()


def dual_check(core_id: str, prompt: str, *, derivation: str | None = None,
               gold_answer: str | None = None,
               primary_answer: str | None = None) -> dict[str, Any]:
    if core_id in _FORCED_DISAGREEMENT:
        return {
            "agreed": False, "reason": "dual_core_disagreement",
            "primary_answer": primary_answer, "dual_answer": "FORCED_DISAGREEMENT",
            "forced": True,
        }
    result = dual_answer(core_id, prompt, derivation=derivation,
                         gold_answer=gold_answer)
    if not result["solved"]:
        return {
            "agreed": False, "reason": f"dual_core_error:{result['reason']}",
            "primary_answer": primary_answer, "dual_answer": result.get("answer", ""),
        }
    dual = str(result["answer"])
    if primary_answer is not None and not answers_agree(core_id, str(primary_answer), dual):
        return {
            "agreed": False, "reason": "dual_core_disagreement",
            "primary_answer": primary_answer, "dual_answer": dual,
        }
    return {
        "agreed": True, "reason": "dual_core_agreed",
        "primary_answer": primary_answer, "dual_answer": dual,
    }


__all__ = [
    "answers_agree", "clear_forced_disagreement", "dual_answer", "dual_check",
    "force_disagreement",
]
