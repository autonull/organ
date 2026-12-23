"""M0-4 acceptance: event-log hash chain.

- clean log verifies (ChainReport.valid)
- corrupted middle row fails (ChainError on open/recover=False)
- simulated power-loss (torn tail row) recovers to last sealed row
"""

from __future__ import annotations

import sqlite3
import tempfile
import os

from organforge.evidence.event_log import EventLog, ChainError, GENESIS_HASH


def _append_events(log: EventLog, n: int = 5) -> list[int]:
    seqs = []
    for i in range(n):
        seqs.append(
            log.append(
                "mount",
                {"organ_id": f"org-{i}", "version": "1", "step": i},
            )
        )
    return seqs


def test_clean_chain_verifies():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        conn = sqlite3.connect(path)
        log = EventLog(conn)
        _append_events(log, 7)
        report = log.verify_chain()
        assert report.valid is True
        assert report.rows == 7
        assert report.first_bad_seq is None
        assert report.last_consistent_seq == 7
        log.close()
    finally:
        os.unlink(path)


def test_genesis_uses_genesis_hash():
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        conn = sqlite3.connect(path)
        log = EventLog(conn)
        seq = log.append("mount", {"organ_id": "org-0"})
        assert seq == 1
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT prev_hash, hash FROM events WHERE seq=1").fetchone()
        assert row["prev_hash"] == GENESIS_HASH
        assert len(row["hash"]) == 64
        log.close()
    finally:
        os.unlink(path)


def test_chain_hashes_are_deterministic_on_reopen():
    """Same events => same hashes across reopens (no timestamps in chain)."""
    events = [("train", {"skill": "z8_ledger"}), ("mount", {"organ_id": "org-1"})]

    def build(path: str) -> list[tuple[str, str]]:
        conn = sqlite3.connect(path)
        log = EventLog(conn)
        for etype, payload in events:
            log.append(etype, payload)
        conn.row_factory = sqlite3.Row
        rows = conn.execute("SELECT hash FROM events ORDER BY seq ASC").fetchall()
        result = [r["hash"] for r in rows]
        log.close()
        return result

    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path_a = f.name
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path_b = f.name
    try:
        assert build(path_a) == build(path_b)
    finally:
        os.unlink(path_a)
        os.unlink(path_b)


def test_corrupted_middle_row_fails():
    """Tampering a middle row breaks the chain; open(recover=False) raises."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        conn = sqlite3.connect(path)
        log = EventLog(conn)
        _append_events(log, 5)
        log.close()

        # Tamper: rewrite the payload of a middle row without fixing the hash.
        conn = sqlite3.connect(path)
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT seq FROM events WHERE seq=3").fetchone()
        conn.execute(
            "UPDATE events SET payload_json = '{\"tampered\": true}' WHERE seq = ?",
            (row["seq"],),
        )
        conn.commit()
        conn.close()

        try:
            EventLog.open(path, recover=False)
        except ChainError:
            pass
        else:
            raise AssertionError("corrupted middle row should raise ChainError")
    finally:
        os.unlink(path)


def test_torn_tail_recovers_to_last_sealed_row():
    """Simulated power-loss: append a garbage final row, then recover truncates it."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        conn = sqlite3.connect(path)
        log = EventLog(conn)
        good_seqs = _append_events(log, 4)
        # Simulate a torn write: garbage final row that does not chain.
        conn.row_factory = sqlite3.Row
        last = conn.execute(
            "SELECT hash FROM events ORDER BY seq DESC LIMIT 1"
        ).fetchone()
        conn.execute(
            "INSERT INTO events (seq, prev_hash, hash, type, payload_json, ts) "
            "VALUES (?, ?, ?, 'torn', 'garbage', '1970-01-01T00:00:00+00:00')",
            (5, last["hash"], "torn-hash-not-chained"),
        )
        conn.commit()
        log.close()

        # Strict open fails on the torn tail.
        try:
            EventLog.open(path, recover=False)
        except ChainError:
            pass
        else:
            raise AssertionError("torn tail should fail strict open")

        # Recovery truncates to the last sealed row.
        recovered = EventLog.open(path, recover=True)
        report = recovered.verify_chain()
        assert report.valid is True
        assert report.last_consistent_seq == 4
        assert report.rows == 4
        recovered.close()
    finally:
        os.unlink(path)


def test_append_hash_chains_to_previous():
    """Each row's prev_hash equals the previous row's hash."""
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as f:
        path = f.name
    try:
        conn = sqlite3.connect(path)
        log = EventLog(conn)
        _append_events(log, 6)
        conn.row_factory = sqlite3.Row
        rows = conn.execute(
            "SELECT seq, prev_hash, hash FROM events ORDER BY seq ASC"
        ).fetchall()
        for i in range(1, len(rows)):
            assert rows[i]["prev_hash"] == rows[i - 1]["hash"]
        assert rows[0]["prev_hash"] == GENESIS_HASH
        log.close()
    finally:
        os.unlink(path)
