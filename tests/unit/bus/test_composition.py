"""Simultaneous composition tests (README §6.3; experimental.composition).

Gated behind `experimental.composition` (default false). Pure stdlib,
deterministic with injected delta/output callables — no model, no GPU.
"""

from __future__ import annotations

from organforge.bus.composition import (
    CompositionGate,
    CompositionReport,
    SCompSpec,
    _kl_divergence,
    _softmax,
)
from organforge.experimental import is_enabled, reset_defaults, set_enabled


def test_kl_divergence_identical_is_zero():
    p = [0.5, 0.3, 0.2]
    assert abs(_kl_divergence(p, p)) < 1e-12


def test_kl_divergence_non_negative():
    p = [0.5, 0.3, 0.2]
    q = [0.2, 0.3, 0.5]
    assert _kl_divergence(p, q) >= 0.0


def test_softsums_to_one():
    v = [1.0, 2.0, 3.0]
    s = _softmax(v)
    assert abs(sum(s) - 1.0) < 1e-12
    assert all(x >= 0 for x in s)


def test_composition_flag_disabled_reports_unsafe():
    reset_defaults()
    assert is_enabled("experimental.composition") is False
    spec = SCompSpec(name="s-comp-test")
    delta = lambda oid, s: 1.0
    output = lambda d: [0.5, 0.5]
    gate = CompositionGate(spec, delta, output, states=["s1", "s2"])
    report = gate.evaluate(["organ-a", "organ-b"])
    assert report.safe is False
    assert "experimental.composition flag is disabled" in report.reasons[0]


def test_composition_single_organ_trivially_safe():
    reset_defaults()
    set_enabled("experimental.composition", True)
    try:
        spec = SCompSpec(name="s-comp-test")
        delta = lambda oid, s: 1.0
        output = lambda d: [0.5, 0.5]
        gate = CompositionGate(spec, delta, output, states=["s1"])
        report = gate.evaluate(["organ-a"])
        assert report.safe is True
        assert report.pairwise == {}
    finally:
        reset_defaults()


def test_composition_exceeds_max_organs_unsafe():
    reset_defaults()
    set_enabled("experimental.composition", True)
    try:
        spec = SCompSpec(name="s-comp-test", max_organs=2)
        delta = lambda oid, s: 0.1
        output = lambda d: [0.5, 0.5]
        gate = CompositionGate(spec, delta, output, states=["s1", "s2"])
        report = gate.evaluate(["a", "b", "c"])
        assert report.safe is False
        assert any("max_organs" in r for r in report.reasons)
    finally:
        reset_defaults()


def test_composition_linear_small_deltas_safe():
    """Small deltas + high threshold => low KL, composition safe."""
    reset_defaults()
    set_enabled("experimental.composition", True)
    try:
        spec = SCompSpec(
            name="s-comp-small",
            pairwise_interference_max=0.5,
            kl_under_composition_max=0.5,
        )
        def delta(oid, s):
            return {"a": 0.1, "b": 0.1}[oid]

        def output(d):
            return _softmax([d, 0.0])

        gate = CompositionGate(spec, delta, output, states=["s1", "s2"])
        report = gate.evaluate(["a", "b"])
        assert report.safe is True, report.reasons
        assert report.kl_under_composition < 0.5
        assert report.max_pairwise_interference < 0.5
        assert len(report.dose_response) == 2
    finally:
        reset_defaults()


def test_composition_large_deltas_unsafe_with_low_threshold():
    """Large deltas + low threshold => high KL, composition unsafe."""
    reset_defaults()
    set_enabled("experimental.composition", True)
    try:
        spec = SCompSpec(
            name="s-comp-large",
            pairwise_interference_max=0.001,
            kl_under_composition_max=0.001,
        )
        def delta(oid, s):
            return {"a": 5.0, "b": 5.0}[oid]

        def output(d):
            return _softmax([d, 0.0])

        gate = CompositionGate(spec, delta, output, states=["s1"])
        report = gate.evaluate(["a", "b"])
        assert report.safe is False, report.reasons
        assert report.kl_under_composition > 0.001
    finally:
        reset_defaults()


