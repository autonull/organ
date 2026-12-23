"""M6-2 acceptance: autonomy state machine.

- Default mode = GUIDED
- Mount without human approval rejected in GUIDED
- Human approval approves mount
- AUTONOMOUS toggle inert until S10-G1
- DET violation => auto-revert + halt + alert
"""

from __future__ import annotations

from organforge.experimental import is_enabled, reset_defaults, set_enabled
from organforge.mind.autonomy import AutonomyMode, AutonomyStateMachine


def test_default_mode_guided():
    sm = AutonomyStateMachine()
    assert sm.mode == AutonomyMode.GUIDED
    assert sm.is_guided() is True


def test_mount_without_approval_rejected_in_guided():
    sm = AutonomyStateMachine()
    ok, reason = sm.propose_mount("org-1", {"receipt": "x"}, human_approved=False)
    assert ok is False
    assert "human approval" in reason


def test_mount_with_approval_proposed_in_guided():
    sm = AutonomyStateMachine()
    ok, reason = sm.propose_mount("org-1", {"receipt": "x"}, human_approved=True)
    assert ok is True
    ok, reason = sm.approve_mount("org-1")
    assert ok is True


def test_autonomous_inert_until_s10_g1():
    sm = AutonomyStateMachine()
    ok, reason = sm.enable_autonomous(s10_g1_passed=False)
    assert ok is False
    assert sm.autonomous_enabled is False
    assert sm.mode == AutonomyMode.GUIDED


def test_autonomous_inert_until_flag_enabled():
    """S10-G1 passes but experimental.autonomy flag disabled => still inert."""
    reset_defaults()
    assert is_enabled("experimental.autonomy") is False
    sm = AutonomyStateMachine()
    ok, reason = sm.enable_autonomous(s10_g1_passed=True)
    assert ok is False
    assert "experimental.autonomy flag is disabled" in reason
    assert sm.autonomous_enabled is False
    assert sm.mode == AutonomyMode.GUIDED


def test_autonomous_enabled_when_s10_g1_and_flag():
    reset_defaults()
    set_enabled("experimental.autonomy", True)
    try:
        sm = AutonomyStateMachine()
        ok, reason = sm.enable_autonomous(s10_g1_passed=True)
        assert ok is True
        assert sm.autonomous_enabled is True
        assert sm.mode == AutonomyMode.AUTONOMOUS
    finally:
        reset_defaults()


def test_det_violation_halts_and_reverts_to_manual():
    reset_defaults()
    set_enabled("experimental.autonomy", True)
    try:
        sm = AutonomyStateMachine()
        sm.enable_autonomous(s10_g1_passed=True)
        assert sm.mode == AutonomyMode.AUTONOMOUS

        sm.on_det_violation("receipt hash mismatch")
        assert sm.halted is True
        assert sm.mode == AutonomyMode.MANUAL
        assert len(sm.alerts) == 1
        assert "DET violation" in sm.alerts[0]
    finally:
        reset_defaults()
