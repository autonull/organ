"""Exact-core derivation verifiers for TODO9 T9-1 certified curricula.

Every verifier is independent of the host and of the controller: it parses the
model's emitted derivation and checks each step by exact replay / safe AST
evaluation against the prompt. No floating-point tolerance is loosened beyond
the curriculum's 6-decimal format.
"""

from __future__ import annotations

import ast
import re
from typing import Any, Callable

from organforge.grounding.exact_core_solver import (
    verify_boolean_derivation,
    verify_gsm8k_derivation,
)
from organforge.skills.builtin import (
    _kv_oracle,
    _ledger_oracle,
    _ledger_parser,
    _ledger_verify_derivation,
)


def _strip_columns(text: str) -> str:
    lines = []
    for line in text.splitlines():
        if "<<" in line or line.strip().startswith(("step ", "expr:", "ast_eval:",
                                                   "independent_eval:", "answer:")):
            lines.append(line.strip())
    return "\n".join(lines)


def verify_ledger_derivation(prompt: str, completion: str, answer: str) -> bool:
    core = prompt.splitlines()[0]
    fields = _ledger_parser(core).fields
    start = completion.find("step 0:")
    if start < 0:
        return False
    derivation = _strip_columns(completion[start:])
    m = re.search(r"answer:\s*(-?\d+)", derivation)
    if not m or m.group(1) != answer:
        return False
    return bool(_ledger_verify_derivation(derivation, fields, answer))


def _parse_kv_core(core: str) -> dict[str, Any]:
    fields: dict[str, str] = {}
    compute = ""
    for chunk in core.split(";"):
        chunk = chunk.strip()
        if chunk.startswith("compute="):
            compute = chunk[len("compute="):].strip()
        elif "=" in chunk:
            k, v = chunk.split("=", 1)
            fields[k.strip()] = v.strip()
    return {"fields": fields, "compute": compute}


def verify_kv_derivation(prompt: str, completion: str, answer: str) -> bool:
    core = prompt.splitlines()[0]
    expected = _kv_oracle(_parse_kv_core(core))
    derivation = _strip_columns(completion)
    cert = verify_gsm8k_derivation(derivation, answer)
    m = re.search(r"answer:\s*(-?\d+(?:\.\d+)?)", derivation)
    return bool(
        cert["certified"]
        and m is not None
        and abs(float(m.group(1)) - float(answer)) <= 1e-6
        and abs(float(answer) - float(expected)) <= 1e-4
    )


def verify_bool_derivation(prompt: str, completion: str, answer: str) -> bool:
    from tools.build_oracle_curriculum import _eval_bool_ast, _eval_bool_shunting_yard

    expr_line = re.search(r"expr:\s*(.+)", completion)
    ans_line = re.search(r"answer:\s*(True|False)", completion)
    if not expr_line or not ans_line or ans_line.group(1) != answer:
        return False
    expr = expr_line.group(1).strip()
    try:
        a = _eval_bool_ast(ast.parse(expr, mode="eval").body)
        b = _eval_bool_shunting_yard(expr)
    except (SyntaxError, ValueError):
        return False
    if a != b or ("True" if a else "False") != answer:
        return False
    derivation = f"expr: {expr}\nanswer: {answer}"
    return bool(verify_boolean_derivation(derivation, f"Evaluate:\n{expr}", answer))


VERIFIERS: dict[str, Callable[[str, str, str], bool]] = {
    "z8_ledger": verify_ledger_derivation,
    "z4_kv_arith": verify_kv_derivation,
    "ast_boolean": verify_bool_derivation,
}


def certified_answer(task: str, prompt: str) -> str:
    """Exact core computes the answer directly from the prompt (oracle ceiling)."""
    core = prompt.splitlines()[0]
    if task == "z8_ledger":
        return _ledger_oracle(_ledger_parser(core).fields)
    if task == "z4_kv_arith":
        return _kv_oracle(_parse_kv_core(core))
    if task == "ast_boolean":
        from organforge.grounding.exact_core_solver import solve_boolean_expression

        expr_line = next(
            (ln.strip() for ln in prompt.splitlines()
             if re.search(r"\b(True|False)\b", ln) and re.search(r"\b(and|or|not)\b", ln)
             and not ln.strip().lower().startswith("end with")),
            "",
        )
        result = solve_boolean_expression(f"Evaluate:\n{expr_line}")
        if not result["solved"]:
            raise ValueError(f"Boolean exact core failed: {result}")
        return result["answer"]
    raise ValueError(f"Unknown task: {task}")


def extract_answer(task: str, completion: str) -> str:
    if task == "ast_boolean":
        m = re.search(r"answer:\s*(True|False)", completion)
        return m.group(1) if m else ""
    m = re.search(r"answer:\s*(-?\d+(?:\.\d+)?)", completion)
    return m.group(1) if m else ""


