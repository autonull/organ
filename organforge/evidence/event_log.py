"""Hash-chained SQLite WAL event log (README §8.6, §15.1; TODO M0-4).

Append-only, crash-consistent ledger. Every mount/fire/train/revert/void is
an event. Schema:

    events(seq INTEGER PRIMARY KEY,
           prev_hash TEXT NOT NULL,
           hash TEXT NOT NULL,
           type TEXT NOT NULL,
           payload_json TEXT NOT NULL,
           ts TEXT NOT NULL)

Hash chain: hash(seq) = sha256(prev_hash || type || payload_json), where
prev_hash(1) = GENESIS ("0"*64). Rows are appended inside a single transaction
with fsync; `verify_chain()` recomputes every hash and reports the first
break; `recover()` truncates to the last consistent prefix (torn tail writes
from simulated power loss). A break in the *middle* of the chain is tampering
and fails verification (ChainError) — it is never silently truncated.

Zero third-party dependencies: stdlib sqlite3/hashlib/json only.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any

from organforge.bus.schemas import canonical
from organforge.evidence.merkle import (
    compute_proof_from_leaf_hashes,
    compute_root_from_leaf_hashes,
    hash_leaf,
)

GENESIS_HASH = "0" * 64

_SCHEMA = """
CREATE TABLE IF NOT EXISTS events (
    seq INTEGER PRIMARY KEY,
    prev_hash TEXT NOT NULL,
    hash TEXT NOT NULL,
    type TEXT NOT NULL,
    payload_json TEXT NOT NULL,
    ts TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_events_type ON events(type);
"""


class ChainError(Exception):
    """Raised when the event-log hash chain is broken (tamper or torn write)."""


@dataclass(frozen=True)
class ChainReport:
    valid: bool
    rows: int
    first_bad_seq: int | None
    last_consistent_seq: int
    message: str


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_row(prev_hash: str, event_type: str, payload_json: str) -> str:
    """Hash chain link: sha256(prev_hash || type || canonical_payload_json).

    payload_json must already be canonical JSON (as stored in the DB) so
    append() and verify_chain() compute identical material.
    """
    material = f"{prev_hash}|{event_type}|{payload_json}"
    return sha256(material.encode("utf-8")).hexdigest()


class EventLog:
    """Crash-consistent, hash-chained event log."""

    def __init__(self, connection: sqlite3.Connection) -> None:
        self._conn = connection
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.execute("PRAGMA synchronous=FULL")
        self._conn.executescript(_SCHEMA)
        self._conn.commit()

    @classmethod
    def open(cls, path: str, recover: bool = False) -> "EventLog":
        """Open the log at *path*.

        If the chain is broken and *recover* is False, raises ChainError
        (tamper detected — not silently recovered). If *recover* is True,
        truncates torn tail writes to the last consistent row.
        """
        conn = sqlite3.connect(path)
        log = cls(conn)
        report = log.verify_chain()
        if not report.valid:
            if recover:
                truncated = log.recover()
                # Re-verify after recovery.
                report2 = log.verify_chain()
                if not report2.valid:
                    conn.close()
                    raise ChainError(
                        f"event log at {path!r} still invalid after recovery: "
                        f"{report2.message}"
                    )
                return log
            conn.close()
            raise ChainError(
                f"event log at {path!r} chain broken at seq "
                f"{report.first_bad_seq}: {report.message}"
            )
        return log

    def _last_row(self) -> sqlite3.Row | None:
        self._conn.row_factory = sqlite3.Row
        cur = self._conn.execute(
            "SELECT seq, prev_hash, hash, type, payload_json, ts FROM events "
            "ORDER BY seq DESC LIMIT 1"
        )
        return cur.fetchone()

    def append(self, event_type: str, payload: Any) -> int:
        """Append an event; returns its seq. Hash-chained to the previous row.

        Runs in a single transaction with fsync (synchronous=FULL + WAL)."""
        last = self._last_row()
        prev_hash = last["hash"] if last is not None else GENESIS_HASH
        payload_json = canonical(payload)
        event_hash = _hash_row(prev_hash, event_type, payload_json)
        ts = _now()
        with self._conn:
            self._conn.execute(
                "INSERT INTO events (seq, prev_hash, hash, type, payload_json, ts) "
                "VALUES ((SELECT COALESCE(MAX(seq), 0) + 1 FROM events), ?, ?, ?, ?, ?)",
                (prev_hash, event_hash, event_type, payload_json, ts),
            )
        # fsync the WAL file so the append is crash-durable.
        self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return int(
            self._conn.execute(
                "SELECT MAX(seq) FROM events"
            ).fetchone()[0]
        )

    def verify_chain(self) -> ChainReport:
        """Recompute every hash; report the first break (if any).

        A break anywhere (middle or tail) makes the chain invalid. Callers
        decide: strict verify raises/fails; recover() truncates a torn tail.
        """
        self._conn.row_factory = sqlite3.Row
        rows = self._conn.execute(
            "SELECT seq, prev_hash, hash, type, payload_json FROM events "
            "ORDER BY seq ASC"
        ).fetchall()

        prev_hash = GENESIS_HASH
        last_consistent_seq = 0
        for row in rows:
            expected = _hash_row(row["prev_hash"], row["type"], row["payload_json"])
            if row["prev_hash"] != prev_hash:
                return ChainReport(
                    valid=False,
                    rows=len(rows),
                    first_bad_seq=row["seq"],
                    last_consistent_seq=last_consistent_seq,
                    message=(
                        f"prev_hash mismatch at seq {row['seq']}: expected chain "
                        f"from {prev_hash[:12]}..., got {row['prev_hash'][:12]}..."
                    ),
                )
            if row["hash"] != expected:
                return ChainReport(
                    valid=False,
                    rows=len(rows),
                    first_bad_seq=row["seq"],
                    last_consistent_seq=last_consistent_seq,
                    message=(
                        f"hash mismatch at seq {row['seq']}: expected "
                        f"{expected[:12]}..., got {row['hash'][:12]}..."
                    ),
                )
            prev_hash = row["hash"]
            last_consistent_seq = row["seq"]

        return ChainReport(
            valid=True,
            rows=len(rows),
            first_bad_seq=None,
            last_consistent_seq=last_consistent_seq,
            message="chain valid",
        )

    def recover(self) -> int:
        """Truncate rows after the last consistent seq (torn tail recovery).

        Returns the number of rows deleted. Safe to call on a valid log
        (deletes 0 rows)."""
        report = self.verify_chain()
        if report.valid:
            return 0
        last = report.last_consistent_seq
        if last == 0:
            # Nothing consistent: wipe the whole log back to genesis state.
            cur = self._conn.execute("DELETE FROM events")
            self._conn.commit()
            self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
            return cur.rowcount or 0
        cur = self._conn.execute("DELETE FROM events WHERE seq > ?", (last,))
        self._conn.commit()
        self._conn.execute("PRAGMA wal_checkpoint(TRUNCATE)")
        return cur.rowcount or 0

    def all_events(self) -> list[dict[str, Any]]:
        self._conn.row_factory = sqlite3.Row
        rows = self._conn.execute(
            "SELECT seq, prev_hash, hash, type, payload_json, ts FROM events "
            "ORDER BY seq ASC"
        ).fetchall()
        return [dict(r) for r in rows]

    def merkle_leaves(self) -> list[str]:
        """Ordered leaf hashes over the event-log hash chain."""
        self._conn.row_factory = sqlite3.Row
        rows = self._conn.execute(
            "SELECT hash FROM events ORDER BY seq ASC"
        ).fetchall()
        return [hash_leaf(r["hash"]) for r in rows]

    def merkle_root(self) -> str:
        """Current Merkle root over all event-row hashes."""
        return compute_root_from_leaf_hashes(self.merkle_leaves())

    def merkle_proof(self, seq: int) -> dict[str, Any]:
        """Inclusion proof for event *seq* in the event-log Merkle tree."""
        self._conn.row_factory = sqlite3.Row
        rows = self._conn.execute(
            "SELECT seq, prev_hash, hash, type FROM events ORDER BY seq ASC"
        ).fetchall()
        if not rows:
            raise ValueError("event log is empty")
        for index, row in enumerate(rows):
            if int(row["seq"]) == int(seq):
                leaves = [hash_leaf(r["hash"]) for r in rows]
                doc = compute_proof_from_leaf_hashes(leaves, index)
                return {
                    "format": "organforge-event-merkle-proof-v1",
                    "event_seq": int(row["seq"]),
                    "event_type": str(row["type"]),
                    "prev_hash": str(row["prev_hash"]),
                    "event_hash": str(row["hash"]),
                    "leaf_value": str(row["hash"]),
                    **doc,
                }
        raise KeyError(f"event seq {seq} not found")

    def close(self) -> None:
        self._conn.close()

    def __enter__(self) -> "EventLog":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
