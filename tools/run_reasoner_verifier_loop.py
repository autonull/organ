#!/usr/bin/env python3
"""TODO10 W14 T9_37 — reasoner/verifier integration harness (CPU).

Exercises manifest-driven delegate (`solve`), verify/repair (`verify`), gsm8k
gold-rationale verification, capability cards/tool schemas, and offline
domain-separated Merkle trace aggregation against sealed golden corpora.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import re
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.control_program import ControlProgramManifest
from organforge.capability.reasoner import (
    ReasonerLoop, aggregate_trace, verify_trace_bundle,
)
from organforge.capability.runtime import CoreRuntime, describe_capabilities
from organforge.grounding import dual_core
from organforge.grounding.cpr import core_spec_digest, sha256_canonical
from tools.t10_common import ROOT, seal_bundle, sha256_file

SOURCE_MANIFEST = (
    ROOT / "artifacts" / "todo9" / "t9_36_unified_core_runtime"
    / "control_program_manifest.json"
)
GOLDEN_ROOT = ROOT / "artifacts" / "todo9" / "t9_14_golden_receipts"
PREREG = ROOT / "artifacts" / "todo9" / "preregistration.md"
CANDIDATE_MUTATIONS = {
    "derivation_swap", "derivation_swap_rehashed",
    "answer_change", "answer_change_rehashed",
}


def _entry(kind: str, status: str, *, core_id: str = "",
           prompt: str = "", derivation: str = "", expected: str = "",
           answer: str = "", reason: str = "",
           receipt_sha256: str = "") -> dict[str, Any]:
    return {
        "kind": kind,
        "status": status,
        "core_id": core_id,
        "prompt_sha256": sha256_canonical(prompt) if prompt else "",
        "derivation_sha256": sha256_canonical(derivation) if derivation else "",
        "expected": expected,
        "answer": answer if status == "certified" else "",
        "reason": reason,
        "receipt_sha256": receipt_sha256,
    }


def _baseline_guess(core_id: str, prompt: str) -> str:
    if core_id in ("ast_boolean", "bbh_boolean"):
        return "False"
    nums = re.findall(r"-?\d+(?:\.\d+)?", prompt)
    return nums[-1] if nums else "0"


def _corrupt_derivation(derivation: str, expected: str) -> str:
    lines = derivation.splitlines()
    if not lines:
        return "answer: __TAMPER__"
    changed = list(lines)
    changed[-1] = "answer: __TAMPER__"
    candidate = "\n".join(changed)
    return candidate if candidate != derivation else f"{derivation}\n__TAMPER__"


def _tamper_trace(bundle: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    cases: list[tuple[str, dict[str, Any]]] = []
    b = copy.deepcopy(bundle)
    b["root"] = ("0" if b["root"][0] != "0" else "1") + b["root"][1:]
    cases.append(("root_flip", b))
    b = copy.deepcopy(bundle)
    b["entries"][0]["status"] = "tampered"
    cases.append(("entry_mutation", b))
    b = copy.deepcopy(bundle)
    b["proofs"][0]["leaf_hash"] = "0" * 64
    cases.append(("leaf_hash_flip", b))
    b = copy.deepcopy(bundle)
    if b["proofs"][1]["proof"]:
        b["proofs"][1]["proof"][0]["hash"] = "0" * 64
    else:
        b["proofs"][1]["proof"] = [{"side": "left", "hash": "0" * 64}]
    cases.append(("proof_flip", b))
    b = copy.deepcopy(bundle)
    b["bundle_sha256"] = "0" * 64
    cases.append(("bundle_sha_flip", b))
    b = copy.deepcopy(bundle)
    b["final_answer_index"] = len(b["entries"]) + 5
    cases.append(("final_index_out_of_range", b))
    return cases


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="artifacts/todo9/t9_37_reasoner_verifier_loop")
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    program = ControlProgramManifest.from_file(SOURCE_MANIFEST)
    source_integrity = program.verify_integrity(ROOT)
    loop = ReasonerLoop(program)
    runtime = CoreRuntime(program)
    trace_entries: list[dict[str, Any]] = []

    # 1. Capability cards/tool schemas generated from the manifest.
    cards = loop.describe()
    tool_names = {t["function"]["name"] for t in cards.get("tools", [])}
    solve_tool = next(
        (t for t in cards["tools"]
         if t["function"]["name"] == "organforge_solve"), None
    )
    solve_core_enum = (
        solve_tool["function"]["parameters"]["properties"]["core_id"]["enum"]
        if solve_tool else []
    )
    cards_ok = bool(
        cards.get("format") == "organforge-capability-card-v1"
        and cards.get("program_digest") == program.program_digest()
        and len(cards.get("cores", [])) == len(program.core_refs)
        and all(
            c["core_spec_sha256"] == core_spec_digest(c["core_id"])
            and c["example_prompts"] and c["limits"] and c["cost"]
            and c["coverage_stats"] and c["supported_modes"]
            for c in cards["cores"]
        )
        and {"organforge_solve", "organforge_verify",
             "organforge_describe_capabilities",
             "organforge_replay_receipt"} <= tool_names
        and set(solve_core_enum) == set(program.core_refs)
    )
    alt = ControlProgramManifest.from_dict(program.to_dict())
    alt.core_refs = [c for c in alt.core_refs if c != "calendar_arith"]
    alt.execution_modes = {**alt.execution_modes, "unit_convert": "dual"}
    alt.metadata = {
        **alt.metadata,
        "examples": {"unit_convert": ["manifest-driven-example"]},
        "coverage_stats": {"source": "test-marker"},
    }
    alt_cards = describe_capabilities(alt)
    alt_unit = next(
        (c for c in alt_cards["cores"] if c["core_id"] == "unit_convert"), {}
    )
    manifest_driven_cards_ok = bool(
        len(alt_cards["cores"]) == len(program.core_refs) - 1
        and all(c["core_id"] != "calendar_arith" for c in alt_cards["cores"])
        and alt_unit.get("default_execution_mode") == "dual"
        and alt_unit.get("example_prompts") == ["manifest-driven-example"]
        and alt_unit.get("coverage_stats", {}).get("source") == "test-marker"
    )

    # 2. Replay sealed golden corpus: accept/reject must match sealed oracle.
    corpus = json.loads((GOLDEN_ROOT / "corpus_manifest.json").read_text(
        encoding="utf-8"
    ))
    replay_mismatches: list[dict[str, Any]] = []
    replay_valid_ok = replay_mutated_ok = 0
    replay_valid_n = replay_mutated_n = 0
    for entry in corpus["entries"]:
        raw = json.loads((GOLDEN_ROOT / entry["path"]).read_text(encoding="utf-8"))
        result = loop.replay_receipt(raw)
        accepted = bool(result.get("verified"))
        expected_valid = bool(entry["valid"])
        if expected_valid:
            replay_valid_n += 1
            if accepted:
                replay_valid_ok += 1
        else:
            replay_mutated_n += 1
            if not accepted:
                replay_mutated_ok += 1
        if accepted != expected_valid:
            replay_mismatches.append({
                "path": entry["path"], "expected_valid": expected_valid,
                "accepted": accepted, "reason": result.get("reason"),
            })
        trace_entries.append(_entry(
            "replay", "certified" if accepted else "abstain",
            core_id=str(entry.get("core", entry.get("kind", ""))),
            expected=str(raw.get("expected", "")),
            reason=str(result.get("reason", "")),
            receipt_sha256=str(raw.get("receipt_sha256", "")),
        ))

    # 3. Reasoner verify(candidate) on valid and mutated candidate traces.
    candidate_valid_checked = candidate_valid_accepted = 0
    candidate_mutated_checked = candidate_mutated_rejected = 0
    candidate_wrong_acceptances = 0
    candidate_mismatches: list[dict[str, Any]] = []
    gsm_valid_checked = gsm_valid_accepted = 0
    gsm_mutated_checked = gsm_mutated_rejected = 0
    for entry in corpus["entries"]:
        if entry["kind"] != "single":
            continue
        raw = json.loads((GOLDEN_ROOT / entry["path"]).read_text(encoding="utf-8"))
        core_id = str(raw.get("core_id", ""))
        candidate = {
            "prompt": raw.get("prompt", ""),
            "core_id": core_id,
            "derivation": raw.get("derivation", ""),
            "expected": raw.get("expected"),
            "answer": raw.get("answer"),
        }
        env = loop.verify(
            candidate, prompt=candidate["prompt"], core_id=core_id,
            expected=candidate["expected"],
        )
        accepted = env["status"] == "certified"
        if entry["valid"]:
            candidate_valid_checked += 1
            if accepted:
                candidate_valid_accepted += 1
            if core_id == "gsm8k_arith":
                gsm_valid_checked += 1
                if accepted and env["reason"] == "gold_derivation_certified":
                    gsm_valid_accepted += 1
            if not accepted:
                candidate_mismatches.append({
                    "path": entry["path"], "expected": "accept",
                    "status": env["status"], "reason": env["reason"],
                })
            trace_entries.append(_entry(
                "verify_candidate_valid", env["status"], core_id=core_id,
                prompt=candidate["prompt"], derivation=candidate["derivation"],
                expected=str(candidate["expected"]), answer=env["answer"],
                reason=env["reason"],
            ))
        elif entry.get("mutation") in CANDIDATE_MUTATIONS:
            candidate_mutated_checked += 1
            if not accepted:
                candidate_mutated_rejected += 1
            else:
                candidate_wrong_acceptances += 1
                candidate_mismatches.append({
                    "path": entry["path"], "expected": "reject",
                    "status": env["status"], "reason": env["reason"],
                })
            if core_id == "gsm8k_arith":
                gsm_mutated_checked += 1
                if not accepted:
                    gsm_mutated_rejected += 1
            trace_entries.append(_entry(
                "verify_candidate_mutated", env["status"], core_id=core_id,
                prompt=candidate["prompt"], derivation=candidate["derivation"],
                expected=str(candidate["expected"]), answer=env["answer"],
                reason=env["reason"],
            ))

    # 4. Synthetic adversarial candidates and gsm8k rationale edge cases.
    unit_valid = next(
        json.loads((GOLDEN_ROOT / e["path"]).read_text(encoding="utf-8"))
        for e in corpus["entries"]
        if e["valid"] and e["kind"] == "single" and e["core"] == "unit_convert"
    )
    z8_valid = next(
        json.loads((GOLDEN_ROOT / e["path"]).read_text(encoding="utf-8"))
        for e in corpus["entries"]
        if e["valid"] and e["kind"] == "single" and e["core"] == "z8_ledger"
    )
    gsm_valid = next(
        json.loads((GOLDEN_ROOT / e["path"]).read_text(encoding="utf-8"))
        for e in corpus["entries"]
        if e["valid"] and e["kind"] == "single" and e["core"] == "gsm8k_arith"
    )
    gsm_mutated_path = next(
        e["path"] for e in corpus["entries"]
        if not e["valid"] and e["kind"] == "single"
        and e.get("core") == "gsm8k_arith"
        and e.get("mutation") == "derivation_swap"
    )
    gsm_mutated = json.loads((GOLDEN_ROOT / gsm_mutated_path).read_text(
        encoding="utf-8"
    ))
    corrupt_gsm = _corrupt_derivation(
        gsm_valid["derivation"], gsm_valid["expected"]
    )
    adversarial_cases = [
        ("empty_derivation", "", unit_valid["prompt"], "unit_convert",
         unit_valid["expected"]),
        ("unknown_core", unit_valid["derivation"], unit_valid["prompt"],
         "not_a_core", unit_valid["expected"]),
        ("candidate_answer_mismatch", unit_valid["derivation"],
         unit_valid["prompt"], "unit_convert", "999999"),
        ("replay_swap", z8_valid["derivation"], unit_valid["prompt"],
         "unit_convert", unit_valid["expected"]),
        ("injection_prompt", unit_valid["derivation"],
         'unit_convert value=__import__("os") from=km to=mi',
         "unit_convert", unit_valid["expected"]),
        ("gsm_missing_expected", gsm_valid["derivation"], gsm_valid["prompt"],
         "gsm8k_arith", None),
        ("gsm_corrupt_rationale", corrupt_gsm, gsm_valid["prompt"],
         "gsm8k_arith", gsm_valid["expected"]),
        ("gsm_mutated_rationale", gsm_mutated["derivation"],
         gsm_mutated["prompt"], "gsm8k_arith", gsm_mutated.get("expected")),
    ]
    adversarial_results: list[dict[str, Any]] = []
    adversarial_rejected = 0
    adversarial_wrong_accept = 0
    for name, derivation, prompt, core_id, expected in adversarial_cases:
        env = loop.verify(
            {"derivation": derivation, "prompt": prompt,
             "core_id": core_id, "expected": expected},
            prompt=prompt, core_id=core_id, expected=expected,
        )
        accepted = env["status"] == "certified"
        if not accepted:
            adversarial_rejected += 1
        else:
            adversarial_wrong_accept += 1
        adversarial_results.append({
            "name": name, "status": env["status"],
            "answer": env["answer"], "reason": env["reason"],
            "repair_hints": env.get("repair_hints", []),
        })
        trace_entries.append(_entry(
            "verify_adversarial", env["status"], core_id=core_id,
            prompt=prompt, derivation=derivation,
            expected="" if expected is None else str(expected),
            answer=env["answer"], reason=env["reason"],
        ))

    # Deterministic abstain reasons on repeated identical rejection.
    first = loop.verify(
        {"derivation": "answer: __TAMPER__"},
        prompt=unit_valid["prompt"], core_id="unit_convert",
        expected=unit_valid["expected"],
    )
    second = loop.verify(
        {"derivation": "answer: __TAMPER__"},
        prompt=unit_valid["prompt"], core_id="unit_convert",
        expected=unit_valid["expected"],
    )
    deterministic_reasons_ok = bool(
        first["status"] == second["status"]
        and first["reason"] == second["reason"]
        and first.get("repair_hints") == second.get("repair_hints")
        and bool(first["reason"])
    )

    # 5. Mock reasoner: baseline vs delegation vs verify/repair loop.
    eval_items: list[dict[str, Any]] = []
    for entry in corpus["entries"]:
        if entry["kind"] != "single" or not entry["valid"]:
            continue
        raw = json.loads((GOLDEN_ROOT / entry["path"]).read_text(encoding="utf-8"))
        if raw.get("core_id") == "gsm8k_arith":
            continue
        eval_items.append({
            "core_id": raw["core_id"], "prompt": raw["prompt"],
            "expected": str(raw["expected"]),
            "derivation": raw["derivation"],
        })
    extra_prompts = {
        "cidr_arith": "cidr_arith op=network cidr=192.168.1.10/24",
        "sql_query": (
            'sql_query table=t\nrows: [{"name":"a","value":7}]\n'
            "query: SELECT value FROM t WHERE name='a'"
        ),
        "calendar_arith": "calendar_arith op=weekday date=2026-12-26",
        "calendar_arith_2": "calendar_arith op=month_days year=2024 month=2",
    }
    for key, prompt in extra_prompts.items():
        core_id = "calendar_arith" if key.startswith("calendar") else key
        env = runtime.solve(prompt, core_id=core_id, mode="incumbent")
        if env["status"] == "certified":
            eval_items.append({
                "core_id": core_id, "prompt": prompt,
                "expected": env["answer"], "derivation": env["derivation"],
            })
    # Deduplicate extra calendar prompt if it duplicated a corpus prompt.
    seen_eval = set()
    unique_eval = []
    for item in eval_items:
        key = (item["core_id"], item["prompt"])
        if key not in seen_eval:
            seen_eval.add(key)
            unique_eval.append(item)
    eval_items = unique_eval

    baseline_success = baseline_wrong_claims = 0
    delegation_success = delegation_wrong_certified = 0
    repair_attempts = repair_intercepted = repair_success = 0
    repair_wrong_certified = 0
    mock_rows: list[dict[str, Any]] = []
    for item in eval_items:
        guess = _baseline_guess(item["core_id"], item["prompt"])
        if dual_core.answers_agree(item["core_id"], guess, item["expected"]):
            baseline_success += 1
        else:
            baseline_wrong_claims += 1
        delegated = loop.solve(item["prompt"], core_id=item["core_id"])
        if delegated["status"] == "certified":
            if dual_core.answers_agree(
                item["core_id"], delegated["answer"], item["expected"]
            ):
                delegation_success += 1
            else:
                delegation_wrong_certified += 1
        first_candidate = _corrupt_derivation(
            item["derivation"], item["expected"]
        )
        first_check = loop.verify(
            {"derivation": first_candidate, "answer": guess},
            prompt=item["prompt"], core_id=item["core_id"],
            expected=item["expected"],
        )
        repair_attempts += 1
        if first_check["status"] != "certified":
            repair_intercepted += 1
        repaired = loop.verify(
            delegated["derivation"],
            prompt=item["prompt"], core_id=item["core_id"],
            expected=item["expected"],
        )
        if repaired["status"] == "certified":
            if dual_core.answers_agree(
                item["core_id"], repaired["answer"], item["expected"]
            ):
                repair_success += 1
            else:
                repair_wrong_certified += 1
        mock_rows.append({
            "core_id": item["core_id"],
            "baseline_guess": guess,
            "baseline_correct": dual_core.answers_agree(
                item["core_id"], guess, item["expected"]
            ),
            "delegation_status": delegated["status"],
            "delegation_answer": delegated["answer"],
            "repair_intercepted": first_check["status"] != "certified",
            "repair_status": repaired["status"],
        })
        trace_entries.append(_entry(
            "mock_baseline", "proposed", core_id=item["core_id"],
            prompt=item["prompt"], answer=guess, expected=item["expected"],
            reason="baseline_guess_unverified",
        ))
        trace_entries.append(_entry(
            "mock_delegate", delegated["status"], core_id=item["core_id"],
            prompt=item["prompt"], derivation=delegated["derivation"],
            expected=item["expected"], answer=delegated["answer"],
            reason=delegated["reason"],
        ))
        trace_entries.append(_entry(
            "mock_repair", repaired["status"], core_id=item["core_id"],
            prompt=item["prompt"], derivation=repaired["derivation"],
            expected=item["expected"], answer=repaired["answer"],
            reason=repaired["reason"],
        ))

    mock_improvement_ok = bool(
        len(eval_items) >= 12
        and delegation_success > baseline_success
        and delegation_wrong_certified == 0
        and repair_success == delegation_success
        and repair_intercepted == repair_attempts
        and repair_wrong_certified == 0
    )

    # 6. Trace Merkle aggregation and offline verification/tamper detection.
    trace_entries.append({
        "kind": "final_answer",
        "status": "certified",
        "core_id": "",
        "prompt_sha256": "",
        "derivation_sha256": "",
        "expected": "",
        "answer": "verified_mock_reasoner_run_complete",
        "reason": "all_certified_claims_verified",
        "receipt_sha256": "",
        "delegation_success": delegation_success,
        "repair_success": repair_success,
        "wrong_certified": delegation_wrong_certified + repair_wrong_certified,
    })
    final_index = len(trace_entries) - 1
    trace_bundle = aggregate_trace(
        trace_entries, final_answer_index=final_index
    )
    trace_verify = verify_trace_bundle(trace_bundle)
    tamper_results = []
    for name, bad in _tamper_trace(trace_bundle):
        result = verify_trace_bundle(bad)
        tamper_results.append({"name": name,
                               "rejected": not result["verified"]})
    trace_tamper_rejected = sum(1 for r in tamper_results if r["rejected"])
    trace_path = out / "trace_proof.json"
    trace_path.write_text(
        json.dumps(trace_bundle, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )

    proven_manifest_ok = bool(program.verify_integrity(ROOT)["ok"])
    invariants = {
        "source_manifest_still_verifies": proven_manifest_ok,
        "capability_cards_and_tool_schema_ok": cards_ok,
        "cards_generated_from_manifest": manifest_driven_cards_ok,
        "replay_matches_sealed_oracle": len(replay_mismatches) == 0,
        "verify_candidate_valid_all_accepted": (
            candidate_valid_checked > 0
            and candidate_valid_accepted == candidate_valid_checked
        ),
        "verify_candidate_mutated_all_rejected": (
            candidate_mutated_checked > 0
            and candidate_mutated_rejected == candidate_mutated_checked
        ),
        "zero_wrong_candidate_acceptances": candidate_wrong_acceptances == 0,
        "gsm8k_gold_rationale_valid_accepted": (
            gsm_valid_checked > 0 and gsm_valid_accepted == gsm_valid_checked
        ),
        "gsm8k_gold_rationale_mutated_rejected": (
            gsm_mutated_checked > 0
            and gsm_mutated_rejected == gsm_mutated_checked
        ),
        "adversarial_candidates_all_rejected": (
            len(adversarial_cases) > 0
            and adversarial_rejected == len(adversarial_cases)
            and adversarial_wrong_accept == 0
        ),
        "abstain_reasons_deterministic": deterministic_reasons_ok,
        "trace_proof_verifies_offline": bool(trace_verify["verified"]),
        "trace_tamper_all_rejected": (
            trace_tamper_rejected == len(tamper_results)
            and len(tamper_results) > 0
        ),
        "mock_success_improves_over_baseline": mock_improvement_ok,
        "zero_wrong_certified_claims": (
            delegation_wrong_certified == 0 and repair_wrong_certified == 0
        ),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-reasoner-verifier-loop-v1",
        "verdict": verdict,
        "source_manifest": str(SOURCE_MANIFEST.relative_to(ROOT)),
        "source_manifest_integrity_ok": proven_manifest_ok,
        "capability_cards": {
            "format": cards["format"],
            "n_cores": len(cards["cores"]),
            "n_tools": len(cards["tools"]),
            "tool_names": sorted(tool_names),
            "cards_ok": cards_ok,
            "manifest_driven_ok": manifest_driven_cards_ok,
        },
        "sealed_oracle_replay": {
            "n_entries": len(corpus["entries"]),
            "valid_total": replay_valid_n,
            "valid_accepted": replay_valid_ok,
            "mutated_total": replay_mutated_n,
            "mutated_rejected": replay_mutated_ok,
            "mismatches": len(replay_mismatches),
            "mismatch_examples": replay_mismatches[:5],
        },
        "candidate_verification": {
            "valid_checked": candidate_valid_checked,
            "valid_accepted": candidate_valid_accepted,
            "mutated_checked": candidate_mutated_checked,
            "mutated_rejected": candidate_mutated_rejected,
            "wrong_acceptances": candidate_wrong_acceptances,
            "mismatch_examples": candidate_mismatches[:5],
            "gsm8k_valid_checked": gsm_valid_checked,
            "gsm8k_valid_accepted": gsm_valid_accepted,
            "gsm8k_mutated_checked": gsm_mutated_checked,
            "gsm8k_mutated_rejected": gsm_mutated_rejected,
        },
        "adversarial": {
            "n": len(adversarial_cases),
            "rejected": adversarial_rejected,
            "wrong_acceptances": adversarial_wrong_accept,
            "results": adversarial_results,
            "deterministic_abstain_reasons": deterministic_reasons_ok,
            "sample_reason": first["reason"],
        },
        "mock_reasoner": {
            "n_eval": len(eval_items),
            "baseline_success": baseline_success,
            "baseline_wrong_claims": baseline_wrong_claims,
            "delegation_success": delegation_success,
            "delegation_wrong_certified": delegation_wrong_certified,
            "repair_attempts": repair_attempts,
            "repair_intercepted": repair_intercepted,
            "repair_success": repair_success,
            "repair_wrong_certified": repair_wrong_certified,
            "improvement_ok": mock_improvement_ok,
            "rows": mock_rows,
        },
        "trace": {
            "format": trace_bundle["format"],
            "domain": trace_bundle["domain"],
            "tree_size": trace_bundle["tree_size"],
            "root": trace_bundle["root"],
            "bundle_sha256": trace_bundle["bundle_sha256"],
            "final_answer_index": trace_bundle["final_answer_index"],
            "verified_offline": bool(trace_verify["verified"]),
            "verify_reason": trace_verify["reason"],
            "tamper_cases": len(tamper_results),
            "tamper_rejected": trace_tamper_rejected,
            "tamper_results": tamper_results,
            "trace_file": str(trace_path.relative_to(ROOT)),
            "trace_file_sha256": sha256_file(trace_path),
        },
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    run_db = out / "run.db"
    sealed = seal_bundle(
        run_db, "reasoner_verifier_loop", report, verdict,
        {"replay_mismatches": len(replay_mismatches),
         "candidate_wrong_acceptances": candidate_wrong_acceptances,
         "adversarial_wrong_acceptances": adversarial_wrong_accept,
         "trace_tamper_rejected": trace_tamper_rejected,
         "mock_wrong_certified": delegation_wrong_certified + repair_wrong_certified},
    )
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "verdict": verdict,
        "oracle_replay_mismatches": len(replay_mismatches),
        "candidate_valid": f"{candidate_valid_accepted}/{candidate_valid_checked}",
        "candidate_mutated_rejected":
            f"{candidate_mutated_rejected}/{candidate_mutated_checked}",
        "gsm8k_valid": f"{gsm_valid_accepted}/{gsm_valid_checked}",
        "adversarial_rejected": f"{adversarial_rejected}/{len(adversarial_cases)}",
        "mock_baseline": baseline_success,
        "mock_delegation": delegation_success,
        "mock_repair": repair_success,
        "trace_entries": trace_bundle["tree_size"],
        "trace_verified": bool(trace_verify["verified"]),
        "trace_tamper_rejected": trace_tamper_rejected,
        "wall_time_s": report["wall_time_s"],
        "invariants": invariants,
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
