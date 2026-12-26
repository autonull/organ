"""Additional pure-stdlib exact cores with independent replay certifiers (TODO10 §10 N3).

Cores: unit_convert, date_arith, json_query, py_ast_eval, regex_extract.
No network, no host inference, no arbitrary code execution.
"""

from __future__ import annotations

import ast
import datetime
import json
import operator
import re
from decimal import Decimal, InvalidOperation
from fractions import Fraction
from typing import Any

_UNITS: dict[str, tuple[str, Decimal]] = {
    "m": ("length", Decimal("1")),
    "km": ("length", Decimal("1000")),
    "cm": ("length", Decimal("0.01")),
    "mm": ("length", Decimal("0.001")),
    "mi": ("length", Decimal("1609.344")),
    "ft": ("length", Decimal("0.3048")),
    "in": ("length", Decimal("0.0254")),
    "yd": ("length", Decimal("0.9144")),
    "kg": ("mass", Decimal("1")),
    "g": ("mass", Decimal("0.001")),
    "mg": ("mass", Decimal("0.000001")),
    "lb": ("mass", Decimal("0.45359237")),
    "oz": ("mass", Decimal("0.028349523125")),
    "s": ("time", Decimal("1")),
    "min": ("time", Decimal("60")),
    "h": ("time", Decimal("3600")),
    "day": ("time", Decimal("86400")),
}

_PATTERNS = {
    "integer": re.compile(r"-?\d+"),
    "iso_date": re.compile(r"\d{4}-\d{2}-\d{2}"),
    "hex_color": re.compile(r"#[0-9a-fA-F]{6}\b"),
    "email": re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}"),
    "word": re.compile(r"[A-Za-z]{4,}"),
}

_FRAC_BINOPS = {
    ast.Add: operator.add, ast.Sub: operator.sub, ast.Mult: operator.mul,
    ast.Div: operator.truediv, ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod, ast.Pow: operator.pow,
}
_FRAC_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _num(value: str) -> str:
    d = Decimal(value).quantize(Decimal("0.000001"))
    return format(d.normalize(), "f")


def _first_fields(line: str) -> dict[str, str]:
    return dict(re.findall(r"([A-Za-z_]+)=([^\s;]+)", line))


def _unit_convert(prompt: str) -> dict[str, Any]:
    fields = _first_fields(prompt.splitlines()[0])
    try:
        value = Decimal(fields["value"])
        src, dst = fields["from"].lower(), fields["to"].lower()
    except (KeyError, InvalidOperation) as exc:
        return {"solved": False, "reason": f"parse_failed:{type(exc).__name__}"}
    if src in ("c", "f", "k") or dst in ("c", "f", "k"):
        if src not in ("c", "f", "k") or dst not in ("c", "f", "k"):
            return {"solved": False, "reason": "temperature_unit_mismatch"}
        to_c = {"c": lambda x: x, "f": lambda x: (x - 32) * Decimal(5) / Decimal(9),
                "k": lambda x: x - Decimal("273.15")}
        from_c = {"c": lambda x: x, "f": lambda x: x * Decimal(9) / Decimal(5) + 32,
                  "k": lambda x: x + Decimal("273.15")}
        result = from_c[dst](to_c[src](value))
        rule = f"{src}->C-> {dst}"
    else:
        if src not in _UNITS or dst not in _UNITS or _UNITS[src][0] != _UNITS[dst][0]:
            return {"solved": False, "reason": "unknown_or_incompatible_unit"}
        result = value * _UNITS[src][1] / _UNITS[dst][1]
        rule = f"{_UNITS[src][1]}/{_UNITS[dst][1]}"
    answer = _num(result)
    derivation = f"from: {src}\nto: {dst}\nrule: {rule}\nvalue: {answer}\nanswer: {answer}"
    return {"solved": True, "answer": answer, "derivation": derivation, "rule": rule}


def _date_arith(prompt: str) -> dict[str, Any]:
    fields = _first_fields(prompt.splitlines()[0])
    try:
        start = datetime.date.fromisoformat(fields["start"])
        op = fields["op"]
        if op == "days_between":
            end = datetime.date.fromisoformat(fields["end"])
            result = (end - start).days
            answer = str(result)
        elif op in ("add_days", "sub_days"):
            days = int(fields["value"])
            result = start + datetime.timedelta(days=days if op == "add_days" else -days)
            answer = result.isoformat()
        else:
            return {"solved": False, "reason": "unknown_op"}
    except (KeyError, ValueError) as exc:
        return {"solved": False, "reason": f"parse_failed:{type(exc).__name__}"}
    derivation = (
        f"start: {start.isoformat()}\nop: {op}\n"
        f"value: {fields.get('value', fields.get('end', ''))}\n"
        f"result: {result}\nanswer: {answer}"
    )
    return {"solved": True, "answer": answer, "derivation": derivation}


