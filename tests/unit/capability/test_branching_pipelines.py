"""TODO10 W11 C6: manifest-authorized branching pipelines."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from organforge.capability.control_program import ControlProgramManifest, new_control_program
from organforge.capability.pipeline import (
    BRANCHING_PIPELINE_EXAMPLES,
    DEFAULT_AUTHORIZED_PIPELINES,
    PIPELINE_RECEIPT_V2,
    execute_authorized_pipeline,
    execute_pipelines_batch,
    validate_pipeline_spec,
    verify_pipeline_receipt,
)
from organforge.evidence.receipts import ReceiptError
from organforge.evidence.verify import verify_standalone_receipt
from organforge.grounding.cpr import CORE_SPECS, sha256_canonical


def _program():
    return new_control_program(
        program_id="branching-test",
        core_refs=list(CORE_SPECS),
        prereg_sha256="0" * 64,
        authorized_pipelines={
            **DEFAULT_AUTHORIZED_PIPELINES, **BRANCHING_PIPELINE_EXAMPLES
        },
    )


def _rehash_pipeline(receipt: dict) -> dict:
    out = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    out["receipt_sha256"] = sha256_canonical(out)
    return out


def test_branching_manifest_validates_and_rejects_tamper():
    program = _program()
    assert program.verify_integrity()["ok"] is True
    assert validate_pipeline_spec(
        BRANCHING_PIPELINE_EXAMPLES["branch_date_year"], program.core_refs
    )["valid"] is True
    bad_core = copy.deepcopy(program.to_dict())
    bad_core["authorized_pipelines"]["branch_date_year"]["steps"][1]["branch"][
        "cases"
    ][0]["steps"][0]["core"] = "evil_core"
    assert ControlProgramManifest.from_dict(bad_core).verify_integrity()[
        "checks"
    ]["authorized_pipelines"] is False
    bad_rule = copy.deepcopy(program.to_dict())
    bad_rule["authorized_pipelines"]["branch_date_year"]["steps"][1]["branch"][
        "cases"
    ][0] = {
        "regex": "2026-", "steps": [],
    }
    assert ControlProgramManifest.from_dict(bad_rule).verify_integrity()[
        "checks"
    ]["authorized_pipelines"] is False
    duplicate = copy.deepcopy(program.to_dict())
    duplicate["authorized_pipelines"]["branch_metric_route"]["steps"][1]["branch"][
        "cases"
    ][1]["steps"][0]["branch"]["id"] = "metric_route"
    assert ControlProgramManifest.from_dict(duplicate).verify_integrity()[
        "checks"
    ]["authorized_pipelines"] is False
    limited = [c for c in program.core_refs if c != "date_arith"]
    assert validate_pipeline_spec(
        BRANCHING_PIPELINE_EXAMPLES["branch_date_year"], limited
    )["valid"] is False
    limited_program = ControlProgramManifest.from_dict({
        **program.to_dict(), "core_refs": limited,
    })
    rejected = execute_authorized_pipeline(
        program=limited_program, selector_token="P",
        prompt="pipeline branch_date_year date=2026-03-10 days=5",
    )
    assert rejected["certified"] is False
    assert rejected["reason"] == "pipeline_spec_invalid"
    nested = {"steps": [{"core": "unit_convert", "prompt": "x"}]}
    for _ in range(6):
        nested = {"steps": [{"branch": {
            "id": f"b{len(str(nested))}",
            "on": "prev",
            "cases": [{"equals": "x", "steps": nested["steps"]}],
        }}]}
    assert validate_pipeline_spec(nested)["valid"] is False
    wide = {"steps": [
        {"core": "unit_convert", "prompt": "unit_convert value=1 from=m to=cm"}
        for _ in range(65)
    ]}
    assert validate_pipeline_spec(wide)["valid"] is False


def test_branching_executes_routes_verifies_offline_and_batches(tmp_path):
    program = _program()
    cases = [
        ("P", "pipeline branch_date_year date=2026-03-10 days=5", "2026-03-15",
         ["year_route:0"]),
        ("P", "pipeline branch_date_year date=2025-12-20 days=3", "2025-12-17",
         ["year_route:1"]),
        ("P", "pipeline branch_date_year date=2024-02-28 days=4", "2024-02-29",
         ["year_route:default"]),
        ("R", "pipeline branch_metric_route mode=double value=7", "14",
         ["metric_route:0"]),
        ("R", "pipeline branch_metric_route mode=nested value=-5", "6",
         ["metric_route:1", "sign_route:0"]),
        ("R", "pipeline branch_metric_route mode=nested value=4", "5",
         ["metric_route:1", "sign_route:default"]),
        ("R", "pipeline branch_metric_route mode=other value=10", "9",
         ["metric_route:default"]),
    ]
    receipts = []
    for token, prompt, expected_answer, expected_routes in cases:
        receipt = execute_authorized_pipeline(
            program=program, selector_token=token, prompt=prompt
        )
        assert receipt["certified"] is True
        assert receipt["answer"] == expected_answer
        assert receipt["format"] == PIPELINE_RECEIPT_V2
        assert [f"{b['node']}:{b['matched']}" for b in receipt["branches"]] == (
            expected_routes
        )
        assert verify_pipeline_receipt(receipt)["verified"] is True
        receipts.append(receipt)
    path = tmp_path / "branch_receipt.json"
    path.write_text(json.dumps(receipts[4], indent=2, sort_keys=True), encoding="utf-8")
    assert verify_standalone_receipt(path)["verified"] is True
    failed_date = execute_authorized_pipeline(
        program=program, selector_token="P",
        prompt="pipeline branch_date_year date=not-a-date days=4",
    )
    assert failed_date["certified"] is False
    assert failed_date["reason"].startswith("step_error:")
    failed_field = execute_authorized_pipeline(
        program=program, selector_token="R",
        prompt="pipeline branch_metric_route value=10",
    )
    assert failed_field["certified"] is False
    assert failed_field["reason"] == "branch_missing_field:mode"
    requests = [
        {"selector": token, "prompt": prompt}
        for token, prompt, _, _ in cases[:3]
    ]
    sequential = [
        execute_authorized_pipeline(
            program=program, selector_token=r["selector"], prompt=r["prompt"]
        ) for r in requests
    ]
    batch = execute_pipelines_batch(program=program, requests=requests)
    assert batch["certified"] is True
    assert [r["receipt_sha256"] for r in batch["receipts"]] == [
        r["receipt_sha256"] for r in sequential
    ]


def test_branching_receipt_tamper_rejected_and_legacy_v1_still_verifies():
    program = _program()
    receipt = execute_authorized_pipeline(
        program=program, selector_token="R",
        prompt="pipeline branch_metric_route mode=nested value=-5",
    )
    assert verify_pipeline_receipt(receipt)["verified"] is True
    legacy = execute_authorized_pipeline(
        program=program, selector_token="M",
        prompt="pipeline convert_then_eval value=2 u_from=m u_to=cm mult=3 add=1",
    )
    assert legacy["format"] == "organforge-pipeline-receipt-v1"
    assert verify_pipeline_receipt(legacy)["verified"] is True

    def rejected(mutate):
        bad = copy.deepcopy(receipt)
        mutate(bad)
        bad = _rehash_pipeline(bad)
        assert verify_pipeline_receipt(bad)["verified"] is False

    rejected(lambda d: d["branches"][0].update({"value": "tampered"}))
    rejected(lambda d: d["branches"][0].update({"rule": {"equals": "other"}}))
    rejected(lambda d: d["branches"][1].update({"after_step": -1}))
    rejected(lambda d: d["branches"][1].update({"matched": "default"}))
    rejected(lambda d: d["branches"][1].update({"parent": "ghost"}))
    rejected(lambda d: d.update({"branches": list(reversed(d["branches"]))}))
    rejected(lambda d: d.update({"branches": []}))
    rejected(lambda d: d.update({"chained_derivation": "tampered"}))
    rejected(lambda d: d.update({"answer": "999"}))
    rejected(lambda d: d["steps"][0].update({"answer": "999"}))
    unrehashed = copy.deepcopy(receipt)
    unrehashed["branches"][0]["value"] = "tampered"
    assert verify_pipeline_receipt(unrehashed)["reason"] == "receipt_sha256_mismatch"


def test_branching_frozen_receipts_verify_offline():
    root = Path(__file__).resolve().parents[3]
    receipts = root / "artifacts/todo9/t9_33_branching_pipelines/receipts"
    valid = sorted((receipts / "valid").glob("*.json"))
    mutated = sorted((receipts / "mutated").glob("*.json"))
    assert len(valid) == 7
    assert len(mutated) == 12
    for path in valid:
        assert verify_standalone_receipt(path)["verified"] is True
    for path in mutated:
        with pytest.raises(ReceiptError):
            verify_standalone_receipt(path)
