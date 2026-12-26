#!/usr/bin/env python3
"""TODO10 W0-T6 — Dual independent exact-core implementations (CPU-only).

For every core, property-fuzz 2,000 generated prompts and check that the
primary solver and the independent dual path agree on the certified answer.
Mutation-fuzz two derivation fields per generated prompt (answer field plus a
core-specific replay field) and require 100% rejection.  Finally force a
synthetic disagreement per core and require `certify_core` to abstain with a
named reason.
"""
from __future__ import annotations

import argparse
import json
import random
import re
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from organforge.grounding import dual_core
from organforge.grounding.cpr import CORE_SPECS, certify_core
from organforge.grounding.exact_core_solver import solve_boolean_expression
from tools.build_oracle_curriculum import (
    _bool_item,
    _gen_bool_expr,
    _kv_item,
    _ledger_item,
)
from tools.t10_common import ROOT, seal_bundle
from tools.t11_data import extra_items, ops_items

N_PER_CORE = 2000
SEED = 10150
CURRICULUM_EVAL = ROOT / "artifacts/todo9/t9_1_curriculum"
SINGLE_RECEIPTS = ROOT / "artifacts/todo9/t9_12_standalone_receipts/receipts"
PIPELINE_RECEIPTS = ROOT / "artifacts/todo9/t9_13_certified_pipelines/receipts"


def _gsm8k_problem(rng: random.Random, index: int) -> dict[str, str]:
    start = rng.randint(1, 50)
    value = start
    expr = str(start)
    steps: list[str] = []
    n_steps = rng.randint(2, 6)
    for _ in range(n_steps):
        op = rng.choice(["+", "-", "*"])
        operand = rng.randint(1, 20)
        new_value = value + operand if op == "+" else (
            value - operand if op == "-" else value * operand
        )
        if abs(new_value) > 99_999:
            op, operand = "+", 1
            new_value = value + operand
        expr = f"({expr}{op}{operand})"
        steps.append(f"<<{expr}={new_value}>>")
        value = new_value
    prompt = (
        f"Word problem {index}: start at {start} and apply {n_steps} operations. "
        "Derive step by step."
    )
    derivation = "Compute each step: " + " then ".join(steps) + "."
    return {"prompt": prompt, "derivation": derivation, "gold_answer": str(value)}


def _generated_items() -> dict[str, list[dict[str, str]]]:
    items: dict[str, list[dict[str, str]]] = {core: [] for core in CORE_SPECS}
    for i in range(N_PER_CORE):
        depth = 2 + (i % 3)
        seed = 610000 + i
        ledger = _ledger_item(depth, seed, i, "fuzz")
        items["z8_ledger"].append({
            "prompt": ledger["prompt"], "derivation": ledger["compact_derivation"],
            "gold_answer": ledger["answer"],
        })
        kv = _kv_item(depth, seed + 200_000, i, "fuzz")
        items["z4_kv_arith"].append({
            "prompt": kv["prompt"], "derivation": kv["compact_derivation"],
            "gold_answer": kv["answer"],
        })
        bool_item = _bool_item(depth, seed + 400_000, i, "fuzz")
        items["ast_boolean"].append({
            "prompt": bool_item["prompt"],
            "derivation": bool_item["compact_derivation"],
            "gold_answer": bool_item["answer"],
        })
        rng = random.Random(SEED * 100003 + i)
        expr = _gen_bool_expr(rng, 2 + (i % 3))
        prompt = f"{expr} is"
        solved = solve_boolean_expression(prompt)
        if not solved["solved"]:
            raise RuntimeError(f"boolean fuzz generator failed at {i}: {expr}")
        items["bbh_boolean"].append({
            "prompt": prompt, "derivation": solved["derivation"],
            "gold_answer": solved["answer"],
        })
        items["gsm8k_arith"].append(_gsm8k_problem(rng, i))
    for it in extra_items(N_PER_CORE, seed=SEED):
        items[it["core"]].append({
            "prompt": it["prompt"], "derivation": it["derivation"],
            "gold_answer": it["gold_answer"],
        })
    for it in ops_items(N_PER_CORE, seed=SEED):
        items[it["core"]].append({
            "prompt": it["prompt"], "derivation": it["derivation"],
            "gold_answer": it["gold_answer"],
        })
    for core in CORE_SPECS:
        if len(items[core]) != N_PER_CORE:
            raise RuntimeError(f"generator produced {len(items[core])} for {core}")
    return items


