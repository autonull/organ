#!/usr/bin/env python3
"""Oracle-generated, certified curricula with true OOD depth (TODO9 T9-1).

Generates train/dev (depth <= L) and OOD-depth (depth L+1..L+k) splits for
three exact-core domains: z8_ledger, z4_kv_arith, ast_boolean. Every item
carries a step-by-step derivation and an answer certified by two independent
oracles; leakage audit (id + normalized content overlap) must equal 0.

Pure stdlib, deterministic given seeds.
"""

from __future__ import annotations

import argparse
import ast
import hashlib
import json
import operator
import random
import re
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

_ARITH_BINOPS = {
    ast.Add: operator.add,
    ast.Sub: operator.sub,
    ast.Mult: operator.mul,
    ast.Div: operator.truediv,
}
_ARITH_UNARY = {ast.UAdd: operator.pos, ast.USub: operator.neg}


def _eval_arith_ast(node: ast.AST, env: dict[str, float]) -> float:
    if isinstance(node, ast.Constant) and isinstance(node.value, (int, float)):
        return float(node.value)
    if isinstance(node, ast.Name) and node.id in env:
        return float(env[node.id])
    if isinstance(node, ast.UnaryOp) and type(node.op) in _ARITH_UNARY:
        return float(_ARITH_UNARY[type(node.op)](_eval_arith_ast(node.operand, env)))
    if isinstance(node, ast.BinOp) and type(node.op) in _ARITH_BINOPS:
        left = _eval_arith_ast(node.left, env)
        right = _eval_arith_ast(node.right, env)
        if isinstance(node.op, ast.Div) and right == 0:
            raise ZeroDivisionError
        return float(_ARITH_BINOPS[type(node.op)](left, right))
    raise ValueError(f"Unsupported arithmetic AST node: {type(node).__name__}")


def _eval_bool_ast(node: ast.AST) -> bool:
    if isinstance(node, ast.Constant) and isinstance(node.value, bool):
        return node.value
    if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
        return not _eval_bool_ast(node.operand)
    if isinstance(node, ast.BoolOp):
        vals = [_eval_bool_ast(v) for v in node.values]
        out = vals[0]
        for v in vals[1:]:
            out = (out and v) if isinstance(node.op, ast.And) else (out or v)
        return bool(out)
    raise ValueError(f"Unsupported boolean AST node: {type(node).__name__}")


def _eval_bool_shunting_yard(expr: str) -> bool:
    tokens = re.findall(r"\(|\)|\band\b|\bor\b|\bnot\b|\bTrue\b|\bFalse\b", expr)
    residue = re.sub(r"\s+", "", expr)
    for tok in ("(", ")", "and", "or", "not", "True", "False"):
        residue = residue.replace(tok, "")
    if residue:
        raise ValueError(f"Non-boolean tokens in expression: {expr!r}")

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
            val, end = parse_or(pos + 1)
            if end >= len(tokens) or tokens[end] != ")":
                raise ValueError("Unbalanced parentheses")
            return val, end + 1
        if tok == "True":
            return True, pos + 1
        if tok == "False":
            return False, pos + 1
        raise ValueError(f"Unexpected token {tok!r}")

    val, end = parse_or(0)
    if end != len(tokens):
        raise ValueError("Trailing tokens")
    return bool(val)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


# --------------------------------------------------------------------------- #
# Domain 1: z8_ledger (operation-count depth)
# --------------------------------------------------------------------------- #
def _ledger_item(depth: int, seed: int, idx: int, split: str) -> dict[str, Any]:
    rng = random.Random(seed)
    ops = [[rng.choice(["DEPOSIT", "WITHDRAW"]), rng.randint(1, 50)]
           for _ in range(depth)]
    initial = rng.randint(0, 100)
    question = "final_balance" if rng.random() < 0.7 else f"balance_after_step_{rng.randint(1, depth)}"
    core = f"ledger balance={initial}; " + "; ".join(f"{op} {amt}" for op, amt in ops) + f"; question={question}"
    prompt = f"{core}\nDerive step by step. End with 'answer: <number>'."

    balance = initial
    step_balances = {0: balance}
    lines = [f"step 0: balance={balance} (initial)"]
    for step, (op, amt) in enumerate(ops, 1):
        balance = balance + amt if op == "DEPOSIT" else balance - amt
        step_balances[step] = balance
        lines.append(f"step {step}: {op} {amt} -> balance={balance}")
    if question == "final_balance":
        expected = balance
    else:
        expected = step_balances[int(question.rsplit("_", 1)[1])]
    lines.append(f"answer: {expected}")
    derivation = "\n".join(lines)
    compact = ";".join(f"s{i}={v}" for i, v in step_balances.items()) + f";answer:{expected}"

    # Independent oracle #1: step replay from parsed prompt.
    parsed_ops = []
    parsed_initial = int(re.search(r"balance=(-?\d+)", core).group(1))
    for chunk in core.split(";"):
        parts = chunk.strip().split()
        if len(parts) == 2 and parts[0].upper() in ("DEPOSIT", "WITHDRAW"):
            parsed_ops.append((parts[0].upper(), int(parts[1])))
    replay = parsed_initial
    replay_steps = {0: replay}
    for i, (op, amt) in enumerate(parsed_ops, 1):
        replay = replay + amt if op == "DEPOSIT" else replay - amt
        replay_steps[i] = replay
    answer_1 = str(replay if question == "final_balance"
                   else replay_steps[int(question.rsplit("_", 1)[1])])

    # Independent oracle #2: builtin verifier + derivation replay.
    from organforge.skills.builtin import _ledger_parser, _ledger_verify_derivation

    fields = _ledger_parser(core).fields
    answer_2 = str(expected)
    verified = (
        answer_1 == answer_2
        and _ledger_verify_derivation(derivation, fields, answer_2)
        and all(f"step {i}: balance={v} (initial)" in derivation for i, v in [(0, parsed_initial)])
    )
    if not verified:
        raise RuntimeError(f"Ledger oracle disagreement on seed={seed}, idx={idx}")
    return {
        "id": f"t9_1_ledger_{split}_{seed}_{idx:04d}",
        "task": "z8_ledger",
        "split": split,
        "depth": depth,
        "prompt": prompt,
        "derivation": derivation,
        "compact_derivation": compact,
        "answer": answer_2,
        "oracle_agreement": True,
    }


