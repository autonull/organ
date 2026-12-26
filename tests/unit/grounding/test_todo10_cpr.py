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


def test_receipt_column_tamper_detection(tmp_path):
    import sqlite3

    from organforge.evidence.event_log import EventLog
    from organforge.evidence.receipts import (
        Receipt, ReceiptError, store_receipt, verify_receipts_table,
    )

    db = tmp_path / "run.db"
    with EventLog.open(str(db)) as log:
        seq = log.append("serve", {"ok": True})
        sealed = Receipt(
            manifest_hash="a" * 16, verdict="PASS", holm_adjusted_p=None,
            i0_report={}, void=False, metrics={}, cost={},
        ).seal()
        store_receipt(log._conn, f"serve-{seq}", sealed)
    conn = sqlite3.connect(str(db))
    verify_receipts_table(conn)
    conn.execute("UPDATE receipts SET verdict = 'STRONG_PASS'")
    conn.commit()
    with pytest.raises(ReceiptError):
        verify_receipts_table(conn)
    conn.close()


def test_receipt_native_serving(tmp_path):
    import json

    from organforge.capability.control_program import new_control_program
    from organforge.runtime.service import WorkbenchService
    from organforge.runtime.workspace import Workspace

    item = _curriculum_item("z8_ledger")
    prereg = ROOT / "artifacts" / "todo9" / "preregistration.md"
    program = new_control_program(
        program_id="test-serve", core_refs=list(CORE_SPECS),
        prereg_sha256=__import__("hashlib").sha256(prereg.read_bytes()).hexdigest(),
    )
    program.host_fingerprints = {"SmolLM2-135M-Instruct": "fp-test"}
    with Workspace(tmp_path / "ws") as workspace:
        svc = WorkbenchService(workspace=workspace)
        rec = svc.serve_certified(
            program=program, core_id="z8_ledger", prompt=item["prompt"],
            derivation=item["compact_derivation"], expected=item["answer"],
        )
        assert rec["certified"] is True
        assert len(rec["derivation_sha256"]) == 64
        assert rec["core_spec_sha256"] == core_spec_digest("z8_ledger")
        assert rec["host_fingerprint"] == "fp-test"
        assert rec["program_digest"] == program.program_digest()
        check = verify_delegation_receipt(
            rec, prompt=item["prompt"], derivation=item["compact_derivation"],
            expected=item["answer"], program_digest=program.program_digest(),
            host_fingerprint="fp-test",
        )
        assert check["verified"] is True
    from organforge.evidence.verify import verify_bundle

    verify_bundle(str(tmp_path / "ws" / "db.sqlite"))


@pytest.mark.parametrize("core,prompt", [
    ("unit_convert", "unit_convert value=12 from=km to=mi"),
    ("date_arith", "date_arith start=2024-02-28 op=add_days value=3"),
    ("json_query", 'json_query path=alpha.beta\njson: {"alpha": {"beta": 7}}'),
    ("py_ast_eval", "py_ast_eval expr=(13 + 4) // 2"),
    ("regex_extract", "regex_extract pattern=iso_date text=on 2025-03-01 at noon"),
])
def test_extra_exact_cores_certify_and_reject_tamper(core, prompt):
    from organforge.grounding.exact_cores_extra import certify as certify_extra
    from organforge.grounding.exact_cores_extra import solve

    res = solve(core, prompt)
    assert res["solved"] is True
    assert certify_extra(core, prompt, res["derivation"], res["answer"])["certified"] is True
    assert certify_extra(core, prompt, "answer: 999999", "999999")["certified"] is False
    from organforge.grounding.cpr import certify_core

    assert certify_core(core, prompt, res["derivation"], res["answer"])["certified"] is True


def test_standalone_receipt_and_pipeline_verification(tmp_path):
    from organforge.capability.pipeline import execute_pipeline, verify_pipeline_receipt
    from organforge.evidence.verify import verify_standalone_receipt

    prereg = ROOT / "artifacts" / "todo9" / "preregistration.md"
    program = new_control_program(
        program_id="test-pipeline", core_refs=list(CORE_SPECS),
        prereg_sha256=__import__("hashlib").sha256(prereg.read_bytes()).hexdigest(),
    )
    program.host_fingerprints = {"SmolLM2-135M-Instruct": "fp-test"}
    rec = execute_pipeline(
        program=program,
        steps=[
            {"core": "unit_convert", "prompt": "unit_convert value=10 from=km to=mi"},
            {"core": "py_ast_eval", "prompt": "py_ast_eval expr=({prev}) * 2 + 1"},
        ],
    )
    assert rec["certified"] is True and len(rec["steps"]) == 2
    assert verify_pipeline_receipt(rec)["verified"] is True
    path = tmp_path / "pipeline.json"
    path.write_text(json.dumps(rec, sort_keys=True), encoding="utf-8")
    assert verify_standalone_receipt(path)["verified"] is True
    bad = copy.deepcopy(rec)
    bad["steps"][0]["answer"] = "999999"
    bad_path = tmp_path / "bad.json"
    bad_path.write_text(json.dumps(bad, sort_keys=True), encoding="utf-8")
    assert verify_pipeline_receipt(bad)["verified"] is False
    with pytest.raises(Exception):
        verify_standalone_receipt(bad_path)