def _eval_items() -> dict[str, list[dict[str, str]]]:
    items: dict[str, list[dict[str, str]]] = {core: [] for core in CORE_SPECS}
    for core in ("z8_ledger", "z4_kv_arith", "ast_boolean"):
        data = json.loads((CURRICULUM_EVAL / f"{core}.json").read_text(encoding="utf-8"))
        for split in ("train", "dev", "ood"):
            for row in data[split]:
                items[core].append({
                    "prompt": row["prompt"],
                    "derivation": row["compact_derivation"],
                    "gold_answer": row["answer"],
                })
    for path in sorted(SINGLE_RECEIPTS.glob("*.json")):
        receipt = json.loads(path.read_text(encoding="utf-8"))
        items[receipt["core_id"]].append({
            "prompt": receipt["prompt"], "derivation": receipt["derivation"],
            "gold_answer": receipt["expected"],
        })
    for path in sorted(PIPELINE_RECEIPTS.glob("*.json")):
        receipt = json.loads(path.read_text(encoding="utf-8"))
        for step in receipt["steps"]:
            items[step["core"]].append({
                "prompt": step["prompt"], "derivation": step["derivation"],
                "gold_answer": step["expected"],
            })
    for it in ops_items(20, seed=SEED, heldout=True):
        items[it["core"]].append({
            "prompt": it["prompt"], "derivation": it["derivation"],
            "gold_answer": it["gold_answer"],
        })
    return items


def _wrong_answer(gold: str) -> str:
    if gold == "True":
        return "False"
    if gold == "False":
        return "True"
    try:
        value = float(str(gold).replace(",", ""))
    except ValueError:
        return "MUTATED"
    if value.is_integer() and re.fullmatch(r"-?\d+", str(gold).strip()):
        return str(int(str(gold).strip()) + 1)
    return f"{value + 1:g}"


def _mutate_answer_field(core: str, derivation: str, gold: str) -> str:
    if core == "gsm8k_arith":
        matches = list(re.finditer(r"<<([^=<>]+)=([^<>]+)>>", derivation))
        if not matches:
            raise ValueError("gsm8k derivation has no annotated step")
        last = matches[-1]
        old = float(last.group(2).replace(",", ""))
        return derivation[:last.start(2)] + f"{old + 1:g}" + derivation[last.end(2):]
    index = derivation.rfind("answer:")
    if index < 0:
        raise ValueError("derivation has no answer field")
    end = len(derivation)
    for separator in ("\n", ";"):
        found = derivation.find(separator, index)
        if found >= 0:
            end = min(end, found)
    return derivation[:index] + "answer:" + _wrong_answer(gold) + derivation[end:]


def _bump_annotation(derivation: str) -> str:
    m = re.search(r"<<([^=<>]+)=([^<>]+)>>", derivation)
    if not m:
        raise ValueError("derivation has no annotated step")
    old = float(m.group(2).replace(",", ""))
    return derivation[:m.start(2)] + f"{old + 1:g}" + derivation[m.end(2):]