# --------------------------------------------------------------------------- #
# Domain 2: z4_kv_arith (arithmetic operator depth, <<expr=result>> steps)
# --------------------------------------------------------------------------- #
def _kv_item(depth: int, seed: int, idx: int, split: str) -> dict[str, Any]:
    rng = random.Random(seed)
    names = ["a", "b", "c", "d", "e", "f"][: max(2, min(6, depth + 1))]
    fields = {name: str(round(rng.uniform(1.0, 12.0), 2)) for name in names}
    env = {k: float(v) for k, v in fields.items()}
    ops = ["+", "*", "-"]
    expr = names[0]
    steps = [f"extracted: {', '.join(f'{k}={v}' for k, v in sorted(fields.items()))}"]
    val = 0.0
    for i in range(depth):
        rhs = names[(i + 1) % len(names)] if rng.random() < 0.6 else str(rng.randint(1, 5))
        expr = f"({expr} {rng.choice(ops)} {rhs})"
        numeric = re.sub(
            r"\b[a-f]\b", lambda m: f"{env[m.group(0)]:.2f}", expr
        )
        val = _eval_arith_ast(ast.parse(numeric, mode="eval").body, {})
        steps.append(f"step {i + 1}: <<{numeric}={val:.9f}>> = {val:.9f}")
    core = "; ".join(f"{k}={v}" for k, v in fields.items()) + f"; compute={expr}"
    prompt = f"{core}\nDerive step by step using '<<expr=result>>' annotations. End with 'answer: <number>'."
    answer = f"{val:.9f}"
    steps.append(f"answer: {answer}")
    derivation = "\n".join(steps)
    compact = ";".join(
        re.search(r"<<[^<>]+>>", s).group(0) for s in steps if "<<" in s
    ) + f";answer:{answer}"

    from organforge.grounding.exact_core_solver import verify_gsm8k_derivation
    from organforge.skills.builtin import _kv_oracle, _kv_parser

    cert = verify_gsm8k_derivation(derivation, answer)
    oracle_1 = _eval_arith_ast(ast.parse(expr, mode="eval").body, env)
    oracle_2 = _kv_oracle({"fields": fields, "compute": expr})
    if not cert["certified"] or abs(float(oracle_2) - float(answer)) > 1e-4 \
            or abs(oracle_1 - float(answer)) > 1e-4:
        raise RuntimeError(f"KV oracle disagreement on seed={seed}, idx={idx}: {cert}")
    return {
        "id": f"t9_1_kv_{split}_{seed}_{idx:04d}",
        "task": "z4_kv_arith",
        "split": split,
        "depth": depth,
        "prompt": prompt,
        "derivation": derivation,
        "compact_derivation": compact,
        "answer": answer,
        "oracle_agreement": True,
    }


# --------------------------------------------------------------------------- #
# Domain 3: AST boolean expressions (operator depth)
# --------------------------------------------------------------------------- #
def _gen_bool_expr(rng: random.Random, depth: int) -> str:
    if depth == 1:
        return rng.choice(["True", "False"])
    left = _gen_bool_expr(rng, rng.randint(1, depth - 1))
    right = _gen_bool_expr(rng, rng.randint(1, depth - 1))
    op = rng.choice(["and", "or"])
    expr = f"({left} {op} {right})"
    if rng.random() < 0.25:
        expr = f"not {expr}"
    return expr


