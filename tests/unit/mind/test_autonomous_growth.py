"""Unattended autonomy growth tests (README §9.1, §10.6; experimental.autonomy).

Gated behind `experimental.autonomy` (default false) + S10-G1. Pure stdlib,
deterministic with injected stage callables — no model, no GPU.
"""

from __future__ import annotations

from organforge.experimental import is_enabled, reset_defaults, set_enabled
from organforge.mind.autonomous_growth import (
    AutonomousGrowth,
    AutonomousGrowthReport,
    InductionResult,
)
from organforge.mind.autonomy import AutonomyMode, AutonomyStateMachine


def _make_sm(autonomous: bool = False) -> AutonomyStateMachine:
    sm = AutonomyStateMachine()
    if autonomous:
        sm.autonomous_enabled = True
        sm.mode = AutonomyMode.AUTONOMOUS
    return sm


def _stages(
    crucible_verdict: str = "PASS",
    panel_ok: bool = True,
    mount_ok: bool = True,
    induce_raises: bool = False,
):
    def failure_mine() -> list[dict]:
        return [{"pattern": "ledger_drift"}]

    def induce(pattern: dict) -> dict:
        if induce_raises:
            raise RuntimeError("induction failed")
        return {
            "organ_id": "organ-1",
            "pattern": pattern,
            "receipt": {"verdict": "PASS", "manifest_hash": "abc"},
        }

    def crucible(organ: dict) -> str:
        return crucible_verdict

    def interference_panel(organ: dict) -> bool:
        return panel_ok

    def mount(organ: dict, receipt: dict) -> bool:
        return mount_ok

    return failure_mine, induce, crucible, interference_panel, mount


def test_autonomous_growth_requires_flag_and_s10_g1():
    """Guard: in AUTONOMOUS mode (flag + S10-G1) => cycle proceeds."""
    set_enabled("experimental.autonomy", True)
    try:
        sm = _make_sm(autonomous=True)
        fm, ind, cr, pan, mt = _stages()
        ag = AutonomousGrowth(sm, fm, ind, cr, pan, mt)
        result = ag.run_cycle()
        assert result.ok is True
        assert result.mount_approved is True
        assert sm.halted is False
    finally:
        reset_defaults()


def test_guard_rejects_when_not_autonomous():
    """GUIDED mode => run_cycle returns guard failure, does not halt."""
    reset_defaults()
    sm = _make_sm(autonomous=False)
    fm, ind, cr, pan, mt = _stages()
    ag = AutonomousGrowth(sm, fm, ind, cr, pan, mt)
    result = ag.run_cycle()
    assert result.ok is False
    assert result.stage == "guard"
    assert "AUTONOMOUS mode not active" in result.detail
    assert sm.halted is False


def test_flag_disabled_blocks_unattended_induction():
    """experimental.autonomy disabled => cannot enter AUTONOMOUS."""
    reset_defaults()
    assert is_enabled("experimental.autonomy") is False
    sm = _make_sm(autonomous=False)
    ok, reason = sm.enable_autonomous(s10_g1_passed=True)
    assert ok is False
    assert "experimental.autonomy flag is disabled" in reason
    reset_defaults()


def test_full_cycle_auto_approves_mount():
    reset_defaults()
    set_enabled("experimental.autonomy", True)
    try:
        sm = _make_sm(autonomous=True)
        fm, ind, cr, pan, mt = _stages()
        ag = AutonomousGrowth(sm, fm, ind, cr, pan, mt)
        report = ag.run(max_cycles=1)
        assert report.halted is False
        assert report.success is True
        assert report.mounts_approved == 1
        assert len(report.cycles) == 1
        assert report.cycles[0].ok is True
        assert report.cycles[0].mount_approved is True
    finally:
        reset_defaults()


def test_crucible_below_pass_no_mount_no_halt():
    """Crucible HOLD/FAIL => honest null: no mount, but not a DET violation
    so autonomy is not halted."""
    reset_defaults()
    set_enabled("experimental.autonomy", True)
    try:
        sm = _make_sm(autonomous=True)
        fm, ind, cr, pan, mt = _stages(crucible_verdict="HOLD")
        ag = AutonomousGrowth(sm, fm, ind, cr, pan, mt)
        report = ag.run(max_cycles=1)
        assert report.halted is False
        assert report.success is False
        assert report.mounts_approved == 0
        assert len(report.cycles) == 1
        assert report.cycles[0].ok is False
        assert report.cycles[0].stage == "crucible"
        # No alert raised for an honest null.
        assert len(sm.alerts) == 0
    finally:
        reset_defaults()


def test_interference_panel_reject_no_mount_no_halt():
    reset_defaults()
    set_enabled("experimental.autonomy", True)
    try:
        sm = _make_sm(autonomous=True)
        fm, ind, cr, pan, mt = _stages(panel_ok=False)
        ag = AutonomousGrowth(sm, fm, ind, cr, pan, mt)
        report = ag.run(max_cycles=1)
        assert report.halted is False
        assert report.mounts_approved == 0
        assert len(sm.alerts) == 0
    finally:
        reset_defaults()


def test_mount_rejected_no_mount_no_halt():
    reset_defaults()
    set_enabled("experimental.autonomy", True)
    try:
        sm = _make_sm(autonomous=True)
        fm, ind, cr, pan, mt = _stages(mount_ok=False)
        ag = AutonomousGrowth(sm, fm, ind, cr, pan, mt)
        report = ag.run(max_cycles=1)
        assert report.halted is False
        assert report.mounts_approved == 0
        assert len(sm.alerts) == 0
    finally:
        reset_defaults()


def test_induce_exception_halts():
    reset_defaults()
    set_enabled("experimental.autonomy", True)
    try:
        sm = _make_sm(autonomous=True)
        fm, ind, cr, pan, mt = _stages(induce_raises=True)
        ag = AutonomousGrowth(sm, fm, ind, cr, pan, mt)
        report = ag.run(max_cycles=1)
        assert report.halted is True
        assert "induce" in sm.alerts[0]
    finally:
        reset_defaults()


def test_no_patterns_mined_returns_guard_failure():
    reset_defaults()
    set_enabled("experimental.autonomy", True)
    try:
        sm = _make_sm(autonomous=True)

        def empty_mine() -> list[dict]:
            return []

        ag = AutonomousGrowth(sm, empty_mine, lambda p: {}, lambda o: "PASS",
                              lambda o: True, lambda o, r: True)
        result = ag.run_cycle()
        assert result.ok is False
        assert result.stage == "failure_mine"
        assert sm.halted is False  # no patterns is not a DET violation
    finally:
        reset_defaults()


def test_report_success_property():
    report = AutonomousGrowthReport()
    assert report.success is False
    report.mounts_approved = 1
    assert report.success is True
    report.halted = True
    assert report.success is False


def test_induction_result_fields():
    r = InductionResult(stage="mount", ok=True, mount_approved=True,
                        detail="ok")
    assert r.stage == "mount"
    assert r.ok is True
    assert r.mount_approved is True