def _json_query(prompt: str) -> dict[str, Any]:
    lines = [ln.strip() for ln in prompt.splitlines() if ln.strip()]
    fields = _first_fields(lines[0])
    raw = next((ln[len("json:"):].strip() for ln in lines[1:] if ln.startswith("json:")), "")
    path = fields.get("path", "")
    try:
        doc = json.loads(raw)
        cur: Any = doc
        for part in path.split(".") if path else []:
            if isinstance(cur, dict) and part in cur:
                cur = cur[part]
            elif isinstance(cur, list) and part.isdigit() and int(part) < len(cur):
                cur = cur[int(part)]
            else:
                return {"solved": False, "reason": "path_not_found"}
        answer = json.dumps(cur, sort_keys=True, separators=(",", ":"), ensure_ascii=False)
    except (ValueError, KeyError, IndexError) as exc:
        return {"solved": False, "reason": f"parse_failed:{type(exc).__name__}"}
    derivation = f"path: {path}\nvalue: {answer}\nanswer: {answer}"
    return {"solved": True, "answer": answer, "derivation": derivation}


def _eval_fraction_ast(node: ast.AST) -> Fraction:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return Fraction(str(node.value))
    if isinstance(node, ast.UnaryOp) and type(node.op) in _FRAC_UNARY:
        return _FRAC_UNARY[type(node.op)](_eval_fraction_ast(node.operand))
    if isinstance(node, ast.BinOp) and type(node.op) in _FRAC_BINOPS:
        left, right = _eval_fraction_ast(node.left), _eval_fraction_ast(node.right)
        if type(node.op) is ast.Pow and abs(right) > 8:
            raise ValueError("exponent too large")
        return _FRAC_BINOPS[type(node.op)](left, right)
    raise ValueError(f"Unsupported AST node: {type(node).__name__}")


def _py_ast_eval(prompt: str) -> dict[str, Any]:
    from organforge.grounding.exact_core_solver import _eval_arith_ast

    first = prompt.splitlines()[0]
    fields = _first_fields(first)
    expr = first.partition("expr=")[2].strip() if "expr=" in first else fields.get("expr", "")
    try:
        tree = ast.parse(expr, mode="eval")
        a = _eval_arith_ast(tree.body)
        b = float(_eval_fraction_ast(tree.body))
        if abs(a - b) > 1e-6:
            return {"solved": False, "reason": "evaluator_disagreement"}
    except (SyntaxError, ValueError, TypeError, ZeroDivisionError, OverflowError) as exc:
        return {"solved": False, "reason": f"eval_failed:{type(exc).__name__}"}
    answer = _num(str(b))
    derivation = (f"expr: {expr}\nast_eval: {_num(str(a))}\n"
                  f"exact_eval: {answer}\nanswer: {answer}")
    return {"solved": True, "answer": answer, "derivation": derivation}


def _regex_extract(prompt: str) -> dict[str, Any]:
    first = prompt.splitlines()[0]
    fields = _first_fields(first)
    pid = fields.get("pattern", "")
    text = first.partition("text=")[2].strip() if "text=" in first else ""
    if pid not in _PATTERNS:
        return {"solved": False, "reason": "unknown_pattern"}
    matches = _PATTERNS[pid].findall(text)
    answer = ",".join(matches) if matches else "NONE"
    derivation = f"pattern: {pid}\nmatches: {','.join(matches)}\nanswer: {answer}"
    return {"solved": True, "answer": answer, "derivation": derivation}


SOLVERS = {
    "unit_convert": _unit_convert,
    "date_arith": _date_arith,
    "json_query": _json_query,
    "py_ast_eval": _py_ast_eval,
    "regex_extract": _regex_extract,
}


def solve(core_id: str, prompt: str) -> dict[str, Any]:
    if core_id not in SOLVERS:
        raise ValueError(f"Unknown extra core: {core_id!r}")
    return SOLVERS[core_id](prompt)


def certify(core_id: str, prompt: str, derivation: str, expected: str) -> dict[str, Any]:
    """Replay the exact solver and verify the derivation steps and answer."""
    res = solve(core_id, prompt)
    base = {"reason": "derivation_rejected", "certified": False, "answer": expected}
    if not res["solved"] or str(res["answer"]).strip() != str(expected).strip():
        return {**base, "reason": "expected_answer_mismatch"}
    lines = {ln.split(":", 1)[0].strip(): ln.split(":", 1)[1].strip()
             for ln in derivation.splitlines() if ":" in ln}
    canonical = res["derivation"]
    expected_lines = {ln.split(":", 1)[0].strip(): ln.split(":", 1)[1].strip()
                      for ln in canonical.splitlines() if ":" in ln}
    ok = (
        lines.get("answer", "") == str(expected).strip()
        and all(lines.get(k) == v for k, v in expected_lines.items())
    )
    return {"reason": "exact_replay_certified" if ok else "derivation_rejected",
            "certified": ok, "answer": str(expected).strip()}


__all__ = ["SOLVERS", "certify", "solve"]
