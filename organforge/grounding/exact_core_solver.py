"""Certified exact-core solvers for algorithmic fallbacks (TODO8 T5).

Independent stdlib execution paths, never host mutations:

- `solve_boolean_expression`: parses BBH `boolean_expressions` prompts and
  evaluates the expression with two independent evaluators (AST interpreter
  and shunting-yard truth evaluator), requiring agreement + derivation check.
- `verify_gsm8k_derivation`: certifies the annotated `<<expr=result>>` steps
  of a GSM8K rationale with a safe arithmetic AST evaluator and checks the
  final `####` answer against the certified calculation.
"""
from __future__ import annotations

import ast
import operator
import re
from typing import Any

_BOOL_OPS = {
    ast.And: operator.and_,
    ast.Or: operator.or_,
}
_BOOL_UNARY = {ast.Not: operator.not_}
_ARITH_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
    ast.FloorDiv: operator.floordiv,
    ast.Mod: operator.mod,
    ast.Pow: operator.pow,
}
_ARITH_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _eval_bool_ast(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant) and isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and type(node.op) in _BOOL_UNARY:
        return bool(_BOOL_UNARY[type(node.op)](_eval_bool_ast(node.operand)))
    if isinstance(node, ast.BoolOp) and type(node.op) in _BOOL_OPS:
        vals = [_eval_bool_ast(v) for v in node.values]
        out = vals[0]
        for v in vals[1:]:
            out = bool(_BOOL_OPS[type(node.op)](out, v))
        return out
    raise ValueError(f"Unsupported boolean AST node: {type(node).__name__}")


def _eval_bool_shunting_yard(expr: str) -> bool:
    """Independent parentheses/operator-precedence evaluator (no Python eval)."""
    tokens = re.findall(r"\(|\)|\band\b|\bor\b|\bnot\b|\bTrue\b|\bFalse\b", expr)
    if "".join(tokens).replace("and", "").replace("or", "").replace("not", "") \
            .replace("True", "").replace("False", "").replace("(", "").replace(")", ""):
        raise ValueError(f"Non-boolean tokens in expression: {expr!r}")

    def parse_expr(pos: int) -> tuple[bool, int]:
        val, pos = parse_or(pos)
        return val, pos

    def parse_or(pos: int) -> tuple[bool, int]:
        val, pos = parse_and(pos)
        while pos < len(tokens) and tokens[pos] == "or":
            rhs, pos = parse_and(pos + 1)
            val = val or rhs
        return val, pos

    def parse_and(pos: int) -> tuple[bool, int]:
        val, pos = parse_not(pos)
        while pos < len(tokens) and tokens[pos] == "and":
            rhs, pos = parse_not(pos + 1)
            val = val and rhs
        return val, pos

    def parse_not(pos: int) -> tuple[bool, int]:
        if pos < len(tokens) and tokens[pos] == "not":
            val, pos = parse_not(pos + 1)
            return (not val), pos
        return parse_atom(pos)

    def parse_atom(pos: int) -> tuple[bool, int]:
        if pos >= len(tokens):
            raise ValueError("Unexpected end of boolean expression")
        tok = tokens[pos]
        if tok == "(":
            val, end = parse_expr(pos + 1)
            if end >= len(tokens) or tokens[end] != ")":
                raise ValueError("Unbalanced parentheses")
            return val, end + 1
        if tok == "True":
            return True, pos + 1
        if tok == "False":
            return False, pos + 1
        raise ValueError(f"Unexpected token {tok!r}")

    val, end = parse_expr(0)
    if end != len(tokens):
        raise ValueError("Trailing tokens in boolean expression")
    return bool(val)


def extract_boolean_expression(text: str) -> str | None:
    """Extract the BBH boolean expression line from an HF prompt."""
    for line in reversed(text.splitlines()):
        line = line.strip()
        if line.lower().startswith("answer"):
            continue
        if re.search(r"\b(True|False)\b", line) and re.search(r"\b(and|or|not)\b", line):
            return re.sub(r"\s+is\s*$", "", line).strip()
    return None


def solve_boolean_expression(text: str) -> dict[str, Any]:
    """Return certified boolean answer + derivation, or a named failure."""
    expr = extract_boolean_expression(text)
    if expr is None:
        return {"solved": False, "reason": "parse_failed", "answer": "", "derivation": ""}
    try:
        tree = ast.parse(expr, mode="eval")
        a = _eval_bool_ast(tree.body)
        b = _eval_bool_shunting_yard(expr)
        if a != b:
            return {"solved": False, "reason": "evaluator_disagreement",
                    "answer": "", "derivation": ""}
    except (SyntaxError, ValueError, TypeError):
        return {"solved": False, "reason": "eval_failed",
                "answer": "", "derivation": ""}
    answer = "True" if a else "False"
    derivation = f"expr: {expr}\nast_eval: {a}\nindependent_eval: {b}\nanswer: {answer}"
    return {"solved": True, "reason": "exact_core", "answer": answer,
            "derivation": derivation, "expression": expr}


def verify_boolean_derivation(derivation: str, text: str, answer: str) -> bool:
    result = solve_boolean_expression(text)
    return bool(
        result["solved"]
        and result["answer"] == answer
        and f"answer: {answer}" in derivation
    )


def _eval_arith_ast(node: ast.AST) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ARITH_UNARY:
        return float(_ARITH_UNARY[type(node.op)](_eval_arith_ast(node.operand)))
    if isinstance(node, ast.BinOp) and type(node.op) in _ARITH_BINOPS:
        left = _eval_arith_ast(node.left)
        right = _eval_arith_ast(node.right)
        return float(_ARITH_BINOPS[type(node.op)](left, right))
    raise ValueError(f"Unsupported arithmetic AST node: {type(node).__name__}")


def verify_gsm8k_derivation(rationale: str, final_answer: str) -> dict[str, Any]:
    """Certify GSM8K `<<expr=result>>` calculations and final answer."""
    steps = re.findall(r"<<([^=<>]+)=([^<>]+)>>", rationale)
    if not steps:
        return {"certified": False, "reason": "no_annotated_steps", "n_steps": 0}
    checked = []
    for expr, claimed in steps:
        try:
            expected = _eval_arith_ast(ast.parse(expr.strip(), mode="eval").body)
            value = float(str(claimed).strip().replace(",", ""))
        except (SyntaxError, ValueError, TypeError, ZeroDivisionError):
            return {"certified": False, "reason": "arith_error", "n_steps": len(steps)}
        if abs(expected - value) > 1e-6:
            return {"certified": False, "reason": "step_mismatch", "n_steps": len(steps)}
        checked.append((expr.strip(), value))
    try:
        final = float(str(final_answer).strip().replace(",", ""))
    except ValueError:
        return {"certified": False, "reason": "final_parse_failed", "n_steps": len(steps)}
    if abs(final - checked[-1][1]) > 1e-6:
        return {"certified": False, "reason": "final_mismatch", "n_steps": len(steps)}
    derivation = "\n".join(f"{expr} = {val:g}" for expr, val in checked)
    derivation += f"\nanswer: {final:g}"
    return {
        "certified": True,
        "reason": "exact_core_arithmetic",
        "n_steps": len(steps),
        "answer": f"{final:g}",
        "derivation": derivation,
    }


__all__ = [
    "extract_boolean_expression",
    "solve_boolean_expression",
    "verify_boolean_derivation",
    "verify_gsm8k_derivation",
]