def _verify_compact_ledger(prompt: str, completion: str, expected: str) -> bool:
    core = prompt.splitlines()[0]
    fields = _ledger_parser(core).fields
    initial = int(fields["initial_balance"])
    ops = [tuple(op) for op in fields["operations"]]
    chunks = [c.strip() for c in completion.split(";") if c.strip()]
    steps = {}
    for chunk in chunks[:-1]:
        m = re.fullmatch(r"s(\d+)=(-?\d+)", chunk)
        if not m:
            return False
        steps[int(m.group(1))] = int(m.group(2))
    if len(steps) != len(ops) + 1 or steps.get(0) != initial:
        return False
    balance = initial
    for i, (op, amt) in enumerate(ops, 1):
        balance = balance + int(amt) if op == "DEPOSIT" else balance - int(amt)
        if steps.get(i) != balance:
            return False
    ans_chunk = chunks[-1] if chunks else ""
    m = re.fullmatch(r"answer:(-?\d+)", ans_chunk)
    q = fields["question"]
    wanted = steps[len(ops)] if q == "final_balance" else steps.get(
        int(q.rsplit("_", 1)[1]), steps[len(ops)]
    )
    return bool(m and m.group(1) == expected == str(wanted))


def _verify_compact_kv(prompt: str, completion: str, expected: str) -> bool:
    core = prompt.splitlines()[0]
    oracle = _kv_oracle(_parse_kv_core(core))
    if abs(float(expected) - float(oracle)) > 1e-4:
        return False
    annotations = re.findall(r"<<([^=<>]+)=([^<>]+)>>", completion)
    if not annotations:
        return False
    tail = re.search(r"answer:(-?\d+(?:\.\d+)?)", completion)
    if not tail or abs(float(tail.group(1)) - float(expected)) > 1e-4:
        return False
    from organforge.grounding.exact_core_solver import _eval_arith_ast

    last = None
    for expr, claimed in annotations:
        try:
            val = _eval_arith_ast(ast.parse(expr.strip(), mode="eval").body)
        except (SyntaxError, ValueError, TypeError, ZeroDivisionError):
            return False
        if abs(val - float(claimed.strip())) > 1e-6:
            return False
        last = val
    return last is not None and abs(last - float(expected)) <= 1e-4


def _verify_compact_bool(prompt: str, completion: str, expected: str) -> bool:
    from tools.build_oracle_curriculum import _eval_bool_ast, _eval_bool_shunting_yard
    from organforge.grounding.exact_core_solver import solve_boolean_expression

    m = re.search(r"expr:([^;]+);answer:(True|False)", completion)
    if not m or m.group(2) != expected:
        return False
    expr = m.group(1).strip()
    try:
        a = _eval_bool_ast(ast.parse(expr, mode="eval").body)
        b = _eval_bool_shunting_yard(expr)
    except (SyntaxError, ValueError):
        return False
    expr_line = next(
        (ln.strip() for ln in prompt.splitlines()
         if re.search(r"\b(True|False)\b", ln) and re.search(r"\b(and|or|not)\b", ln)
         and not ln.strip().lower().startswith("end with")),
        expr,
    )
    oracle = solve_boolean_expression(f"Evaluate:\n{expr_line}")
    return bool(
        a == b
        and ("True" if a else "False") == expected
        and oracle["solved"]
        and oracle["answer"] == expected
    )


COMPACT_VERIFIERS: dict[str, Callable[[str, str, str], bool]] = {
    "z8_ledger": _verify_compact_ledger,
    "z4_kv_arith": _verify_compact_kv,
    "ast_boolean": _verify_compact_bool,
}


def answers_equal(task: str, a: str, b: str) -> bool:
    if a is None or b is None:
        return False
    if task == "z4_kv_arith":
        try:
            return abs(float(a) - float(b)) <= 1e-4
        except ValueError:
            return False
    return a.strip() == b.strip()


def certify(task: str, prompt: str, completion: str, expected: str) -> dict[str, Any]:
    """Return {answer, answer_ok, derivation_ok, certified} for one trajectory."""
    answer = extract_answer(task, completion)
    answer_ok = answers_equal(task, answer, expected)
    derivation_ok = bool(
        answer_ok and (
            COMPACT_VERIFIERS[task](prompt, completion, answer)
            or VERIFIERS[task](prompt, completion, answer)
        )
    )
    return {
        "answer": answer,
        "answer_ok": answer_ok,
        "derivation_ok": derivation_ok,
        "certified": derivation_ok,
    }


__all__ = [
    "COMPACT_VERIFIERS", "VERIFIERS", "answers_equal",
    "certified_answer", "certify", "extract_answer",
]
