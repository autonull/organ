"""TODO10 W1 C5: manifest-authorized pipeline planner."""
from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pytest

from organforge.capability.control_program import (
    ControlProgramManifest, new_control_program,
)
from organforge.capability.pipeline import (
    DEFAULT_AUTHORIZED_PIPELINES, execute_authorized_pipeline,
    verify_pipeline_receipt,
)
from organforge.evidence.verify import verify_standalone_receipt
from organforge.grounding.cpr import CORE_SPECS
from tools.t11_data import pipeline_items

ROOT = Path(__file__).resolve().parents[3]


def _program() -> ControlProgramManifest:
    prereg = ROOT / "artifacts" / "todo9" / "preregistration.md"
    return new_control_program(
        program_id="test-planner", core_refs=list(CORE_SPECS),
        prereg_sha256=hashlib.sha256(prereg.read_bytes()).hexdigest(),
        authorized_pipelines=DEFAULT_AUTHORIZED_PIPELINES,
    )


def test_manifest_with_authorized_pipelines_verifies_and_rejects_tamper():
    program = _program()
    assert program.verify_integrity()["ok"] is True
    assert program.selector_tokens["M"] == "pipeline:convert_then_eval"
    assert program.selector_tokens["N"] == "pipeline:json_then_convert"
    assert program.selector_tokens["O"] == "pipeline:extract_then_date"
    tampered = ControlProgramManifest.from_dict(program.to_dict())
    tampered.authorized_pipelines["convert_then_eval"]["token"] = "Q"
    assert tampered.verify_integrity()["ok"] is False


def test_authorized_pipeline_executes_verifies_offline_and_rejects_mismatch(tmp_path):
    program = _program()
    for item in pipeline_items(2, seed=99, heldout=True):
        receipt = execute_authorized_pipeline(
            program=program, selector_token=item["selector"],
            prompt=item["prompt"],
        )
        assert receipt["certified"] is True, receipt
        assert verify_pipeline_receipt(receipt)["verified"] is True
        path = tmp_path / f"{item['chain_id']}.json"
        path.write_text(json.dumps(receipt, sort_keys=True), encoding="utf-8")
        assert verify_standalone_receipt(path)["verified"] is True
    sample = pipeline_items(1, seed=99, heldout=True)[0]
    wrong_token = next(
        spec["token"] for chain, spec in DEFAULT_AUTHORIZED_PIPELINES.items()
        if chain != sample["chain_id"]
    )
    mismatch = execute_authorized_pipeline(
        program=program, selector_token=wrong_token, prompt=sample["prompt"],
    )
    assert mismatch["certified"] is False
    assert mismatch["reason"].startswith("pipeline_chain_mismatch")
    abstain = execute_authorized_pipeline(
        program=program, selector_token="Q", prompt=sample["prompt"],
    )
    assert abstain["certified"] is False
    assert abstain["reason"].startswith("selection_not_pipeline")
