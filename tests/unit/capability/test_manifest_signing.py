"""TODO10 W2 T3: detached Ed25519 manifest signatures and serving policy."""
from __future__ import annotations

import copy
import hashlib
import tempfile
from pathlib import Path

import pytest

pytest.importorskip("cryptography")

from organforge.capability.control_program import new_control_program
from organforge.capability.signing import (
    generate_keypair, private_key_from_seed, sign_manifest, verify_manifest_signature,
)
from organforge.grounding.cpr import exact_answer, exact_derivation
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace


def _program():
    return new_control_program(
        program_id="signing-test",
        core_refs=["z8_ledger", "z4_kv_arith", "ast_boolean", "unit_convert"],
        prereg_sha256="0" * 64,
    )


def test_signature_valid_and_bad_cases_rejected():
    program = _program()
    seed = hashlib.sha256(b"signing-test-seed").digest()
    private_key = private_key_from_seed(seed)
    public_key = private_key.public_key()
    doc = sign_manifest(program, private_key)
    res = verify_manifest_signature(program, doc, public_key)
    assert res["verified"] is True
    assert res["key_pinned"] is True
    wrong_key, _ = generate_keypair()
    wrong_doc = sign_manifest(program, wrong_key)
    assert verify_manifest_signature(program, wrong_doc, public_key)["verified"] is False
    tampered_digest = {**doc, "program_digest": "0" * 64}
    assert verify_manifest_signature(program, tampered_digest, public_key)["verified"] is False
    tampered_sig = copy.deepcopy(doc)
    tail = tampered_sig["signature"][-2:]
    tampered_sig["signature"] = (
        tampered_sig["signature"][:-2] + ("AA" if tail != "AA" else "BB")
    )
    assert verify_manifest_signature(program, tampered_sig, public_key)["verified"] is False
    raw = program.to_dict()
    raw["gate"] = {**raw["gate"], "own_task_recall_floor": 0.91}
    from organforge.capability.control_program import ControlProgramManifest
    tampered_program = ControlProgramManifest.from_dict(raw)
    assert verify_manifest_signature(tampered_program, doc, public_key)["verified"] is False


def test_serve_requires_valid_signature_when_policy_requires():
    program = _program()
    private_key = private_key_from_seed(b"\x07" * 32)
    public_key = private_key.public_key()
    doc = sign_manifest(program, private_key)
    prompt = "unit_convert value=100 from=m to=cm"
    derivation = exact_derivation("unit_convert", prompt)
    expected = exact_answer("unit_convert", prompt)
    with tempfile.TemporaryDirectory() as tmp:
        with Workspace(Path(tmp) / "ws") as workspace:
            svc = WorkbenchService(workspace=workspace)
            with pytest.raises(PermissionError):
                svc.serve_certified(
                    program=program, core_id="unit_convert", prompt=prompt,
                    derivation=derivation, expected=expected,
                    require_signature=True,
                )
            wrong_key, _ = generate_keypair()
            with pytest.raises(PermissionError):
                svc.serve_certified(
                    program=program, core_id="unit_convert", prompt=prompt,
                    derivation=derivation, expected=expected,
                    require_signature=True,
                    signature=sign_manifest(program, wrong_key),
                    public_key=public_key,
                )
            rec = svc.serve_certified(
                program=program, core_id="unit_convert", prompt=prompt,
                derivation=derivation, expected=expected,
                require_signature=True, signature=doc, public_key=public_key,
            )
            assert rec["certified"] is True
            assert rec["manifest_signature_key_id"] == doc["key_id"]
