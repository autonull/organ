"""M0-4 acceptance: receipt verification.

- sealed receipt.sha256 deterministic and matches re-seal
- tampered receipt (bad sha256 or non-void metrics with void=true) rejected
- verify_bundle on a clean event log + receipts OK
"""

from __future__ import annotations

import json
import os
import sqlite3
import tempfile

from organforge.bus.schemas import Receipt, validate_receipt
from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import store_receipt, verify_receipt, verify_receipts_table, ReceiptError
from organforge.evidence.verify import verify_bundle, verify_event_log, verify_receipts


def _sealed_receipt(**overrides) -> Receipt:
    base = dict(
        manifest_hash="mh",
        verdict="PASS",
        holm_adjusted_p=0.01,
        i0_report={"ok": True},
        void=False,
        metrics={"recall": 0.92},
        cost={"vram_mb": 2048},
    )
    base.update(overrides)
    return Receipt(**base).seal()


def test_sealed_receipt_hash_deterministic():
    r1 = _sealed_receipt()
    r2 = _sealed_receipt()
    assert r1.sha256 == r2.sha256
    assert len(r1.sha256) == 64


def test_tampered_sha256_rejected():
    receipt = _sealed_receipt()
    tampered = Receipt(
        manifest_hash=receipt.manifest_hash,
        verdict=receipt.verdict,
        holm_adjusted_p=receipt.holm_adjusted_p,
        i0_report=receipt.i0_report,
        void=receipt.void,
        metrics=receipt.metrics,
        cost=receipt.cost,
        sha256="0" * 64,  # bogus
        event_id=receipt.event_id,
    )
    try:
        verify_receipt(tampered)
    except ReceiptError:
        pass
    else:
        raise AssertionError("bad sha256 should be rejected")


def test_void_with_metrics_rejected():
    receipt = _sealed_receipt(void=True, metrics={"recall": 0.9})
    try:
        verify_receipt(receipt)
    except ReceiptError:
        pass
    else:
        raise AssertionError("void=true with metrics should be rejected")

    # void=True with empty metrics is fine.
    clean = _sealed_receipt(void=True, metrics={})
    verify_receipt(clean)  # should not raise


def test_verify_bundle_clean_log_ok():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        conn = sqlite3.connect(path)
        log = EventLog(conn)
        seq = log.append("receipt", {"organ_id": "org-1", "verdict": "PASS"})
        receipt = _sealed_receipt()
        store_receipt(conn, event_id=str(seq), receipt=receipt)
        conn.commit()
        log.close()

        verify_bundle(path)  # should not raise
        verify_event_log(path)
        verify_receipts(path)
    finally:
        os.unlink(path)


def test_verify_bundle_tampered_receipt_fails():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        conn = sqlite3.connect(path)
        log = EventLog(conn)
        seq = log.append("receipt", {"organ_id": "org-1"})
        receipt = _sealed_receipt()
        store_receipt(conn, event_id=str(seq), receipt=receipt)
        # Tamper the stored payload after sealing.
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT event_id FROM receipts WHERE event_id=?", (str(seq),)).fetchone()
        conn.execute(
            "UPDATE receipts SET sha256 = ? WHERE event_id = ?",
            ("0" * 64, row["event_id"]),
        )
        conn.commit()
        log.close()

        try:
            verify_bundle(path)
        except ReceiptError:
            pass
        else:
            raise AssertionError("tampered receipt in bundle should fail verify")
    finally:
        os.unlink(path)


def test_receipt_round_trip_validation():
    receipt = _sealed_receipt(verdict="STRONG_PASS", void=True, metrics={})
    validate_receipt(receipt)
    assert Receipt.from_dict(receipt.to_dict()) == receipt