def _mutate_replay_field(core: str, derivation: str) -> str:
    if core == "z8_ledger":
        mutated = re.sub(r"(?<![A-Za-z0-9_])s0=(-?\d+)",
                         lambda m: f"s0={int(m.group(1)) + 1}", derivation, count=1)
    elif core == "z4_kv_arith":
        mutated = _bump_annotation(derivation)
    elif core == "ast_boolean":
        mutated = re.sub(r"(expr:)([^;\n]+)",
                         lambda m: m.group(1) + f"not ({m.group(2)})",
                         derivation, count=1)
    elif core == "bbh_boolean":
        mutated = re.sub(r"(?m)^(expr:\s*)(.+)$",
                         lambda m: m.group(1) + f"not ({m.group(2)})",
                         derivation, count=1)
    elif core == "gsm8k_arith":
        mutated = _bump_annotation(derivation)
    elif core == "unit_convert":
        mutated = re.sub(r"(?m)^rule:.*$", "rule: MUTATED", derivation, count=1)
    elif core == "date_arith":
        mutated = re.sub(r"(?m)^result:.*$", "result: MUTATED", derivation, count=1)
    elif core == "json_query":
        mutated = re.sub(r"(?m)^value:.*$", "value: MUTATED", derivation, count=1)
    elif core == "py_ast_eval":
        mutated = re.sub(r"(?m)^ast_eval:.*$", "ast_eval: MUTATED", derivation, count=1)
    elif core == "regex_extract":
        mutated = re.sub(r"(?m)^matches:.*$", "matches: MUTATED", derivation, count=1)
    elif core == "sql_query":
        mutated = re.sub(r"(?m)^rows:.*$", "rows: MUTATED", derivation, count=1)
    elif core == "cidr_arith":
        mutated = re.sub(r"(?m)^result:.*$", "result: MUTATED", derivation, count=1)
    else:
        raise ValueError(f"no mutation for core {core}")
    if mutated == derivation:
        raise ValueError("mutation was a no-op")
    return mutated


