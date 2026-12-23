"""M7-1 acceptance: S10-G1 autonomy enable gate.

- gate evaluator false if any condition missing
- true only when all conditions hold
- injected DET violation triggers revert + halt + alert
"""

from __future__ import annotations

from organforge.mind.s10_g1 import AutonomyGateController, S10G1Gate


def _all_conditions() -> dict[str, bool]:
    return {name: True for name in S10G1Gate.REQUIRED_CONDITIONS}


def test_gate_enabled_when_all_conditions_hold():
    gate = S10G1Gate()
    ev = gate.evaluate(_all_conditions())
    assert ev.enabled is True
    assert ev.missing == []
    assert "all S10-G1 conditions satisfied" in ev.reason


def test_gate_disabled_if_any_condition_missing():
    gate = S10G1Gate()
    for name in S10G1Gate.REQUIRED_CONDITIONS:
        conditions = _all_conditions()
        conditions[name] = False
        ev = gate.evaluate(conditions)
        assert ev.enabled is False, f"should be disabled when {name} missing"
        assert name in ev.missing


def test_core_not_certified_blocks_gate():
    gate = S10G1Gate()
    conditions = _all_conditions()
    conditions["core_certified"] = False
    ev = gate.evaluate(conditions)
    assert ev.enabled is False
    assert "core_certified" in ev.missing


def test_grounding_not_verified_blocks_gate():
    gate = S10G1Gate()
    conditions = _all_conditions()
    conditions["grounding_verified"] = False
    ev = gate.evaluate(conditions)
    assert ev.enabled is False


def test_interference_panel_not_passed_blocks_gate():
    gate = S10G1Gate()
    conditions = _all_conditions()
    conditions["interference_panel_passed"] = False
    ev = gate.evaluate(conditions)
    assert ev.enabled is False


def test_budget_not_ok_blocks_gate():
    gate = S10G1Gate()
    conditions = _all_conditions()
    conditions["budget_ok"] = False
    ev = gate.evaluate(conditions)
    assert ev.enabled is False


def test_firewall_not_active_blocks_gate():
    gate = S10G1Gate()
    conditions = _all_conditions()
    conditions["firewall_active"] = False
    ev = gate.evaluate(conditions)
    assert ev.enabled is False


def test_controller_enabled_only_after_gate_passes():
    ctrl = AutonomyGateController()
    assert ctrl.is_enabled() is False
    ctrl.evaluate(_all_conditions())
    assert ctrl.is_enabled() is True


def test_controller_det_violation_reverts_halts_alerts():
    ctrl = AutonomyGateController()
    ctrl.evaluate(_all_conditions())
    assert ctrl.is_enabled() is True
    ctrl.on_det_violation("receipt hash mismatch")
    assert ctrl.is_enabled() is False
    assert ctrl.halted is True
    assert len(ctrl.alerts) == 1
    assert "DET violation" in ctrl.alerts[0]


def test_controller_det_violation_then_gate_still_disabled():
    ctrl = AutonomyGateController()
    ctrl.on_det_violation("budget exceeded")
    ctrl.evaluate(_all_conditions())  # even though all conditions hold
    assert ctrl.is_enabled() is False  # halted overrides gate
    assert ctrl.halted is True
