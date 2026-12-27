#!/usr/bin/env python3
"""TODO10 W11 C6 — manifest-authorized branching pipelines (CPU-only).

Extends authorized pipelines with deterministic branches over fields or the
previous certified answer, while keeping manifest authorization, per-step
replay, offline receipt verification, batch equivalence, and a frozen branch
receipt corpus. Existing linear pipeline receipts and sealed digests unchanged.
"""
from __future__ import annotations

import argparse
import copy
import datetime
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.control_program import ControlProgramManifest
from organforge.capability.pipeline import (
    BRANCHING_PIPELINE_EXAMPLES,
    PIPELINE_RECEIPT_V2,
    execute_authorized_pipeline,
    execute_pipelines_batch,
    pipeline_prompt,
    validate_pipeline_spec,
    verify_pipeline_receipt,
)
from organforge.evidence.verify import verify_standalone_receipt
from organforge.grounding.cpr import core_specs_digest, sha256_canonical
from tools.t10_common import ROOT, sha256_file, seal_bundle

SEALED_SOURCE_MANIFEST = (
    ROOT / "artifacts" / "todo9" / "t9_17_pipeline_planner"
    / "control_program_manifest.json"
)
SEALED_CORE_SPECS_DIGEST = (
    "f6e319c6c350ec4a3d1f4ae91fc8a0b873a7ac0d02e78bd7395e8ed9d2ccef81"
)


def _run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _rehash(receipt: dict[str, Any]) -> dict[str, Any]:
    out = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    out["receipt_sha256"] = sha256_canonical(out)
    return out


def _expected_date(date_text: str, days: int) -> str:
    base = datetime.date.fromisoformat(date_text)
    if date_text.startswith("2026-"):
        result = base + datetime.timedelta(days=days)
    elif date_text.startswith("2025-"):
        result = base - datetime.timedelta(days=days)
    else:
        result = base + datetime.timedelta(days=1)
    return result.isoformat()


def _expected_metric(mode: str, value: int) -> str:
    if mode == "double":
        result = value * 2
    elif mode == "nested":
        result = -value + 1 if value < 0 else value + 1
    else:
        result = value - 1
    return str(result)


def _case_specs() -> list[dict[str, Any]]:
    cases: list[dict[str, Any]] = []
    dates: list[tuple[str, int, list[str]]] = []
    for year in (2023, 2024, 2025, 2026, 2027):
        for month_day in ("03-10", "12-20"):
            date_text = f"{year}-{month_day}"
            for days in (1, 3, 5, 7):
                if date_text.startswith("2026-"):
                    route = "year_route:0"
                elif date_text.startswith("2025-"):
                    route = "year_route:1"
                else:
                    route = "year_route:default"
                dates.append((date_text, days, [route]))
    for date_text, days, routes in dates:
        prompt = pipeline_prompt(
            "branch_date_year", {"date": date_text, "days": str(days)}
        )
        cases.append({
            "token": "P",
            "chain": "branch_date_year",
            "prompt": prompt,
            "expected_answer": _expected_date(date_text, days),
            "expected_routes": routes,
        })
    for mode in ("double", "nested", "other"):
        for value in range(-9, 10):
            if mode == "double":
                routes = ["metric_route:0"]
            elif mode == "nested":
                routes = [
                    "metric_route:1",
                    "sign_route:0" if value < 0 else "sign_route:default",
                ]
            else:
                routes = ["metric_route:default"]
            cases.append({
                "token": "R",
                "chain": "branch_metric_route",
                "prompt": pipeline_prompt(
                    "branch_metric_route", {"mode": mode, "value": str(value)}
                ),
                "expected_answer": _expected_metric(mode, value),
                "expected_routes": routes,
            })
    return cases