def _bool_item(depth: int, seed: int, idx: int, split: str) -> dict[str, Any]:
    rng = random.Random(seed)
    expr = _gen_bool_expr(rng, depth)
    a = _eval_bool_ast(ast.parse(expr, mode="eval").body)
    b = _eval_bool_shunting_yard(expr)
    if a != b:
        raise RuntimeError("Boolean evaluator disagreement")
    answer = "True" if a else "False"
    derivation = f"expr: {expr}\nast_eval: {a}\nindependent_eval: {b}\nanswer: {answer}"
    compact = f"expr:{expr};answer:{answer}"
    prompt = (
        f"Evaluate the boolean expression step by step.\n{expr}\n"
        "End with 'answer: True' or 'answer: False'."
    )
    return {
        "id": f"t9_1_bool_{split}_{seed}_{idx:04d}",
        "task": "ast_boolean",
        "split": split,
        "depth": depth,
        "prompt": prompt,
        "derivation": derivation,
        "compact_derivation": compact,
        "answer": answer,
        "oracle_agreement": True,
    }


GENERATORS = {
    "z8_ledger": _ledger_item,
    "z4_kv_arith": _kv_item,
    "ast_boolean": _bool_item,
}
DEPTH_RANGE = {
    "z8_ledger": {"train": (2, 4), "dev": (2, 4), "ood": (6, 10)},
    "z4_kv_arith": {"train": (2, 3), "dev": (2, 3), "ood": (5, 7)},
    "ast_boolean": {"train": (2, 4), "dev": (2, 4), "ood": (6, 9)},
}


def _leakage_audit(splits: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    seen_ids: set[str] = set()
    seen_content: set[str] = set()
    collisions = []
    for name, items in splits.items():
        for item in items:
            content = _norm(item["prompt"])
            if item["id"] in seen_ids or content in seen_content:
                collisions.append(item["id"])
            seen_ids.add(item["id"])
            seen_content.add(content)
    return {"collisions": collisions, "leakage_count": len(collisions), "ok": len(collisions) == 0}


def _sha256(obj: Any) -> str:
    return hashlib.sha256(json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()).hexdigest()


def build(out_dir: Path, n_train: int, n_dev: int, n_ood: int, seed: int) -> dict[str, Any]:
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest: dict[str, Any] = {
        "format": "organforge-oracle-curriculum-v1",
        "seed": seed,
        "sizes": {"train": n_train, "dev": n_dev, "ood": n_ood},
        "depth_ranges": DEPTH_RANGE,
        "tasks": {},
    }
    for task, gen in GENERATORS.items():
        splits: dict[str, list[dict[str, Any]]] = {}
        for split, count in (("train", n_train), ("dev", n_dev), ("ood", n_ood)):
            lo, hi = DEPTH_RANGE[task][split]
            items = []
            seen_ids = {x["id"] for prev in splits.values() for x in prev}
            seen_content = {_norm(x["prompt"]) for prev in splits.values() for x in prev}
            split_offset = {"train": 0, "dev": 100000, "ood": 200000}[split]
            for i in range(count):
                for attempt in range(64):
                    candidate_seed = seed * 1000 + split_offset + i * 64 + attempt
                    rng = random.Random(
                        seed * 100003 + sum(ord(c) for c in task) * 997 + candidate_seed
                    )
                    depth = rng.randint(lo, hi)
                    item = gen(depth, candidate_seed, i, split)
                    content = _norm(item["prompt"])
                    if item["id"] not in seen_ids and content not in seen_content:
                        seen_ids.add(item["id"])
                        seen_content.add(content)
                        items.append(item)
                        break
                else:
                    raise RuntimeError(f"Could not generate unique item for {task}/{split}/{i}")
            splits[split] = items
        audit = _leakage_audit(splits)
        if not audit["ok"]:
            raise RuntimeError(f"Leakage audit failed for {task}: {audit}")
        path = out_dir / f"{task}.json"
        path.write_text(json.dumps(splits, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        manifest["tasks"][task] = {
            "path": str(path.relative_to(ROOT)),
            "splits": {k: len(v) for k, v in splits.items()},
            "split_hashes": {k: _sha256(v) for k, v in splits.items()},
            "leakage_audit": audit,
            "oracle_agreement": "2_independent_oracles_all_items",
        }
    mpath = out_dir / "manifest.json"
    mpath.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="artifacts/todo9/t9_1_curriculum")
    p.add_argument("--train", type=int, default=256)
    p.add_argument("--dev", type=int, default=128)
    p.add_argument("--ood", type=int, default=400)
    p.add_argument("--seed", type=int, default=9101)
    a = p.parse_args()
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    manifest = build(out, a.train, a.dev, a.ood, a.seed)
    print(json.dumps({
        "manifest": str(out / "manifest.json"),
        "total_ood": sum(v["splits"]["ood"] for v in manifest["tasks"].values()),
        "leakage_free": all(v["leakage_audit"]["ok"] for v in manifest["tasks"].values()),
        "split_sizes": {k: v["splits"] for k, v in manifest["tasks"].items()},
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
