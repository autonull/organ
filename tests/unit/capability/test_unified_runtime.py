"""TODO10 W14 T9_36: unified CoreRuntime modes, envelope, and parity."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

import pytest

from organforge.capability.control_program import (
    ControlProgramManifest, new_control_program,
)
from organforge.capability.pipeline import (
    execute_pipeline, verify_pipeline_receipt,
)
from organforge.capability.runtime import CoreRuntime, describe_capabilities
from organforge.capability.reasoner import verify_trace_bundle
from organforge.grounding import declarative_core as dc
from organforge.grounding import dual_core
from organforge.grounding.cpr import (
    CORE_SPECS, core_spec_digest, verify_delegation_receipt,
)
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace

ROOT = Path(__file__).resolve().parents[3]
PREREG = ROOT / "artifacts" / "todo9" / "preregistration.md"


def _prereg_sha() -> str:
    return hashlib.sha256(PREREG.read_bytes()).hexdigest()


def _program(*, modes: dict[str, str] | None = None,
             specs: dict[str, dict] | None = None) -> ControlProgramManifest:
    declarative = specs or {
        cid: {"spec": dc.default_declarative_spec(cid),
              "spec_sha256": dc.declarative_spec_digest(
                  dc.default_declarative_spec(cid))}
        for cid in dc.DECLARATIVE_SPEC_FACTORIES
    }
    program = new_control_program(
        program_id="test-unified-runtime",
        core_refs=list(CORE_SPECS),
        prereg_sha256=_prereg_sha(),
        declarative_cores=declarative,
        execution_modes=modes or {},
    )
    program.host_fingerprints = {"SmolLM2-135M-Instruct": "fp-test"}
    return program


def test_execution_modes_manifest_validation_and_legacy_digest():
    sealed = ControlProgramManifest.from_file(
        ROOT / "artifacts" / "todo9" / "t9_35_declarative_calendar_core"
        / "control_program_manifest.json"
    )
    assert sealed.verify_integrity(ROOT)["ok"] is True
    assert "execution_modes" not in sealed.to_dict()
    digest_before = sealed.program_digest()
    program = _program(modes={"unit_convert": "dual"})
    assert program.verify_integrity(ROOT)["ok"] is True
    assert program.program_digest() != digest_before
    bad_mode = ControlProgramManifest.from_dict({
        **program.to_dict(), "execution_modes": {"unit_convert": "unsafe"},
    })
    assert bad_mode.verify_integrity(ROOT)["ok"] is False
    missing_spec = _program(
        modes={"z8_ledger": "declarative"},
        specs={"unit_convert": program.declarative_cores["unit_convert"]},
    )
    assert missing_spec.verify_integrity(ROOT)["ok"] is False


@pytest.mark.parametrize("core_id,prompt", [
    ("unit_convert", "unit_convert value=12 from=km to=mi"),
    ("date_arith", "date_arith start=2024-02-28 op=add_days value=3"),
    ("sql_query",
     'sql_query table=t\nrows: [{"name":"a","value":7}]\n'
     "query: SELECT value FROM t WHERE name='a'"),
    ("ast_boolean",
     "Evaluate the boolean expression step by step.\nTrue and False\n"
     "End with 'answer: True' or 'answer: False'."),
    ("calendar_arith", "calendar_arith op=weekday date=2026-12-26"),
])
def test_runtime_modes_agree_for_declarative_cores(core_id, prompt):
    runtime = CoreRuntime(_program())
    answers = {}
    derivations = {}
    for mode in ("incumbent", "declarative", "dual"):
        env = runtime.solve(prompt, core_id=core_id, mode=mode)
        assert env["status"] == "certified", env
        assert env["format"] == "organforge-capability-envelope-v1"
        assert env["execution_path"] == mode
        assert env["receipt"]["certified"] is True
        assert env["core_spec_sha256"] == core_spec_digest(core_id)
        answers[mode] = env["answer"]
        derivations[mode] = env["derivation"]
    assert len(set(answers.values())) == 1
    assert len(set(derivations.values())) == 1


def test_dual_disagreement_and_tampered_spec_abstain():
    program = _program(modes={"unit_convert": "dual"})
    runtime = CoreRuntime(program)
    prompt = "unit_convert value=10 from=km to=mi"
    dual_core.force_disagreement("unit_convert")
    try:
        for mode in ("incumbent", "declarative", "dual"):
            env = runtime.solve(prompt, core_id="unit_convert", mode=mode)
            assert env["status"] != "certified"
            assert env["answer"] == ""
            assert env["receipt"] is None
    finally:
        dual_core.clear_forced_disagreement()
    tampered_spec = copy.deepcopy(program.declarative_cores["unit_convert"]["spec"])
    tampered_spec["tables"]["units"]["km"]["factor"] = "2"
    tampered = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {
            **program.declarative_cores,
            "unit_convert": {
                "spec": tampered_spec,
                "spec_sha256": dc.declarative_spec_digest(tampered_spec),
            },
        },
    })
    env = CoreRuntime(tampered).solve(prompt, core_id="unit_convert", mode="dual")
    assert env["status"] == "abstain"
    assert env["answer"] == ""
    assert env["reason"] == "dual_mode_disagreement"
    assert env["dual_check"]["agreed"] is False
    assert env["dual_check"]["incumbent_answer"] != env["dual_check"]["declarative_answer"]


def test_verify_candidate_and_describe():
    program = _program(modes={"unit_convert": "dual"})
    runtime = CoreRuntime(program)
    prompt = "unit_convert value=12 from=km to=mi"
    env = runtime.solve(prompt, core_id="unit_convert")
    ok = runtime.verify_candidate(
        {"derivation": env["derivation"], "answer": env["answer"]},
        prompt=prompt, core_id="unit_convert", expected=env["answer"],
    )
    assert ok["status"] == "certified"
    bad_answer = runtime.verify_candidate(
        {"derivation": env["derivation"], "answer": "999999"},
        prompt=prompt, core_id="unit_convert", expected=env["answer"],
    )
    assert bad_answer["status"] == "abstain"
    assert bad_answer["reason"] == "candidate_answer_mismatch"
    assert bad_answer["repair_hints"]
    bad_derivation = runtime.verify_candidate(
        "answer: __TAMPER__", prompt=prompt, core_id="unit_convert",
        expected=env["answer"],
    )
    assert bad_derivation["status"] == "abstain"
    assert bad_derivation["repair_hints"]
    cards = describe_capabilities(program)
    assert cards["format"] == "organforge-capability-card-v1"
    assert len(cards["cores"]) == len(CORE_SPECS)
    assert all(card["example_prompts"] for card in cards["cores"])
    tool_names = {t["function"]["name"] for t in cards["tools"]}
    assert {"organforge_solve", "organforge_verify"} <= tool_names


def test_service_and_pipeline_optional_metadata_and_legacy_receipt(tmp_path):
    program = _program(modes={"unit_convert": "dual"})
    prompt = "unit_convert value=10 from=km to=mi"
    runtime = CoreRuntime(program)
    env = runtime.solve(prompt, core_id="unit_convert")
    derivation, expected = env["derivation"], env["answer"]
    with Workspace(tmp_path / "ws") as workspace:
        service = WorkbenchService(workspace=workspace)
        receipt = service.serve_certified(
            program=program, core_id="unit_convert", prompt=prompt,
            derivation=derivation, expected=expected,
        )
    assert receipt["certified"] is True
    assert receipt["execution_path"] == "dual"
    assert receipt["spec_sha256"] == program.declarative_cores["unit_convert"]["spec_sha256"]
    assert receipt["dual_check"]["agreed"] is True
    verify = verify_delegation_receipt(
        receipt, prompt=prompt, derivation=derivation, expected=expected,
        program_digest=program.program_digest(),
        expected_spec_sha256=program.declarative_cores["unit_convert"]["spec_sha256"],
    )
    assert verify["verified"] is True
    tampered = copy.deepcopy(receipt)
    tampered["dual_check"]["agreed"] = False
    assert verify_delegation_receipt(
        tampered, prompt=prompt, derivation=derivation, expected=expected,
        program_digest=program.program_digest(),
    )["verified"] is False

    pipeline = execute_pipeline(
        program=program,
        steps=[{"core": "unit_convert", "prompt": prompt}],
    )
    assert pipeline["certified"] is True
    assert pipeline["steps"][0]["execution_path"] == "dual"
    assert verify_pipeline_receipt(pipeline)["verified"] is True

    legacy = _program()
    with Workspace(tmp_path / "legacy") as workspace:
        service = WorkbenchService(workspace=workspace)
        legacy_receipt = service.serve_certified(
            program=legacy, core_id="unit_convert", prompt=prompt,
            derivation=derivation, expected=expected,
        )
    assert "execution_path" not in legacy_receipt
    assert "spec_sha256" not in legacy_receipt
    assert verify_delegation_receipt(
        legacy_receipt, prompt=prompt, derivation=derivation, expected=expected,
        program_digest=legacy.program_digest(),
    )["verified"] is True


def test_malicious_spec_rejected_at_runtime():
    program = _program(modes={"unit_convert": "declarative"})
    bad_spec = copy.deepcopy(program.declarative_cores["unit_convert"]["spec"])
    bad_spec["extra_top"] = True
    bad_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {
            **program.declarative_cores,
            "unit_convert": {
                "spec": bad_spec,
                "spec_sha256": dc.declarative_spec_digest(bad_spec),
            },
        },
    })
    env = CoreRuntime(bad_program).solve(
        "unit_convert value=1 from=km to=mi",
        core_id="unit_convert", mode="declarative",
    )
    assert env["status"] == "error"
    assert env["answer"] == ""
    assert env["reason"] == "invalid_declarative_spec"
    wrong_digest = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {
            **program.declarative_cores,
            "unit_convert": {
                "spec": program.declarative_cores["unit_convert"]["spec"],
                "spec_sha256": "0" * 64,
            },
        },
    })
    env = CoreRuntime(wrong_digest).solve(
        "unit_convert value=1 from=km to=mi",
        core_id="unit_convert", mode="declarative",
    )
    assert env["status"] == "error"
    assert env["reason"] == "spec_digest_mismatch"


def test_wave14_artifacts_invariants():
    runtime_report = json.loads((
        ROOT / "artifacts" / "todo9" / "t9_36_unified_core_runtime"
        / "report.json"
    ).read_text(encoding="utf-8"))
    assert runtime_report["verdict"] == "PASS"
    assert all(runtime_report["invariants"].values())
    manifest = ControlProgramManifest.from_file(
        ROOT / "artifacts" / "todo9" / "t9_36_unified_core_runtime"
        / "control_program_manifest.json"
    )
    assert manifest.verify_integrity(ROOT)["ok"] is True
    reasoner_report = json.loads((
        ROOT / "artifacts" / "todo9" / "t9_37_reasoner_verifier_loop"
        / "report.json"
    ).read_text(encoding="utf-8"))
    assert reasoner_report["verdict"] == "PASS"
    assert all(reasoner_report["invariants"].values())
    trace = json.loads((
        ROOT / "artifacts" / "todo9" / "t9_37_reasoner_verifier_loop"
        / "trace_proof.json"
    ).read_text(encoding="utf-8"))
    assert verify_trace_bundle(trace)["verified"] is True