def _is_dual_reason(reason: str) -> bool:
    return reason == "dual_core_disagreement" or reason.startswith("dual_core_error:")


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="artifacts/todo9/t9_15_dual_core_check")
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    started = time.perf_counter()

    generated = _generated_items()
    eval_items = _eval_items()
    failures: list[dict[str, Any]] = []
    core_reports: dict[str, dict[str, Any]] = {}

    for core in CORE_SPECS:
        gen_ok = 0
        gen_dual_disagreements = 0
        gen_cert_failures = 0
        for i, item in enumerate(generated[core]):
            cert = certify_core(core, item["prompt"], item["derivation"],
                                item["gold_answer"])
            if cert["certified"]:
                gen_ok += 1
            else:
                if _is_dual_reason(cert["reason"]):
                    gen_dual_disagreements += 1
                else:
                    gen_cert_failures += 1
                if len(failures) < 25:
                    failures.append({
                        "phase": "generated_valid", "core": core, "index": i,
                        "reason": cert["reason"],
                        "prompt": item["prompt"][:160],
                    })

        mutation_attempts = 0
        mutation_rejected = 0
        for i, item in enumerate(generated[core]):
            for mutation_name, make_mutated in (
                ("answer_field", lambda d: _mutate_answer_field(core, d, item["gold_answer"])),
                ("replay_field", lambda d: _mutate_replay_field(core, d)),
            ):
                try:
                    mutated = make_mutated(item["derivation"])
                except ValueError as exc:
                    failures.append({
                        "phase": "mutation_generation", "core": core,
                        "index": i, "mutation": mutation_name, "reason": str(exc),
                    })
                    continue
                mutation_attempts += 1
                cert = certify_core(core, item["prompt"], mutated, item["gold_answer"])
                if not cert["certified"]:
                    mutation_rejected += 1
                elif len(failures) < 25:
                    failures.append({
                        "phase": "mutation_accepted", "core": core, "index": i,
                        "mutation": mutation_name, "reason": cert["reason"],
                        "prompt": item["prompt"][:160],
                    })

        eval_ok = 0
        eval_dual_disagreements = 0
        eval_cert_failures = 0
        for i, item in enumerate(eval_items[core]):
            cert = certify_core(core, item["prompt"], item["derivation"],
                                item["gold_answer"])
            if cert["certified"]:
                eval_ok += 1
            else:
                if _is_dual_reason(cert["reason"]):
                    eval_dual_disagreements += 1
                else:
                    eval_cert_failures += 1
                if len(failures) < 25:
                    failures.append({
                        "phase": "eval_valid", "core": core, "index": i,
                        "reason": cert["reason"],
                        "prompt": item["prompt"][:160],
                    })

        core_reports[core] = {
            "generated": len(generated[core]),
            "generated_certified": gen_ok,
            "generated_dual_disagreements": gen_dual_disagreements,
            "generated_cert_failures": gen_cert_failures,
            "eval": len(eval_items[core]),
            "eval_certified": eval_ok,
            "eval_dual_disagreements": eval_dual_disagreements,
            "eval_cert_failures": eval_cert_failures,
            "mutation_attempts": mutation_attempts,
            "mutation_rejected": mutation_rejected,
        }

    # Synthetic forced disagreements: every core must abstain with a named reason.
    forced_results: dict[str, dict[str, Any]] = {}
    for core in CORE_SPECS:
        sample = generated[core][0]
        dual_core.force_disagreement(core)
        try:
            cert = certify_core(core, sample["prompt"], sample["derivation"],
                                sample["gold_answer"])
        finally:
            dual_core.clear_forced_disagreement()
        forced_results[core] = {
            "certified": bool(cert["certified"]),
            "reason": cert["reason"],
            "abstained": (not cert["certified"]
                          and cert["reason"] == "dual_core_disagreement"),
        }

    total_generated = sum(r["generated"] for r in core_reports.values())
    total_eval = sum(r["eval"] for r in core_reports.values())
    total_disagreements = sum(
        r["generated_dual_disagreements"] + r["eval_dual_disagreements"]
        for r in core_reports.values()
    )
    total_cert_failures = sum(
        r["generated_cert_failures"] + r["eval_cert_failures"]
        for r in core_reports.values()
    )
    mutation_attempts = sum(r["mutation_attempts"] for r in core_reports.values())
    mutation_rejected = sum(r["mutation_rejected"] for r in core_reports.values())

    invariants = {
        "all_cores_covered": sorted(core_reports) == sorted(CORE_SPECS),
        "2000_generated_per_core": all(
            r["generated"] == N_PER_CORE for r in core_reports.values()
        ),
        "zero_dual_disagreements": total_disagreements == 0,
        "all_eval_and_generated_certified": total_cert_failures == 0,
        "mutation_rejection_100pct": (
            mutation_attempts > 0
            and mutation_rejected == mutation_attempts
        ),
        "all_forced_disagreements_abstain": all(
            r["abstained"] for r in forced_results.values()
        ),
        "no_failures": not failures,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    wall_time_s = time.perf_counter() - started
    report: dict[str, Any] = {
        "format": "organforge-t10-dual-core-check-v1",
        "verdict": verdict,
        "n_cores": len(CORE_SPECS),
        "n_per_core_generated": N_PER_CORE,
        "cores": core_reports,
        "totals": {
            "generated": total_generated,
            "eval": total_eval,
            "dual_disagreements": total_disagreements,
            "cert_failures": total_cert_failures,
            "mutation_attempts": mutation_attempts,
            "mutation_rejected": mutation_rejected,
        },
        "synthetic_forced_disagreement": forced_results,
        "failures": failures[:25],
        "wall_time_s": round(wall_time_s, 6),
        "invariants": invariants,
    }
    sealed = seal_bundle(out / "run.db", "dual_core_check", report, verdict, {
        "generated": total_generated,
        "eval": total_eval,
        "dual_disagreements": total_disagreements,
        "mutation_attempts": mutation_attempts,
        "mutation_rejected": mutation_rejected,
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "verdict": verdict, "totals": report["totals"],
        "wall_time_s": report["wall_time_s"], "invariants": invariants,
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
