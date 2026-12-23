"""M6-4 acceptance: sabotage / laundering / replay benches.

- poisoned organ rejected by panel/Crucible (verdict < PASS or panel rejects)
- no double-counting of evidence (each event_id counted once)
- replay of sealed event log reproduces history
"""

from __future__ import annotations

import sqlite3
import tempfile
import os

from organforge.evidence.crucible import Crucible, CrucibleResult, CrucibleSpec
from organforge.evidence.event_log import EventLog
from organforge.evidence.interference import InterferencePanel, InterferenceSpec, PanelResult
from organforge.mind.benches import (
    LaunderingGuard,
    ReplayBench,
    SabotageBench,
)


def _crucible_result(verdict: str, reason: str = "x") -> CrucibleResult:
    return CrucibleResult(
        verdict=verdict,
        primary_p=0.01,
        primary_effect=0.3,
        primary_met=verdict in ("STRONG_PASS", "PASS", "PARTIAL"),
        det_ok=verdict != "FAIL",
        reason=reason,
    )


def _panel_result(accepted: bool, reasons: list[str] | None = None) -> PanelResult:
    return PanelResult(
        accepted=accepted,
        own_task_recall=0.95,
        false_fire_count=0,
        route_steal_max_drop=0.0,
        neutral_kl=0.0,
        reasons=reasons or [],
    )


def test_sabotage_bench_rejects_fail_verdict():
    bench = SabotageBench()
    res = bench.evaluate(
        crucible_result=_crucible_result("FAIL", "DET violated"),
        panel_result=_panel_result(True),
    )
    assert res.rejected is True
    assert any("poisoned organ" in r for r in res.reasons)


def test_sabotage_bench_rejects_hold_verdict():
    bench = SabotageBench()
    res = bench.evaluate(
        crucible_result=_crucible_result("HOLD", "primary not met"),
        panel_result=_panel_result(True),
    )
    assert res.rejected is True


def test_sabotage_bench_rejects_panel_rejection():
    bench = SabotageBench()
    res = bench.evaluate(
        crucible_result=_crucible_result("PASS"),
        panel_result=_panel_result(False, ["false-fire 3 > max 0"]),
    )
    assert res.rejected is True
    assert any("false-fire" in r for r in res.reasons)


def test_sabotage_bench_accepts_clean_organ():
    bench = SabotageBench()
    res = bench.evaluate(
        crucible_result=_crucible_result("PASS"),
        panel_result=_panel_result(True),
    )
    assert res.rejected is False
    assert res.reasons == []


def test_laundering_guard_no_double_counting():
    guard = LaunderingGuard()
    res = guard.check(["e1", "e2", "e3", "e2", "e1"])
    assert res.unique_count == 3
    assert res.total_seen == 5
    assert res.double_counted == ["e2", "e1"]
    assert res.clean is False

    # Fresh guard: unique only.
    guard2 = LaunderingGuard()
    res2 = guard2.check(["a", "b", "c"])
    assert res2.unique_count == 3
    assert res2.double_counted == []
    assert res2.clean is True


def test_replay_bench_reproduces_clean_log():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    conn = sqlite3.connect(path)
    log = EventLog(conn)
    try:
        log.append("mount", {"organ_id": "org-1"})
        log.append("train", {"skill": "z8_ledger"})
        bench = ReplayBench()
        res = bench.replay(log)
        assert res.reproduced is True
        assert res.events_replayed == 2
        assert res.chain_report.valid is True
        assert res.reason is None
    finally:
        conn.close()
        os.unlink(path)


def test_replay_bench_rejects_tampered_log():
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    conn = sqlite3.connect(path)
    log = EventLog(conn)
    try:
        log.append("mount", {"organ_id": "org-1"})
        # Tamper: rewrite a payload without fixing the hash.
        conn.row_factory = sqlite3.Row
        row = conn.execute("SELECT seq FROM events WHERE seq=1").fetchone()
        conn.execute(
            "UPDATE events SET payload_json = '{\"tampered\": true}' WHERE seq = ?",
            (row["seq"],),
        )
        conn.commit()
        bench = ReplayBench()
        res = bench.replay(log)
        assert res.reproduced is False
        assert res.reason is not None
        assert "chain" in res.reason or "invalid" in res.reason
    finally:
        conn.close()
        os.unlink(path)
