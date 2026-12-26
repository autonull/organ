"""Receipt storage + verification (README §8.4; TODO M0-4; TODO10 W2 T2).

Receipts are sealed by `Receipt.seal()` (sha256 over canonical JSON minus the
sha256 field) and stored in the `receipts` table, linked one-to-one to an
event-log row. `payload_json` holds the receipt *without* its sha256 field
(`Receipt.canonical()`); the `sha256` column is stored separately so that
tampering either column is detected on re-seal comparison.

The receipt store also maintains a Merkle transparency log over stored receipt
digests: each insert appends a root anchor, and any stored receipt can produce
an offline-verifiable inclusion proof.

`verify_receipt()` re-checks:

- verdict ∈ {STRONG_PASS, PASS, PARTIAL, HOLD, FAIL}
- sha256 column matches a fresh seal over the stored fields
- void=true requires metrics == {} (a voided receipt carries no metrics)
- i0_report / metrics / cost are dicts

`verify_receipts_table()` additionally checks verdict/manifest_hash columns and
the latest Merkle root anchor against the receipt set.

Pure stdlib, CPU, zero training deps.
"""

from __future__ import annotations

import json
import sqlite3
from datetime import datetime, timezone
from typing import Any

from organforge.bus.schemas import Receipt, canonical, validate_receipt
from organforge.evidence.merkle import proof_for_values, root_for_values

_RECEIPTS_SCHEMA = """
CREATE TABLE IF NOT EXISTS receipts (
    event_id TEXT PRIMARY KEY,
    manifest_hash TEXT NOT NULL,
    verdict TEXT NOT NULL,
    sha256 TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    ts TEXT NOT NULL
);
"""

_ANCHORS_SCHEMA = """
CREATE TABLE IF NOT EXISTS receipt_merkle_anchors (
    seq INTEGER PRIMARY KEY AUTOINCREMENT,
    tree_size INTEGER NOT NULL,
    root TEXT NOT NULL,
    ts TEXT NOT NULL
);
"""


class ReceiptError(Exception):
    """Raised when a receipt fails verification (tamper / void-metrics
    mismatch / bad verdict)."""


def _ensure_receipts_table(conn: sqlite3.Connection) -> None:
    conn.executescript(_RECEIPTS_SCHEMA)
    conn.commit()


def _ensure_anchor_table(conn: sqlite3.Connection) -> None:
    conn.executescript(_ANCHORS_SCHEMA)
    conn.commit()


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _table_exists(conn: sqlite3.Connection, name: str) -> bool:
    row = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type = 'table' AND name = ?", (name,)
    ).fetchone()
    return row is not None


def _receipt_hashes(conn: sqlite3.Connection) -> list[str]:
    rows = conn.execute(
        "SELECT sha256 FROM receipts ORDER BY rowid ASC"
    ).fetchall()
    return [str(row[0]) for row in rows]


def receipt_merkle_leaves(conn: sqlite3.Connection) -> list[str]:
    """Ordered stored receipt digests covered by the Merkle transparency log."""
    if not _table_exists(conn, "receipts"):
        return []
    return _receipt_hashes(conn)


def receipt_merkle_root(conn: sqlite3.Connection) -> str:
    return root_for_values(receipt_merkle_leaves(conn))


def receipt_inclusion_proof(conn: sqlite3.Connection, event_id: str) -> dict[str, Any]:
    """Offline-verifiable Merkle inclusion proof for one stored receipt."""
    if not _table_exists(conn, "receipts"):
        raise KeyError(f"receipt event_id not found: {event_id}")
    conn.row_factory = sqlite3.Row
    rows = conn.execute(
        "SELECT event_id, sha256 FROM receipts ORDER BY rowid ASC"
    ).fetchall()
    hashes = [str(r["sha256"]) for r in rows]
    for index, row in enumerate(rows):
        if str(row["event_id"]) == event_id:
            doc = proof_for_values(hashes, index)
            return {
                "format": "organforge-receipt-merkle-v1",
                "receipt_sha256": str(row["sha256"]),
                "event_id": event_id,
                **doc,
            }
    raise KeyError(f"receipt event_id not found: {event_id}")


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
    _ensure_anchor_table(conn)
    stamp = ts or _now()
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
                stamp,
            ),
        )
        leaves = _receipt_hashes(conn)
        root = root_for_values(leaves)
        conn.execute(
            "INSERT INTO receipt_merkle_anchors (tree_size, root, ts) "
            "VALUES (?, ?, ?)",
            (len(leaves), root, stamp),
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
    """Verify every receipt in the receipts table and its Merkle anchor.

    Read-only: legacy bundles without a Merkle anchor table still verify, and
    verification never mutates a sealed database file.
    """
    if not _table_exists(conn, "receipts"):
        return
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
    if not _table_exists(conn, "receipt_merkle_anchors"):
        return
    anchors = conn.execute(
        "SELECT tree_size, root FROM receipt_merkle_anchors ORDER BY seq DESC LIMIT 1"
    ).fetchone()
    if anchors is not None:
        leaves = _receipt_hashes(conn)
        expected_root = root_for_values(leaves)
        if int(anchors["tree_size"]) != len(leaves) or anchors["root"] != expected_root:
            raise ReceiptError(
                "receipt merkle anchor mismatch: receipt set altered after anchor "
                f"(stored tree_size={anchors['tree_size']}, current={len(leaves)})"
            )


def get_receipt(conn: sqlite3.Connection, event_id: str) -> Receipt | None:
    """Retrieve a single receipt by event_id.

    Returns None if not found.
    """
    if not _table_exists(conn, "receipts"):
        return None
    conn.row_factory = sqlite3.Row
    row = conn.execute(
        "SELECT event_id, manifest_hash, verdict, sha256, payload_json, ts "
        "FROM receipts WHERE event_id = ?",
        (event_id,),
    ).fetchone()
    if row is None:
        return None
    return _row_to_receipt(row)