def test_pairwise_interference_matrix_shape():
    reset_defaults()
    set_enabled("experimental.composition", True)
    try:
        spec = SCompSpec(name="s-comp", pairwise_interference_max=1.0,
                         kl_under_composition_max=1.0)
        effects = {"x": 0.5, "y": 0.5, "z": 0.5}
        def delta(oid, s):
            return effects[oid]
        def output(d):
            return _softmax([d, -d])
        gate = CompositionGate(spec, delta, output, states=["s1", "s2"])
        report = gate.evaluate(["x", "y", "z"])
        # 3 choose 2 = 3 pairs
        assert len(report.pairwise) == 3
        expected_pairs = {("x", "y"), ("x", "z"), ("y", "z")}
        assert set(report.pairwise.keys()) == expected_pairs
        for pair, m in report.pairwise.items():
            assert m.organ_a in pair
            assert m.organ_b in pair
            assert isinstance(m.interference, float)
            assert isinstance(m.kl_combined_vs_individual, float)
    finally:
        reset_defaults()


def test_dose_response_recorded():
    reset_defaults()
    set_enabled("experimental.composition", True)
    try:
        spec = SCompSpec(name="s-comp", max_organs=3,
                         pairwise_interference_max=1.0,
                         kl_under_composition_max=1.0)
        def delta(oid, s):
            return 1.0
        def output(d):
            return _softmax([d, -d])
        gate = CompositionGate(spec, delta, output, states=["s1"])
        report = gate.evaluate(["a", "b", "c"])
        assert len(report.dose_response) == 3
        assert report.dose_response[0] == (1, 1.0)
        assert report.dose_response[1] == (2, 2.0)
        assert report.dose_response[2] == (3, 3.0)
    finally:
        reset_defaults()


def test_dose_response_floor_blocks():
    reset_defaults()
    set_enabled("experimental.composition", True)
    try:
        spec = SCompSpec(name="s-comp", max_organs=2,
                         dose_response_floor=5.0,
                         pairwise_interference_max=1.0,
                         kl_under_composition_max=1.0)
        def delta(oid, s):
            return 1.0  # per-organ effect too small vs floor 5.0
        def output(d):
            return _softmax([d, -d])
        gate = CompositionGate(spec, delta, output, states=["s1", "s2"])
        report = gate.evaluate(["a", "b"])
        assert report.safe is False
        assert any("dose-response" in r for r in report.reasons)
    finally:
        reset_defaults()


def test_det_gate_violation_blocks():
    """A DET gate failure (high pairwise interference) blocks composition."""
    reset_defaults()
    set_enabled("experimental.composition", True)
    try:
        spec = SCompSpec(name="s-comp", det_gates={"false_fire_zero": True},
                         pairwise_interference_max=1.0,
                         kl_under_composition_max=1.0)
        def delta(oid, s):
            return {"a": 5.0, "b": 5.0}[oid]

        # Step output: delta 5 -> class 0, delta 10 -> class 1.
        # Combined (10) lands on class 1, individuals (5) on class 0 =>
        # KL(P||Q) is large -> det gate proxy fails.
        def output(d):
            if d >= 9.0:
                return [0.0, 1.0]
            return [1.0, 0.0]

        gate = CompositionGate(spec, delta, output, states=["s1"])
        report = gate.evaluate(["a", "b"])
        assert report.safe is False, report.reasons
        assert report.max_pairwise_interference > 1.0
    finally:
        reset_defaults()


def test_report_rejected_property():
    spec = SCompSpec(name="x")
    report = CompositionReport(
        spec=spec, pairwise={}, max_pairwise_interference=0.0,
        kl_under_composition=0.0, dose_response=[], neutral_kl=0.0,
        safe=False, reasons=["boom"],
    )
    assert report.rejected is True
    report2 = CompositionReport(
        spec=spec, pairwise={}, max_pairwise_interference=0.0,
        kl_under_composition=0.0, dose_response=[], neutral_kl=0.0,
        safe=True, reasons=[],
    )
    assert report2.rejected is False
