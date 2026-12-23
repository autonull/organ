"""Auto-tuner sweep tests (README §11; deferred after G7).

Deterministic measure functions — no model, no GPU, no network.
"""

from __future__ import annotations

from organforge.tune.sweep import (
    AutoTuner,
    SweepSpec,
    _holm_adjusted,
    _sign_test_p,
    VERDICTS,
)


def _make_measure_fn(table: dict[tuple[str, int], dict[str, float]]):
    def measure_fn(variant: dict, trial: int) -> dict[str, float]:
        key = (variant["name"], trial)
        return dict(table[key])
    return measure_fn


def test_verdicts_are_crucible_ladder():
    assert VERDICTS == ("STRONG_PASS", "PASS", "PARTIAL", "HOLD", "FAIL")


def test_register_and_run_strong_pass():
    """Primary passes with effect >= floor; all secondaries pass → STRONG_PASS."""
    table = {
        ("baseline", 0): {"tokens_per_s": 10.0, "latency_s": 0.5},
        ("baseline", 1): {"tokens_per_s": 11.0, "latency_s": 0.6},
        ("baseline", 2): {"tokens_per_s": 9.0,  "latency_s": 0.4},
        ("opt",      0): {"tokens_per_s": 15.0, "latency_s": 0.3},
        ("opt",      1): {"tokens_per_s": 16.0, "latency_s": 0.4},
        ("opt",      2): {"tokens_per_s": 14.0, "latency_s": 0.2},
    }
    spec = SweepSpec(
        name="tune-lr",
        variants=[{"name": "baseline", "lr": 0.1},
                  {"name": "opt", "lr": 0.01}],
        primary_metric="tokens_per_s",
        primary_direction="maximize",
        secondaries={"latency_s": "minimize"},
        primary_effect_floor=1.0,
        secondary_effect_floor=0.1,
        n_trials=3,
    )
    tuner = AutoTuner()
    tuner.register_sweep(spec)
    report = tuner.run_sweep(spec, _make_measure_fn(table))

    assert report.verdict == "STRONG_PASS", report.secondary_results
    assert report.primary_pass is True
    assert report.primary_effect >= 1.0
    assert report.best_variant == {"name": "opt", "lr": 0.01}
    assert report.det_violated is False
    # latency secondary: opt lower, all diffs correct direction → p=0.
    sec = report.secondary_results["latency_s"]
    assert sec["pass"] is True
    assert sec["adj_p"] == 0.0


def test_hold_when_primary_below_floor():
    table = {
        ("baseline", 0): {"tokens_per_s": 10.0},
        ("baseline", 1): {"tokens_per_s": 10.0},
        ("baseline", 2): {"tokens_per_s": 10.0},
        ("opt",      0): {"tokens_per_s": 10.3},
        ("opt",      1): {"tokens_per_s": 10.3},
        ("opt",      2): {"tokens_per_s": 10.3},
    }
    spec = SweepSpec(
        name="tune-lr-hold",
        variants=[{"name": "baseline"}, {"name": "opt"}],
        primary_metric="tokens_per_s",
        primary_effect_floor=1.0,
        n_trials=3,
    )
    tuner = AutoTuner()
    report = tuner.run_sweep(spec, _make_measure_fn(table))
    assert report.verdict == "HOLD"
    assert report.primary_pass is False
    assert report.det_violated is False


def test_minimize_direction():
    table = {
        ("baseline", 0): {"latency_s": 1.0},
        ("baseline", 1): {"latency_s": 1.0},
        ("baseline", 2): {"latency_s": 1.0},
        ("opt",      0): {"latency_s": 0.5},
        ("opt",      1): {"latency_s": 0.5},
        ("opt",      2): {"latency_s": 0.5},
    }
    spec = SweepSpec(
        name="tune-latency",
        variants=[{"name": "baseline"}, {"name": "opt"}],
        primary_metric="latency_s",
        primary_direction="minimize",
        primary_effect_floor=0.3,
        n_trials=3,
    )
    tuner = AutoTuner()
    report = tuner.run_sweep(spec, _make_measure_fn(table))
    # minimize: effect = baseline - best = 0.5 >= 0.3 → pass
    assert report.primary_pass is True
    assert abs(report.primary_effect - 0.5) < 1e-9
    assert report.verdict == "STRONG_PASS"


