"""TODO10 W14 T9_37: reasoner/verifier loop and trace proofs."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from organforge.capability.control_program import new_control_program
from organforge.capability.reasoner import (
    ReasonerLoop, aggregate_trace, verify_trace_bundle,
)
from organforge.capability.runtime import CoreRuntime
from organforge.grounding.cpr import CORE_SPECS
from organforge.grounding import declarative_core as dc

ROOT = Path(__file__).resolve().parents[3]
PREREG = ROOT / "artifacts" / "todo9" / "preregistration.md"
GOLDEN = ROOT / "artifacts" / "todo9" / "t9_14_golden_receipts"


def _program() -> object:
    return new_control_program(
        program_id="test-reasoner",
        core_refs=list(CORE_SPECS),
        prereg_sha256=hashlib.sha256(PREREG.read_bytes()).hexdigest(),
        declarative_cores={
            "unit_convert": {
                "spec": dc.unit_convert_declarative_spec(),
                "spec_sha256": dc.declarative_spec_digest(
                    dc.unit_convert_declarative_spec()
                ),
            },
        },
        execution_modes={"unit_convert": "dual"},
    )


def test_trace_aggregation_verifies_and_rejects_tamper():
    entries = [
        {"kind": "solve", "status": "certified", "answer": "7"},
        {"kind": "verify", "status": "abstain", "reason": "derivation_rejected"},
        {"kind": "final_answer", "status": "certified", "answer": "7"},
    ]
    bundle = aggregate_trace(entries, final_answer_index=2)
    assert verify_trace_bundle(bundle)["verified"] is True
    tampered = copy.deepcopy(bundle)
    tampered["entries"][0]["answer"] = "999"
    assert verify_trace_bundle(tampered)["verified"] is False
    tampered = copy.deepcopy(bundle)
    tampered["root"] = "0" * 64
    assert verify_trace_bundle(tampered)["verified"] is False
    tampered = copy.deepcopy(bundle)
    tampered["bundle_sha256"] = "0" * 64
    assert verify_trace_bundle(tampered)["verified"] is False
    tampered = copy.deepcopy(bundle)
    tampered["final_answer_index"] = 99
    assert verify_trace_bundle(tampered)["verified"] is False


def test_reasoner_delegate_verify_repair_and_describe():
    loop = ReasonerLoop(_program())
    prompt = "unit_convert value=12 from=km to=mi"
    env = loop.solve(prompt, core_id="unit_convert")
    assert env["status"] == "certified"
    assert env["execution_path"] == "dual"
    accepted = loop.verify(
        {"derivation": env["derivation"], "answer": env["answer"]},
        prompt=prompt, core_id="unit_convert", expected=env["answer"],
    )
    assert accepted["status"] == "certified"
    rejected = loop.verify(
        {"derivation": "answer: __TAMPER__", "answer": "0"},
        prompt=prompt, core_id="unit_convert", expected=env["answer"],
    )
    assert rejected["status"] == "abstain"
    assert rejected["reason"] == "dual_mode_rejected"
    assert rejected["repair_hints"]
    again = loop.verify(
        {"derivation": "answer: __TAMPER__", "answer": "0"},
        prompt=prompt, core_id="unit_convert", expected=env["answer"],
    )
    assert (again["status"], again["reason"]) == (
        rejected["status"], rejected["reason"]
    )
    cards = loop.describe()
    assert cards["format"] == "organforge-capability-card-v1"
    assert len(cards["cores"]) == len(CORE_SPECS)


def test_reasoner_gsm8k_gold_rationale_verification():
    loop = ReasonerLoop(_program())
    valid = json.loads((
        GOLDEN / "corpus" / "valid" / "receipt_08_gsm8k_arith.json"
    ).read_text(encoding="utf-8"))
    env = loop.verify(
        {"derivation": valid["derivation"], "answer": valid["answer"]},
        prompt=valid["prompt"], core_id="gsm8k_arith",
        expected=valid["expected"],
    )
    assert env["status"] == "certified"
    assert env["reason"] == "gold_derivation_certified"
    mutated = json.loads((
        GOLDEN / "corpus" / "mutated"
        / "receipt_08_gsm8k_arith__derivation_swap.json"
    ).read_text(encoding="utf-8"))
    rejected = loop.verify(
        {"derivation": mutated["derivation"]},
        prompt=mutated["prompt"], core_id="gsm8k_arith",
        expected=mutated["expected"],
    )
    assert rejected["status"] == "abstain"
    missing = loop.verify(
        {"derivation": valid["derivation"]},
        prompt=valid["prompt"], core_id="gsm8k_arith", expected=None,
    )
    assert missing["status"] == "abstain"
    assert missing["reason"] == "missing_gold_answer"
    assert missing["repair_hints"]


def test_reasoner_replay_receipt_matches_golden_labels():
    runtime = CoreRuntime(_program())
    corpus = json.loads((GOLDEN / "corpus_manifest.json").read_text(
        encoding="utf-8"
    ))
    passed = 0
    for entry in corpus["entries"]:
        raw = json.loads((GOLDEN / entry["path"]).read_text(encoding="utf-8"))
        result = runtime.replay_receipt(raw)
        assert bool(result["verified"]) == bool(entry["valid"]), entry["path"]
        passed += 1
    assert passed == len(corpus["entries"])
    raw = json.loads((
        GOLDEN / "corpus" / "valid" / "receipt_00_z8_ledger.json"
    ).read_text(encoding="utf-8"))
    tampered = copy.deepcopy(raw)
    tampered["answer"] = "999999"
    assert runtime.replay_receipt(tampered)["verified"] is False
