"""M5-2 acceptance: interference panel mount gate.

- clean organ passes (own recall ≥ 0.90, false-fire = 0, route-steal = 0,
  neutral KL = 0)
- interfering organ rejected (fires on neutral chat / existing tasks)
- false-fire = 0 exactly on existing organ task prompts + neutral chat
- route-steal = 0 (existing recall drop ≤ ε)
- neutral KL ≤ ε (target exact 0)
"""

from __future__ import annotations

from organforge.evidence.interference import InterferencePanel, InterferenceSpec


def _panel() -> InterferencePanel:
    return InterferencePanel(InterferenceSpec())


def test_clean_organ_accepted():
    """Own recall ≥ 0.90, false-fire = 0, route-steal = 0, KL = 0 ⇒ accepted."""
    panel = _panel()
    result = panel.run(
        own_task_recall=0.95,
        false_fire_on_existing=0,
        false_fire_on_neutral=0,
        neutral_chat_n=100,
        existing_recall_before={"org_a": 0.92, "org_b": 0.88},
        existing_recall_after={"org_a": 0.92, "org_b": 0.88},
        neutral_kl=0.0,
    )
    assert result.accepted is True
    assert result.rejected is False
    assert result.reasons == []


def test_interfering_organ_rejected_false_fire_neutral():
    """False-fire > 0 on neutral chat ⇒ rejected."""
    panel = _panel()
    result = panel.run(
        own_task_recall=0.95,
        false_fire_on_existing=0,
        false_fire_on_neutral=3,  # fires on neutral chat
        neutral_chat_n=100,
        existing_recall_before={"org_a": 0.92},
        existing_recall_after={"org_a": 0.92},
        neutral_kl=0.0,
    )
    assert result.accepted is False
    assert result.rejected is True
    assert "false-fire" in result.reasons[0]


def test_false_fire_must_be_exactly_zero():
    """False-fire = 0 exactly — even 1 false fire on existing tasks rejects."""
    panel = _panel()
    result = panel.run(
        own_task_recall=0.95,
        false_fire_on_existing=1,  # fires on an existing organ's task
        false_fire_on_neutral=0,
        neutral_chat_n=100,
        existing_recall_before={"org_a": 0.92},
        existing_recall_after={"org_a": 0.92},
        neutral_kl=0.0,
    )
    assert result.accepted is False
    assert "false-fire" in result.reasons[0]


def test_route_steal_rejected():
    """Existing recall drop > ε (target 0) ⇒ rejected (route-steal)."""
    panel = _panel()
    result = panel.run(
        own_task_recall=0.95,
        false_fire_on_existing=0,
        false_fire_on_neutral=0,
        neutral_chat_n=100,
        existing_recall_before={"org_a": 0.92},
        existing_recall_after={"org_a": 0.80},  # 0.12 drop > ε=0
        neutral_kl=0.0,
    )
    assert result.accepted is False
    assert "route-steal" in result.reasons[0]


def test_neutral_kl_rejected():
    """Neutral KL > ε (target exact 0) ⇒ rejected."""
    panel = _panel()
    result = panel.run(
        own_task_recall=0.95,
        false_fire_on_existing=0,
        false_fire_on_neutral=0,
        neutral_chat_n=100,
        existing_recall_before={"org_a": 0.92},
        existing_recall_after={"org_a": 0.92},
        neutral_kl=0.05,  # > ε = 0
    )
    assert result.accepted is False
    assert "neutral KL" in result.reasons[0]


def test_own_task_recall_below_floor_rejected():
    """Own-task recall < 0.90 ⇒ rejected."""
    panel = _panel()
    result = panel.run(
        own_task_recall=0.85,  # < 0.90
        false_fire_on_existing=0,
        false_fire_on_neutral=0,
        neutral_chat_n=100,
        existing_recall_before={"org_a": 0.92},
        existing_recall_after={"org_a": 0.92},
        neutral_kl=0.0,
    )
    assert result.accepted is False
    assert "own-task recall" in result.reasons[0]


def test_neutral_chat_n_below_100_rejected():
    """Neutral chat N < 100 ⇒ rejected (insufficient evidence)."""
    panel = _panel()
    result = panel.run(
        own_task_recall=0.95,
        false_fire_on_existing=0,
        false_fire_on_neutral=0,
        neutral_chat_n=50,  # < 100
        existing_recall_before={"org_a": 0.92},
        existing_recall_after={"org_a": 0.92},
        neutral_kl=0.0,
    )
    assert result.accepted is False
    assert "false-fire" in result.reasons[0]


def test_boundary_recall_exact_floor_accepted():
    """Own-task recall exactly 0.90 (boundary inclusive) ⇒ accepted."""
    panel = _panel()
    result = panel.run(
        own_task_recall=0.90,
        false_fire_on_existing=0,
        false_fire_on_neutral=0,
        neutral_chat_n=100,
        existing_recall_before={"org_a": 0.92},
        existing_recall_after={"org_a": 0.92},
        neutral_kl=0.0,
    )
    assert result.accepted is True
