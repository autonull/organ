"""M5-1 acceptance: Crucible verdict ladder + statistical machinery.

- null-skill fixture ⇒ HOLD/FAIL, not PASS
- shams collapse on null fixture (organ − sham < 0.30 ⇒ not STRONG_PASS)
- strong pass on alternative (all DET + primary p<0.01 + effect ≥ floor)
- Holm correction on secondaries
- post-hoc threshold/N/seed/primary change ⇒ void
- PARTIAL: primary met, secondary missed
- FAIL: any DET violated
"""

from __future__ import annotations

from organforge.evidence.crucible import Crucible, CrucibleSpec


def _spec(**overrides) -> CrucibleSpec:
    base = dict(
        primary_gate="capability_lift",
        primary_p_threshold=0.01,
        primary_effect_floor=0.20,
        secondaries={
            "false_fire": {"p_threshold": 0.05, "effect_floor": 0.0},
            "route_steal": {"p_threshold": 0.05, "effect_floor": 0.0},
        },
        N=96,
        seeds=[7],
        correction="holm",
        det_gates={"recall_ge_090": True, "neutral_kl": True},
    )
    base.update(overrides)
    return CrucibleSpec(**base)


def test_null_skill_not_pass():
    """Null-skill fixture ⇒ HOLD/FAIL, not PASS (primary not met)."""
    spec = _spec()
    c = Crucible(spec)
    result = c.run(
        primary_p=0.50, primary_effect=0.05,
        secondary_results={
            "false_fire": {"p": 0.50, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
            "route_steal": {"p": 0.50, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
        },
        sham_organ=0.55, sham_sham=0.50,  # organ−sham=0.05 < 0.30 ⇒ shams fail
        det_results={"recall_ge_090": True, "neutral_kl": True},
    )
    assert result.verdict in ("HOLD", "FAIL")
    assert result.verdict != "PASS" and result.verdict != "STRONG_PASS"


def test_shams_collapse_on_null():
    """organ − sham < 0.30 ⇒ shams fail ⇒ not STRONG_PASS."""
    spec = _spec()
    c = Crucible(spec)
    result = c.run(
        primary_p=0.001, primary_effect=0.50,
        secondary_results={
            "false_fire": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
            "route_steal": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
        },
        sham_organ=0.55, sham_sham=0.52,  # sham 0.52 ≤ 0.60 ✓; organ−sham 0.03 < 0.30 ✗
        det_results={"recall_ge_090": True, "neutral_kl": True},
    )
    assert result.sham_pass is False
    assert result.verdict != "STRONG_PASS"


def test_strong_pass_on_alternative():
    """All DET + primary p<0.01 + effect ≥ floor + shams + secondaries ⇒ STRONG_PASS."""
    spec = _spec()
    c = Crucible(spec)
    result = c.run(
        primary_p=0.001, primary_effect=0.45,
        secondary_results={
            "false_fire": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
            "route_steal": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
        },
        sham_organ=0.92, sham_sham=0.50,  # sham ≤ 0.60 ✓; organ−sham 0.42 ≥ 0.30 ✓
        det_results={"recall_ge_090": True, "neutral_kl": True},
    )
    assert result.verdict == "STRONG_PASS"
    assert result.primary_met is True
    assert result.sham_pass is True


def test_partial_primary_met_secondary_missed():
    """Primary met, secondary missed ⇒ PARTIAL."""
    spec = _spec()
    c = Crucible(spec)
    result = c.run(
        primary_p=0.001, primary_effect=0.45,
        secondary_results={
            "false_fire": {"p": 0.50, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},  # missed
            "route_steal": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
        },
        sham_organ=0.92, sham_sham=0.50,
        det_results={"recall_ge_090": True, "neutral_kl": True},
    )
    assert result.verdict == "PARTIAL"


def test_fail_det_violated():
    """Any DET violated ⇒ FAIL."""
    spec = _spec()
    c = Crucible(spec)
    result = c.run(
        primary_p=0.001, primary_effect=0.45,
        secondary_results={
            "false_fire": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
            "route_steal": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
        },
        sham_organ=0.92, sham_sham=0.50,
        det_results={"recall_ge_090": False, "neutral_kl": True},  # DET violated
    )
    assert result.verdict == "FAIL"
    assert result.det_ok is False


def test_holm_correction_secondaries():
    """Holm-adjusted secondaries: small p values survive correction."""
    spec = _spec()
    c = Crucible(spec)
    result = c.run(
        primary_p=0.001, primary_effect=0.45,
        secondary_results={
            "false_fire": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
            "route_steal": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
        },
        sham_organ=0.92, sham_sham=0.50,
        det_results={"recall_ge_090": True, "neutral_kl": True},
    )
    assert result.verdict == "STRONG_PASS"
    for name, res in result.secondaries.items():
        assert res["met"] is True
        assert res["holm_adjusted_p"] is not None


def test_post_hoc_change_voids():
    """Post-hoc change to thresholds/N/seed/primary ⇒ void ⇒ HOLD."""
    spec = _spec()
    c = Crucible(spec)
    result = c.run(
        primary_p=0.001, primary_effect=0.45,
        secondary_results={
            "false_fire": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
            "route_steal": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
        },
        sham_organ=0.92, sham_sham=0.50,
        det_results={"recall_ge_090": True, "neutral_kl": True},
        post_hoc_changed=True,
    )
    assert result.void is True
    assert result.verdict == "HOLD"


def test_min_n_rule_hold():
    """Min-N rule not satisfied ⇒ HOLD."""
    spec = _spec(min_n_threshold=10.0, expected_fixes=5.0)  # 5 < 2×10=20
    c = Crucible(spec)
    result = c.run(
        primary_p=0.001, primary_effect=0.45,
        secondary_results={
            "false_fire": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
            "route_steal": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
        },
        sham_organ=0.92, sham_sham=0.50,
        det_results={"recall_ge_090": True, "neutral_kl": True},
    )
    assert result.verdict == "HOLD"
    assert result.min_n_ok is False


def test_deterministic_repeatable():
    """Same inputs ⇒ same verdict (deterministic)."""
    spec = _spec()
    c1 = Crucible(spec)
    c2 = Crucible(spec)
    kwargs = dict(
        primary_p=0.001, primary_effect=0.45,
        secondary_results={
            "false_fire": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
        },
        sham_organ=0.92, sham_sham=0.50,
        det_results={"recall_ge_090": True, "neutral_kl": True},
    )
    assert c1.run(**kwargs).verdict == c2.run(**kwargs).verdict
