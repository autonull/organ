"""Receipt storage + verification (README §8.4; TODO M0-4).

Receipts are sealed by `Receipt.seal()` (sha256 over canonical JSON minus the
sha256 field) and stored in the `receipts` table, linked one-to-one to an
event-log row. `payload_json` holds the receipt *without* its sha256 field
(`Receipt.canonical()`); the `sha256` column is stored separately so that
tampering either column is detected on re-seal comparison.

`verify_receipt()` re-checks:

- verdict ∈ {STRONG_PASS, PASS, PARTIAL, HOLD, FAIL}
- sha256 column matches a fresh seal over the stored fields
- void=true requires metrics == {} (a voided receipt carries no metrics)
- i0_report / metrics / cost are dicts

Pure stdlib, CPU, zero training deps.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from organforge.bus.schemas import Receipt, canonical, validate_receipt

_SCHEMA = """
CREATE TABLE IF NOT EXISTS receipts (
    event_id TEXT PRIMARY KEY,
    manifest_hash TEXT NOT NULL,
    verdict TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    ts TEXT NOT NULL
);
"""


class ReceiptError(Exception):
    """Raised when a receipt fails verification (tamper / void-metrics
    mismatch / bad verdict)."""


def _ensure_receipts_table(conn: sqlite3.Connection) -> None:
    conn.executescript(_SCHEMA)
    conn.commit()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def store_receipt(
    conn: sqlite3.Connection,
    event_id: str,
    receipt: Receipt,
    ts: str | None = None,
) -> None:
    """Store a sealed receipt (caller must have called receipt.seal()).

    payload_json excludes sha256 (canonical form); sha256 is stored in its
    own column so single-field tampering is detected on verify.
    """
    _ensure_receipts_table(conn)
    with conn:
        conn.execute(
            "INSERT OR REPLACE INTO receipts "
            "(event_id, manifest_hash, verdict, sha256, payload_json, ts) "
            "VALUES (?, ?, ?, ?, ?, ?)",
            (
                event_id,
                receipt.manifest_hash,
                receipt.verdict,
                receipt.sha256,
                receipt.canonical(),
                ts or _now(),
            ),
        )


def _row_to_receipt(row: sqlite3.Row) -> Receipt:
    data = json.loads(row["payload_json"])
    data["sha256"] = row["sha256"]
    return Receipt.from_dict(data)


def verify_receipt(receipt: Receipt) -> None:
    """Re-check a sealed receipt. Raises ReceiptError on any problem."""
    validate_receipt(receipt)

    # Re-seal and compare sha256 — any field tampering changes the digest.
    expected = receipt.seal().sha256
    if receipt.sha256 != expected:
        raise ReceiptError(
            f"receipt sha256 mismatch: stored {receipt.sha256[:12]}..., "
            f"expected {expected[:12]}... (tampered field)"
        )

    # A voided receipt carries no metrics (README §8.4: void => no metrics).
    if receipt.void and receipt.metrics:
        raise ReceiptError(
            "receipt void=true but metrics is non-empty (void receipts carry "
            "no metrics)"
        )


def verify_receipts_table(conn: sqlite3.Connection) -> None:
    """Verify every receipt in the receipts table."""
    _ensure_receipts_table(conn)
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT event_id, manifest_hash, verdict, sha256, payload_json, ts "
        "FROM receipts"
    ).fetchall()
    for row in rows:
        receipt = _row_to_receipt(row)
        if row["verdict"] != receipt.verdict or row["manifest_hash"] != receipt.manifest_hash:
            raise ReceiptError(
                f"receipt column mismatch at event_id={row['event_id']}: "
                "verdict/manifest_hash column altered"
            )
        verify_receipt(receipt)


def get_receipt(conn: sqlite3.Connection, event_id: str) -> Receipt | None:
    """Retrieve a single receipt by event_id.

    Returns None if not found.
    """
    _ensure_receipts_table(conn)
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT event_id, manifest_hash, verdict, sha256, payload_json, ts "
        "FROM receipts WHERE event_id = ?",
        (event_id,),
    ).fetchone()
    if row is None:
        return None
    return _row_to_receipt(row)
