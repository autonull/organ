"""TODO10 P0/P1/P3: exact cores, portable manifest, receipt verification."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from organforge.capability.control_program import (
    ControlProgramManifest, new_control_program,
)
from organforge.grounding.cpr import (
    ABSTAIN_TOKEN, CORE_SPECS, SELECTOR_TO_CORE, certify_core, core_spec_digest,
    verify_delegation_receipt,
)

ROOT = Path(__file__).resolve().parents[3]


def _curriculum_item(task: str, index: int = 0) -> dict:
    data = json.loads(
        (ROOT / "artifacts" / "todo9" / "t9_1_curriculum" / f"{task}.json").read_text()
    )
    return data["ood"][index]


def test_core_specs_unique_and_stable():
    assert len(CORE_SPECS) >= 4
    selectors = [s["selector"] for s in CORE_SPECS.values()]
    assert len(set(selectors)) == len(selectors)
    assert ABSTAIN_TOKEN not in selectors
    assert SELECTOR_TO_CORE[ABSTAIN_TOKEN] == "QUIET_HOST"
    assert all(len(digest) == 64 for digest in map(core_spec_digest, CORE_SPECS))


@pytest.mark.parametrize("task", ["z8_ledger", "z4_kv_arith", "ast_boolean"])
def test_certify_core_accepts_exact_derivation(task):
    item = _curriculum_item(task)
    cert = certify_core(task, item["prompt"], item["compact_derivation"], item["answer"])
    assert cert["certified"] is True
    assert cert["core_spec_sha256"] == core_spec_digest(task)


def test_certify_core_rejects_replay_and_wrong_core():
    a = _curriculum_item("z8_ledger")
    b = _curriculum_item("z8_ledger", 1)
    bad = certify_core("z8_ledger", a["prompt"], b["compact_derivation"], a["answer"])
    assert bad["certified"] is False
    wrong_core = certify_core("z4_kv_arith", a["prompt"], a["compact_derivation"], a["answer"])
    assert wrong_core["certified"] is False


def test_control_program_manifest_integrity():
    prereg = ROOT / "artifacts" / "todo9" / "preregistration.md"
    m = new_control_program(
        program_id="test-program", core_refs=list(CORE_SPECS),
        prereg_sha256=__import__("hashlib").sha256(prereg.read_bytes()).hexdigest(),
    )
    assert m.verify_integrity()["ok"] is True
    assert len(m.program_digest()) == 64
    tampered = ControlProgramManifest.from_dict(m.to_dict())
    tampered.gate["false_fire_max"] = 5
    assert tampered.verify_integrity()["ok"] is False
    tampered = ControlProgramManifest.from_dict(m.to_dict())
    tampered.selector_tokens["A"] = "z4_kv_arith"
    assert tampered.verify_integrity()["ok"] is False


def test_delegation_receipt_tamper_detection():
    item = _curriculum_item("z8_ledger")
    cert = certify_core("z8_ledger", item["prompt"], item["compact_derivation"], item["answer"])
    receipt = {
        "core_id": "z8_ledger",
        "selector_token": CORE_SPECS["z8_ledger"]["selector"],
        "core_spec_sha256": cert["core_spec_sha256"],
        "derivation_sha256": cert["derivation_sha256"],
        "answer": cert["answer"],
        "program_digest": "a" * 64,
        "host_fingerprint": "fp-0",
    }
    kwargs = {"prompt": item["prompt"], "derivation": item["compact_derivation"],
              "expected": item["answer"], "program_digest": "a" * 64,
              "host_fingerprint": "fp-0"}
    assert verify_delegation_receipt(receipt, **kwargs)["verified"] is True
    for field, bad in (("core_spec_sha256", "0" * 64),
                       ("derivation_sha256", "1" * 64),
                       ("answer", "9999"),
                       ("selector_token", "Q"),
                       ("program_digest", "2" * 64),
                       ("host_fingerprint", "fp-other")):
        tampered = copy.deepcopy(receipt)
        tampered[field] = bad
        assert verify_delegation_receipt(tampered, **kwargs)["verified"] is False
    assert verify_delegation_receipt(
        receipt, **{**kwargs, "derivation": _curriculum_item("z8_ledger", 1)["compact_derivation"]}
    )["verified"] is False
