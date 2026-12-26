"""TODO10 W2 T1: multi-host unanimity policy and consensus receipts."""
from __future__ import annotations

import tempfile
from pathlib import Path

from organforge.capability.consensus import select_unanimous_core
from organforge.capability.control_program import new_control_program
from organforge.grounding.cpr import exact_answer, exact_derivation
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace


def _program():
    return new_control_program(
        program_id="consensus-test",
        core_refs=["z8_ledger", "z4_kv_arith", "ast_boolean", "unit_convert"],
        prereg_sha256="0" * 64,
    )


def test_select_unanimous_core_policy():
    program = _program()
    agree = select_unanimous_core(
        program, {"h1": "A", "h2": "A"}, min_hosts=2
    )
    assert agree["reason"] == "unanimous_core"
    assert agree["core_id"] == "z8_ledger"
    disagree = select_unanimous_core(
        program, {"h1": "A", "h2": "B"}, min_hosts=2
    )
    assert disagree["core_id"] == "QUIET_HOST"
    assert disagree["reason"] == "host_disagreement"
    assert disagree["agreed"] is False
    abstain = select_unanimous_core(
        program, {"h1": "Q", "h2": "Q"}, min_hosts=2
    )
    assert abstain["core_id"] == "QUIET_HOST"
    assert abstain["reason"] == "unanimous_abstain"
    insufficient = select_unanimous_core(
        program, {"h1": "A"}, min_hosts=2
    )
    assert insufficient["reason"] == "insufficient_hosts"
    assert insufficient["core_id"] == "QUIET_HOST"


def test_consensus_metadata_bound_into_served_receipt():
    program = _program()
    prompt = "unit_convert value=100 from=m to=cm"
    derivation = exact_derivation("unit_convert", prompt)
    expected = exact_answer("unit_convert", prompt)
    votes = {"h1": "F", "h2": "F"}
    decision = select_unanimous_core(program, votes, min_hosts=2)
    fps = {"h1": "fp-h1", "h2": "fp-h2"}
    with tempfile.TemporaryDirectory() as tmp:
        with Workspace(Path(tmp) / "ws") as workspace:
            svc = WorkbenchService(workspace=workspace)
            rec = svc.serve_certified(
                program=program, core_id=decision["core_id"], prompt=prompt,
                derivation=derivation, expected=expected,
                host_fingerprints=fps, consensus=decision,
            )
            assert rec["certified"] is True
            assert rec["host_fingerprints"] == fps
            assert rec["consensus"]["reason"] == "unanimous_core"
            assert rec["consensus"]["votes"] == votes
