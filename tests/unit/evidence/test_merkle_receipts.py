"""TODO10 W2 T2: Merkle transparency-log receipt proofs."""
from __future__ import annotations

import copy
import json
import sqlite3
import tempfile
from pathlib import Path

import pytest

from organforge.bus.schemas import Receipt
from organforge.capability.control_program import new_control_program
from organforge.evidence.event_log import EventLog
from organforge.evidence.merkle import (
    compute_root_from_leaf_hashes, hash_leaf, proof_for_values, root_for_values,
    verify_proof, verify_proof_document,
)
from organforge.evidence.receipts import (
    ReceiptError, receipt_inclusion_proof, receipt_merkle_root, store_receipt,
    verify_receipts_table,
)
from organforge.evidence.verify import (
    verify_merkle_proof_block, verify_standalone_receipt,
)
from organforge.grounding.cpr import exact_answer, exact_derivation, sha256_canonical
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace


@pytest.mark.parametrize("n", [1, 2, 3, 4, 5, 7, 8, 11, 16, 23])
def test_merkle_proofs_verify_for_all_tree_sizes(n):
    values = [f"leaf-{i}" for i in range(n)]
    leaf_hashes = [hash_leaf(v) for v in values]
    root = root_for_values(values)
    assert root == compute_root_from_leaf_hashes(leaf_hashes)
    for i in range(n):
        proof = proof_for_values(values, i)
        assert proof["root"] == root
        assert verify_proof(
            proof["leaf_hash"], proof["proof"], proof["root"],
            proof["leaf_index"], proof["tree_size"],
        ) is True
        assert verify_proof_document(proof, expected_leaf_value=values[i])["verified"]


def test_merkle_tamper_detection():
    values = [f"leaf-{i}" for i in range(9)]
    proof = proof_for_values(values, 6)
    assert verify_proof_document(proof, expected_leaf_value=values[6])["verified"]
    for mutate in [
        lambda d: d.update({"root": "0" * 64}),
        lambda d: d.update({"leaf_hash": "1" * 64}),
        lambda d: d.update({"leaf_index": 5}),
        lambda d: d.update({"tree_size": d["tree_size"] + 1}),
        lambda d: d["proof"][0].update({"hash": "2" * 64}),
        lambda d: d["proof"][0].update({
            "side": "left" if d["proof"][0]["side"] == "right" else "right"
        }),
        lambda d: d["proof"].pop(),
    ]:
        bad = copy.deepcopy(proof)
        mutate(bad)
        res = verify_proof_document(bad, expected_leaf_value=values[6])
        assert res["verified"] is False


def test_event_log_merkle_root_and_proofs():
    with tempfile.TemporaryDirectory() as tmp:
        db = Path(tmp) / "events.db"
        conn = sqlite3.connect(str(db))
        log = EventLog(conn)
        for i in range(7):
            log.append("test", {"i": i})
        root = log.merkle_root()
        events = log.all_events()
        for seq in range(1, len(events) + 1):
            proof = log.merkle_proof(seq)
            assert proof["root"] == root
            assert verify_proof_document(
                proof, expected_leaf_value=proof["event_hash"]
            )["verified"]
        log.close()


def test_receipt_store_merkle_anchor_and_inclusion_proof():
    with tempfile.TemporaryDirectory() as tmp:
        conn = sqlite3.connect(str(Path(tmp) / "receipts.db"))
        for i in range(5):
            receipt = Receipt(
                manifest_hash=f"mh-{i}", verdict="PASS", holm_adjusted_p=None,
                i0_report={}, void=False, metrics={"i": i}, cost={},
            ).seal()
            store_receipt(conn, f"r-{i}", receipt)
        verify_receipts_table(conn)
        proof = receipt_inclusion_proof(conn, "r-2")
        assert proof["receipt_sha256"]
        assert verify_merkle_proof_block(
            proof, proof["receipt_sha256"]
        )["verified"]
        # Tampering the persisted root anchor is detected.
        conn.execute(
            "UPDATE receipt_merkle_anchors SET root = ? WHERE seq = "
            "(SELECT MAX(seq) FROM receipt_merkle_anchors)", ("0" * 64,)
        )
        conn.commit()
        with pytest.raises(ReceiptError):
            verify_receipts_table(conn)
        conn.close()


def test_standalone_receipt_with_merkle_proof_verifies_and_rejects_tamper():
    program = new_control_program(
        program_id="merkle-test",
        core_refs=["z8_ledger", "z4_kv_arith", "ast_boolean", "unit_convert"],
        prereg_sha256="0" * 64,
    )
    prompt = "unit_convert value=100 from=m to=cm"
    derivation = exact_derivation("unit_convert", prompt)
    expected = exact_answer("unit_convert", prompt)
    with tempfile.TemporaryDirectory() as tmp:
        ws_dir = Path(tmp) / "ws"
        with Workspace(ws_dir) as workspace:
            svc = WorkbenchService(workspace=workspace)
            rec = svc.serve_certified(
                program=program, core_id="unit_convert", prompt=prompt,
                derivation=derivation, expected=expected,
                host_fingerprint="host-fp",
            )
            proof = svc.log.merkle_proof(int(rec["event_id"]))
            merkle = {
                **proof,
                "format": "organforge-event-merkle-receipt-v1",
                "payload_sha256": rec["payload_sha256"],
            }
        standalone = {
            "prompt": prompt, "derivation": derivation, "expected": expected,
            **{k: v for k, v in rec.items()
               if k not in ("event_id", "receipt_sha256", "payload_sha256")},
            "merkle": merkle,
        }
        standalone["receipt_sha256"] = sha256_canonical(
            {k: v for k, v in standalone.items()
             if k not in ("receipt_sha256", "merkle")}
        )
        path = Path(tmp) / "receipt.json"
        path.write_text(json.dumps(standalone, sort_keys=True), encoding="utf-8")
        assert verify_standalone_receipt(path)["verified"] is True
        bad = copy.deepcopy(standalone)
        bad["merkle"]["root"] = "0" * 64
        bad_path = Path(tmp) / "bad.json"
        bad_path.write_text(json.dumps(bad, sort_keys=True), encoding="utf-8")
        with pytest.raises(ReceiptError):
            verify_standalone_receipt(bad_path)