def _freeze_receipts(
    out: Path, sample_receipts: dict[str, dict[str, Any]]
) -> dict[str, Any]:
    receipts_dir = out / "receipts"
    if receipts_dir.exists():
        shutil.rmtree(receipts_dir)
    valid_dir = receipts_dir / "valid"
    mutated_dir = receipts_dir / "mutated"
    valid_names = [
        "date_2026",
        "date_2025",
        "date_2024",
        "metric_double",
        "metric_nested_negative",
        "metric_nested_positive",
        "metric_default",
    ]
    valid_paths: list[Path] = []
    for index, name in enumerate(valid_names):
        receipt = sample_receipts[name]
        path = valid_dir / f"receipt_{index:02d}_{name}.json"
        _write_json(path, receipt)
        valid_paths.append(path)
    valid_ok = 0
    for path in valid_paths:
        try:
            if verify_standalone_receipt(path)["verified"]:
                valid_ok += 1
        except Exception:  # noqa: BLE001 - counted as failure
            pass
    date_base = sample_receipts["date_2026"]
    metric_base = sample_receipts["metric_nested_negative"]
    mutated: list[tuple[str, dict[str, Any]]] = []

    def add(name: str, base: dict[str, Any], mutate, *, rehash: bool = True) -> None:
        bad = copy.deepcopy(base)
        mutate(bad)
        if rehash:
            bad = _rehash(bad)
        mutated.append((name, bad))

    add("unrehashed_answer_change", date_base,
        lambda d: d.update({"answer": "1999-01-01"}), rehash=False)
    add("unrehashed_branch_value", date_base,
        lambda d: d["branches"][0].update({"value": "1999-01-01"}), rehash=False)
    add("unrehashed_step_derivation", date_base,
        lambda d: d["steps"][0].update({"derivation": "tampered"}), rehash=False)
    add("rehashed_answer_change", date_base,
        lambda d: d.update({"answer": "1999-01-01"}))
    add("rehashed_branch_value_mismatch_rule", date_base,
        lambda d: d["branches"][0].update({"value": "1999-01-01"}))
    add("rehashed_branch_rule_changed", date_base,
        lambda d: d["branches"][0].update({"rule": {"prefix": "9999-"}}))
    add("rehashed_branch_after_step_wrong", date_base,
        lambda d: d["branches"][0].update({"after_step": -1}))
    add("rehashed_branch_removed", date_base,
        lambda d: d.update({"branches": []}))
    add("rehashed_branch_matched_default_bad_rule", date_base,
        lambda d: d["branches"][0].update({"matched": "default"}))
    add("rehashed_branch_order", metric_base,
        lambda d: d.update({"branches": list(reversed(d["branches"]))}))
    add("rehashed_chained_derivation", metric_base,
        lambda d: d.update({"chained_derivation": "tampered"}))
    add("rehashed_step_derivation_and_chain", metric_base,
        lambda d: (
            d["steps"][1].update({"derivation": "tampered"}),
            d.update({
                "chained_derivation": "\n---\n".join(
                    s["derivation"] for s in d["steps"]
                )
            }),
        ))
    mutated_ok = 0
    for name, bad in mutated:
        path = mutated_dir / f"{name}.json"
        _write_json(path, bad)
        try:
            verify_standalone_receipt(path)
        except Exception:  # noqa: BLE001 - rejection is success
            mutated_ok += 1
    return {
        "n_valid": len(valid_paths),
        "valid_verified": valid_ok,
        "n_mutated": len(mutated),
        "mutated_rejected": mutated_ok,
        "valid_files": [p.name for p in valid_paths],
        "mutated_files": [name for name, _ in mutated],
        "ok": (
            len(valid_paths) > 0
            and valid_ok == len(valid_paths)
            and len(mutated) > 0
            and mutated_ok == len(mutated)
        ),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--output", default="artifacts/todo9/t9_33_branching_pipelines"
    )
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    source_program = ControlProgramManifest.from_file(SEALED_SOURCE_MANIFEST)
    source_integrity = source_program.verify_integrity(ROOT)
    existing_specs_digest = core_specs_digest(list(source_program.core_refs))
    all_pipelines = {
        **source_program.authorized_pipelines,
        **copy.deepcopy(BRANCHING_PIPELINE_EXAMPLES),
    }
    selector_tokens = dict(source_program.selector_tokens)
    for chain_id, spec in BRANCHING_PIPELINE_EXAMPLES.items():
        selector_tokens[str(spec["token"])] = f"pipeline:{chain_id}"
    pipeline_tokens = {
        chain_id: str(spec["token"]) for chain_id, spec in all_pipelines.items()
    }
    program = ControlProgramManifest.from_dict({
        **source_program.to_dict(),
        "program_id": "organforge-cpr-v10-branching-pipelines",
        "authorized_pipelines": all_pipelines,
        "selector_tokens": selector_tokens,
        "verifier": {
            **source_program.verifier,
            "selector_tokens": selector_tokens,
            "authorized_pipelines": pipeline_tokens,
        },
        "evidence": {},
        "receipt_sha256": "0" * 64,
        "metadata": {
            "verdict": "PENDING",
            "scope": "branching pipelines (C6)",
        },
        "host_fingerprints": source_program.host_fingerprints,
    })
    pre_integrity = program.verify_integrity(ROOT)
    program_digest = program.program_digest()
    core_refs = set(program.core_refs)

    cases = _case_specs()
    rows: list[dict[str, Any]] = []
    wrong_certified = 0
    route_mismatches = 0
    verify_failures = 0
    for item in cases:
        receipt = execute_authorized_pipeline(
            program=program, selector_token=item["token"],
            prompt=item["prompt"],
            host_fingerprint=next(iter(program.host_fingerprints.values()), ""),
        )
        verified = verify_pipeline_receipt(receipt)["verified"]
        routes = [
            f"{b['node']}:{b['matched']}" for b in receipt.get("branches", [])
        ]
        wrong = bool(
            receipt["certified"] and receipt["answer"] != item["expected_answer"]
        )
        route_ok = receipt["certified"] and routes == item["expected_routes"]
        wrong_certified += int(wrong)
        route_mismatches += int(not route_ok)
        verify_failures += int(not verified)
        rows.append({
            "token": item["token"],
            "chain_id": item["chain"],
            "prompt": item["prompt"],
            "certified": bool(receipt["certified"]),
            "answer": receipt.get("answer"),
            "expected_answer": item["expected_answer"],
            "wrong_certified": wrong,
            "routes": routes,
            "expected_routes": item["expected_routes"],
            "receipt_format": receipt.get("format"),
            "verified_offline": bool(verified),
            "receipt_sha256": receipt.get("receipt_sha256"),
        })
    valid_count = sum(1 for r in rows if r["certified"])

    negative_cases = [
        {
            "name": "invalid_date_falls_to_default_then_fails",
            "token": "P",
            "prompt": "pipeline branch_date_year date=not-a-date days=4",
            "expected_reason_prefix": "step_error:",
            "expected_routes": ["year_route:default"],
        },
        {
            "name": "missing_branch_field",
            "token": "R",
            "prompt": "pipeline branch_metric_route value=10",
            "expected_reason_prefix": "branch_missing_field:mode",
            "expected_routes": [],
        },
        {
            "name": "missing_prompt_field",
            "token": "P",
            "prompt": "pipeline branch_date_year date=2026-03-10",
            "expected_reason_prefix": "pipeline_missing_field:days",
            "expected_routes": [],
        },
        {
            "name": "wrong_chain_for_selector",
            "token": "P",
            "prompt": "pipeline branch_metric_route mode=double value=7",
            "expected_reason_prefix": "pipeline_chain_mismatch:",
            "expected_routes": [],
        },
    ]
    negative_results = []
    negative_ok = True
    for neg in negative_cases:
        rec = execute_authorized_pipeline(
            program=program, selector_token=neg["token"], prompt=neg["prompt"]
        )
        routes = [f"{b['node']}:{b['matched']}" for b in rec.get("branches", [])]
        ok = bool(
            not rec["certified"]
            and str(rec.get("reason", "")).startswith(neg["expected_reason_prefix"])
            and routes == neg["expected_routes"]
        )
        negative_ok = negative_ok and ok
        negative_results.append({
            "name": neg["name"],
            "certified": bool(rec["certified"]),
            "reason": rec.get("reason"),
            "routes": routes,
            "ok": ok,
        })

    batch_requests = [
        {"selector": item["token"], "prompt": item["prompt"]}
        for item in cases[:6]
    ]
    sequential = [
        execute_authorized_pipeline(
            program=program, selector_token=req["selector"], prompt=req["prompt"]
        ) for req in batch_requests
    ]
    batch = execute_pipelines_batch(program=program, requests=batch_requests)
    batch_equal = bool(
        batch["certified"]
        and len(batch["receipts"]) == len(sequential)
        and [r["receipt_sha256"] for r in batch["receipts"]]
        == [r["receipt_sha256"] for r in sequential]
    )

    sample_prompts = {
        "date_2026": ("P", "pipeline branch_date_year date=2026-03-10 days=5"),
        "date_2025": ("P", "pipeline branch_date_year date=2025-12-20 days=3"),
        "date_2024": ("P", "pipeline branch_date_year date=2024-02-28 days=4"),
        "metric_double": ("R", "pipeline branch_metric_route mode=double value=7"),
        "metric_nested_negative": (
            "R", "pipeline branch_metric_route mode=nested value=-5"
        ),
        "metric_nested_positive": (
            "R", "pipeline branch_metric_route mode=nested value=4"
        ),
        "metric_default": ("R", "pipeline branch_metric_route mode=other value=10"),
    }
    sample_receipts = {
        name: execute_authorized_pipeline(
            program=program, selector_token=token, prompt=prompt
        )
        for name, (token, prompt) in sample_prompts.items()
    }
    golden = _freeze_receipts(out, sample_receipts)

    existing_linear = sorted(
        (SEALED_SOURCE_MANIFEST.parent / "receipts").glob("*.json")
    )
    existing_linear_verified = 0
    for path in existing_linear:
        rec = json.loads(path.read_text(encoding="utf-8"))
        if verify_pipeline_receipt(rec)["verified"]:
            existing_linear_verified += 1

    tampered_core_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "authorized_pipelines": {
            **program.authorized_pipelines,
            "branch_date_year": {
                **copy.deepcopy(program.authorized_pipelines["branch_date_year"]),
            },
        },
    })
    tampered_core_program.authorized_pipelines["branch_date_year"]["steps"][1][
        "branch"
    ]["cases"][0]["steps"][0]["core"] = "evil_core"
    tampered_core_integrity_ok = tampered_core_program.verify_integrity(ROOT)[
        "checks"
    ]["authorized_pipelines"]
    tampered_rule_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "authorized_pipelines": {
            **program.authorized_pipelines,
            "branch_date_year": {
                **copy.deepcopy(program.authorized_pipelines["branch_date_year"]),
            },
        },
    })
    tampered_rule_program.authorized_pipelines["branch_date_year"]["steps"][1][
        "branch"
    ]["cases"][0] = {"regex": "2026-", "steps": []}
    tampered_rule_integrity_ok = tampered_rule_program.verify_integrity(ROOT)[
        "checks"
    ]["authorized_pipelines"]
    tampered_dup_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "authorized_pipelines": copy.deepcopy(program.authorized_pipelines),
    })
    tampered_dup_program.authorized_pipelines["branch_metric_route"]["steps"][1][
        "branch"
    ]["cases"][1]["steps"][0]["branch"]["id"] = "metric_route"
    tampered_dup_integrity_ok = tampered_dup_program.verify_integrity(ROOT)[
        "checks"
    ]["authorized_pipelines"]
    tampered_token_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "authorized_pipelines": copy.deepcopy(program.authorized_pipelines),
    })
    tampered_token_program.authorized_pipelines["branch_date_year"]["token"] = "Q"
    tampered_token_ok = tampered_token_program.verify_integrity(ROOT)["ok"]
    limited_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "core_refs": [c for c in program.core_refs if c != "date_arith"],
    })
    unauthorized_exec = execute_authorized_pipeline(
        program=limited_program, selector_token="P",
        prompt="pipeline branch_date_year date=2026-03-10 days=5",
    )
    tampered_exec = execute_authorized_pipeline(
        program=tampered_core_program, selector_token="P",
        prompt="pipeline branch_date_year date=2026-03-10 days=5",
    )

    program.receipt_sha256 = "0" * 64
    program.evidence = {}
    program.metadata = {
        "verdict": "PENDING",
        "scope": "branching pipelines (C6)",
    }
    manifest_path = out / "control_program_manifest.json"
    program.save(manifest_path)
    cli_plan_receipt = out / "cli_branch_receipt.json"
    cli_plan_rc, _ = _run([
        "organforge", "capability", "plan",
        "--manifest", str(manifest_path),
        "--selector", "P",
        "--prompt", "pipeline branch_date_year date=2026-03-10 days=5",
        "--receipt-json", str(cli_plan_receipt),
    ])
    cli_verify_rc, _ = _run(["organforge", "verify", str(cli_plan_receipt)]) \
        if cli_plan_receipt.exists() else (1, "")
    cli_frozen_rcs = []
    for path in sorted((out / "receipts" / "valid").glob("*.json")):
        rc, _ = _run(["organforge", "verify", str(path)])
        cli_frozen_rcs.append(rc == 0)
    cli_result = {
        "capability_plan_branch_rc": cli_plan_rc == 0,
        "standalone_branch_receipt_verify_rc": cli_verify_rc == 0,
        "frozen_valid_cli_verify_all": (
            len(cli_frozen_rcs) == golden["n_valid"] and all(cli_frozen_rcs)
        ),
        "frozen_valid_cli_count": len(cli_frozen_rcs),
    }
    cli_ok = bool(
        cli_plan_rc == 0 and cli_verify_rc == 0
        and len(cli_frozen_rcs) == golden["n_valid"] and all(cli_frozen_rcs)
    )
    invariants = {
        "source_manifest_still_verifies": bool(source_integrity["ok"]),
        "existing_core_specs_digest_unchanged": (
            existing_specs_digest == SEALED_CORE_SPECS_DIGEST
            and source_program.verifier.get("core_specs_sha256")
            == existing_specs_digest
        ),
        "existing_linear_pipeline_receipts_verified": (
            len(existing_linear) > 0
            and existing_linear_verified == len(existing_linear)
        ),
        "branch_specs_validate": all(
            validate_pipeline_spec(spec, core_refs)["valid"]
            for spec in BRANCHING_PIPELINE_EXAMPLES.values()
        ),
        "manifest_declarative_branch_pipelines_bound": bool(pre_integrity["ok"]),
        "all_generated_branch_cases_certified": valid_count == len(cases),
        "zero_wrong_certified": wrong_certified == 0,
        "zero_branch_route_mismatches": route_mismatches == 0,
        "all_branch_receipts_verified_offline": verify_failures == 0,
        "negative_branch_cases_rejected": negative_ok,
        "batch_matches_sequential_receipts": batch_equal,
        "golden_branch_receipts_frozen_verified": bool(golden["ok"]),
        "manifest_branch_core_tamper_rejected": not tampered_core_integrity_ok,
        "manifest_branch_rule_tamper_rejected": not tampered_rule_integrity_ok,
        "manifest_duplicate_branch_id_rejected": not tampered_dup_integrity_ok,
        "manifest_pipeline_token_tamper_rejected": not tampered_token_ok,
        "limited_core_refs_exec_rejected": (
            not unauthorized_exec["certified"]
            and unauthorized_exec["reason"] == "pipeline_spec_invalid"
        ),
        "tampered_branch_exec_rejected": (
            not tampered_exec["certified"]
            and tampered_exec["reason"] == "pipeline_spec_invalid"
        ),
        "cli_plan_and_offline_verify": cli_ok,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-branching-pipelines-v1",
        "verdict": verdict,
        "source_manifest": str(SEALED_SOURCE_MANIFEST.relative_to(ROOT)),
        "source_manifest_integrity": source_integrity,
        "program_id": program.program_id,
        "program_digest": program_digest,
        "pre_receipt_integrity": pre_integrity,
        "existing_pipeline_receipts": {
            "n": len(existing_linear),
            "verified": existing_linear_verified,
        },
        "existing_core_specs_sha256": existing_specs_digest,
        "sealed_core_specs_sha256": SEALED_CORE_SPECS_DIGEST,
        "authorized_pipelines": {
            chain_id: {
                "token": spec["token"],
                "has_branches": chain_id in BRANCHING_PIPELINE_EXAMPLES,
                "validation": validate_pipeline_spec(spec, core_refs),
            }
            for chain_id, spec in program.authorized_pipelines.items()
        },
        "execution": {
            "n_cases": len(cases),
            "n_certified": valid_count,
            "wrong_certified": wrong_certified,
            "route_mismatches": route_mismatches,
            "offline_verify_failures": verify_failures,
            "n_dates": sum(1 for c in cases if c["chain"] == "branch_date_year"),
            "n_metrics": sum(1 for c in cases if c["chain"] == "branch_metric_route"),
            "rows": rows,
        },
        "negative": negative_results,
        "batch": {
            "n": len(batch_requests),
            "certified": bool(batch["certified"]),
            "receipts_equal_sequential": batch_equal,
        },
        "golden_corpus": golden,
        "cli": cli_result,
        "manifest_tamper": {
            "core_tamper_integrity_ok": tampered_core_integrity_ok,
            "rule_tamper_integrity_ok": tampered_rule_integrity_ok,
            "duplicate_id_integrity_ok": tampered_dup_integrity_ok,
            "pipeline_token_tamper_ok": tampered_token_ok,
            "limited_core_refs_reason": unauthorized_exec.get("reason"),
            "tampered_branch_exec_reason": tampered_exec.get("reason"),
        },
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    run_db = out / "run.db"
    sealed = seal_bundle(run_db, "branching_pipelines", report, verdict, {
        "cases": len(cases),
        "wrong_certified": wrong_certified,
        "route_mismatches": route_mismatches,
        "offline_verify_failures": verify_failures,
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    program.receipt_sha256 = sha256_file(run_db)
    program.evidence = {
        "receipt": str(run_db.relative_to(ROOT)),
        "prereg": str((ROOT / "artifacts" / "todo9" / "preregistration.md"
                       ).relative_to(ROOT)),
    }
    program.metadata = {
        "verdict": verdict,
        "scope": "branching pipelines (C6)",
    }
    program.save(manifest_path)
    final_integrity = program.verify_integrity(ROOT)
    report["manifest_final_integrity"] = final_integrity
    report["invariants"]["post_manifest_integrity"] = bool(final_integrity["ok"])
    if not final_integrity["ok"]:
        report["verdict"] = "HOLD"
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "verdict": report["verdict"],
        "execution": {
            k: v for k, v in report["execution"].items() if k != "rows"
        },
        "golden_corpus": golden,
        "invariants": report["invariants"],
        "final_integrity_ok": final_integrity["ok"],
        "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