def test_fail_on_det_violation():
    table = {
        ("baseline", 0): {"tokens_per_s": float("inf")},
        ("baseline", 1): {"tokens_per_s": 10.0},
        ("baseline", 2): {"tokens_per_s": 10.0},
        ("opt",      0): {"tokens_per_s": 15.0},
        ("opt",      1): {"tokens_per_s": 15.0},
        ("opt",      2): {"tokens_per_s": 15.0},
    }
    spec = SweepSpec(
        name="tune-fail",
        variants=[{"name": "baseline"}, {"name": "opt"}],
        primary_metric="tokens_per_s",
        primary_effect_floor=1.0,
        n_trials=3,
    )
    tuner = AutoTuner()
    report = tuner.run_sweep(spec, _make_measure_fn(table))
    assert report.verdict == "FAIL"
    assert report.det_violated is True


def test_holm_adjusted_monotone_and_capped():
    p_values = [0.01, 0.04, 0.2, 0.4]
    adj = _holm_adjusted(p_values)
    assert len(adj) == 4
    # All capped at 1.0.
    assert all(0.0 <= p <= 1.0 for p in adj)
    # Monotone in sorted order: smallest raw p gets smallest multiplier.
    order = sorted(range(len(p_values)), key=lambda k: p_values[k])
    adj_sorted = [adj[i] for i in order]
    assert all(adj_sorted[i] <= adj_sorted[i + 1] + 1e-12
               for i in range(len(adj_sorted) - 1))


def test_sign_test_p_all_correct():
    assert _sign_test_p([1, 2, 3], [0, 0, 0], higher_better=True) == 0.0
    assert _sign_test_p([0, 0, 0], [1, 2, 3], higher_better=True) == 1.0
    assert _sign_test_p([1, 2, 3], [0, 0, 0], higher_better=False) == 1.0


def test_propose_pending_then_approve():
    table = {
        ("baseline", 0): {"tokens_per_s": 10.0},
        ("baseline", 1): {"tokens_per_s": 10.0},
        ("baseline", 2): {"tokens_per_s": 10.0},
        ("opt",      0): {"tokens_per_s": 20.0},
        ("opt",      1): {"tokens_per_s": 20.0},
        ("opt",      2): {"tokens_per_s": 20.0},
    }
    spec = SweepSpec(
        name="tune-propose",
        variants=[{"name": "baseline"}, {"name": "opt"}],
        primary_metric="tokens_per_s",
        primary_effect_floor=1.0,
        n_trials=3,
    )
    tuner = AutoTuner()
    tuner.run_sweep(spec, _make_measure_fn(table))
    proposal = tuner.propose("tune-propose", cost={"latency_s": 0.5},
                             autonomy_mode="GUIDED")
    assert proposal["pending_approval"] is True
    assert proposal["approved"] is False
    assert proposal["applied"] is False
    assert proposal["variant"] == {"name": "opt"}
    assert proposal["verdict"] == "STRONG_PASS"
    assert proposal["cost"] == {"latency_s": 0.5}
    assert tuner.is_approved("tune-propose") is False

    assert tuner.approve("tune-propose") is True
    proposal = tuner._proposals["tune-propose"]
    assert proposal["pending_approval"] is False
    assert proposal["approved"] is True
    assert tuner.is_approved("tune-propose") is True


def test_propose_unknown_sweep_raises():
    tuner = AutoTuner()
    try:
        tuner.propose("no-such-sweep")
    except ValueError:
        pass
    else:
        raise AssertionError("propose on unknown sweep should raise ValueError")
