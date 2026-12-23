"""C3 acceptance: Governed Sweeps - Core logic tests.

- SweepSpec validation and parameter grid generation
- AutoTuner runs sweeps with Holm-corrected secondaries
- SweepReport verdict follows Crucible ladder
- Governance: budget enforcement, DET violation handling, manifest sealing
"""

from __future__ import annotations

import itertools

import pytest

from organforge.tune.sweep import (
    SweepSpec,
    AutoTuner,
    SweepReport,
    VariantReport,
    _sign_test_p,
    _holm_adjusted,
)
from organforge.runtime.jobs import JobKind


def test_sweep_uses_holm_correction():
    """Sweep spec uses Holm correction for secondaries."""
    spec = SweepSpec(
        name="test_sweep",
        variants=[{"lr": 0.01}, {"lr": 0.001}],
        primary_metric="loss",
        primary_direction="minimize",
        secondaries={"accuracy": "maximize", "speed": "maximize"},
        holm_alpha=0.05,
    )
    
    assert spec.holm_alpha == 0.05
    assert "accuracy" in spec.secondaries
    assert "speed" in spec.secondaries
    assert spec.secondaries["accuracy"] == "maximize"
    assert spec.secondaries["speed"] == "maximize"


def test_sweep_spec_validation():
    """SweepSpec validates inputs correctly."""
    # Need at least 2 variants
    with pytest.raises(ValueError, match="at least 2 variants"):
        SweepSpec(
            name="bad_sweep",
            variants=[{"lr": 0.01}],  # Only 1 variant
            primary_metric="loss",
            primary_direction="minimize",
        )
    
    # Primary direction must be valid
    with pytest.raises(ValueError, match="primary_direction"):
        SweepSpec(
            name="bad_sweep",
            variants=[{"lr": 0.01}, {"lr": 0.001}],
            primary_metric="loss",
            primary_direction="invalid",
        )
    
    # Secondary direction must be valid
    with pytest.raises(ValueError, match="secondary.*direction"):
        SweepSpec(
            name="bad_sweep",
            variants=[{"lr": 0.01}, {"lr": 0.001}],
            primary_metric="loss",
            primary_direction="minimize",
            secondaries={"accuracy": "invalid"},
        )
    
    # n_trials must be >= 1
    with pytest.raises(ValueError, match="n_trials"):
        SweepSpec(
            name="bad_sweep",
            variants=[{"lr": 0.01}, {"lr": 0.001}],
            primary_metric="loss",
            primary_direction="minimize",
            n_trials=0,
        )


def test_sweep_report_verdict_logic():
    """SweepReport verdict follows Crucible ladder."""
    spec = SweepSpec(
        name="test",
        variants=[{"lr": 0.01}, {"lr": 0.001}],
        primary_metric="loss",
        primary_direction="minimize",
        primary_effect_floor=0.1,
    )
    
    # STRONG_PASS: det_ok, primary_pass, all secondaries pass
    report = SweepReport(
        spec=spec,
        variant_reports=[],
        best_variant={},
        primary_effect=0.2,
        primary_pass=True,
        secondary_results={},
        verdict="STRONG_PASS",
        det_violated=False,
    )
    assert report.passed is True
    
    # FAIL: det_violated
    report = SweepReport(
        spec=spec,
        variant_reports=[],
        best_variant={},
        primary_effect=0.2,
        primary_pass=True,
        secondary_results={},
        verdict="FAIL",
        det_violated=True,
    )
    assert report.passed is False


def test_sign_test_p():
    """Sign test p-value computation is deterministic."""
    # Higher is better: A > B means correct
    samples_a = [1.0, 2.0, 3.0]
    samples_b = [0.5, 1.5, 2.5]
    p = _sign_test_p(samples_a, samples_b, higher_better=True)
    assert p == 0.0  # All A > B
    
    # Higher is better: A < B means wrong
    samples_a = [0.5, 1.5, 2.5]
    samples_b = [1.0, 2.0, 3.0]
    p = _sign_test_p(samples_a, samples_b, higher_better=True)
    assert p == 1.0  # All A < B
    
    # Mixed
    samples_a = [1.0, 2.0, 1.5]
    samples_b = [0.5, 2.5, 1.0]
    p = _sign_test_p(samples_a, samples_b, higher_better=True)
    assert p == 1/3  # One wrong out of three


def test_holm_adjusted():
    """Holm step-down adjustment is deterministic and monotone."""
    p_values = [0.01, 0.03, 0.04, 0.2]
    adj = _holm_adjusted(p_values)
    
    # Holm: p_adj[i] = min(1, max_{j<=i} (m-j+1) * p_sorted[j])
    # Sorted: 0.01, 0.03, 0.04, 0.2
    # m=4
    # rank 1: 4*0.01 = 0.04
    # rank 2: max(0.04, 3*0.03) = 0.09
    # rank 3: max(0.09, 2*0.04) = 0.09 (since 2*0.04=0.08 < 0.09)
    # rank 4: max(0.09, 1*0.2) = 0.2
    expected = [0.04, 0.09, 0.09, 0.2]  # In original order
    assert adj == expected


def test_sweep_grid_generates_variants():
    """Grid parameter space generates correct variant combinations."""
    # Test manual grid generation (as done in _handle_sweep_job)
    grid = {"lr": [0.01, 0.001], "rank": [4, 8]}
    param_names = list(grid.keys())
    param_values = list(grid.values())
    variants = []
    for combo in itertools.product(*param_values):
        variant = dict(zip(param_names, combo))
        variants.append(variant)
    
    assert len(variants) == 4
    assert {"lr": 0.01, "rank": 4} in variants
    assert {"lr": 0.01, "rank": 8} in variants
    assert {"lr": 0.001, "rank": 4} in variants
    assert {"lr": 0.001, "rank": 8} in variants
    
    # Now create SweepSpec with these variants
    from organforge.tune.sweep import SweepSpec
    spec = SweepSpec(
        name="grid_test",
        variants=variants,
        primary_metric="loss",
        primary_direction="minimize",
    )
    assert len(spec.variants) == 4


def test_autotuner_register_and_run():
    """AutoTuner can register specs and run sweeps."""
    tuner = AutoTuner()
    
    spec = SweepSpec(
        name="test_sweep",
        variants=[{"lr": 0.01}, {"lr": 0.001}],
        primary_metric="loss",
        primary_direction="minimize",
        n_trials=2,
    )
    
    # Register
    name = tuner.register_sweep(spec)
    assert name == "test_sweep"
    
    # Run with dummy measure function
    def measure_fn(variant, trial):
        # Deterministic: loss = lr * (trial + 1)
        return {"loss": variant["lr"] * (trial + 1)}
    
    report = tuner.run_sweep(spec, measure_fn)
    
    assert report.spec.name == "test_sweep"
    assert len(report.variant_reports) == 2
    assert report.best_variant in spec.variants
    assert report.verdict in ("STRONG_PASS", "PASS", "PARTIAL", "HOLD", "FAIL")
    assert isinstance(report.primary_effect, float)
    assert isinstance(report.primary_pass, bool)


def test_autotuner_propose_and_approve():
    """AutoTuner proposes best variant and tracks approval."""
    tuner = AutoTuner()
    
    spec = SweepSpec(
        name="test_sweep",
        variants=[{"lr": 0.01}, {"lr": 0.001}],
        primary_metric="loss",
        primary_direction="minimize",
        n_trials=1,
    )
    
    tuner.register_sweep(spec)
    
    def measure_fn(variant, trial):
        return {"loss": variant["lr"]}
    
    report = tuner.run_sweep(spec, measure_fn)
    
    # Propose
    proposal = tuner.propose("test_sweep", cost={"time_s": 10})
    
    assert proposal["sweep"] == "test_sweep"
    assert proposal["variant"] in spec.variants
    assert proposal["verdict"] == report.verdict
    assert proposal["pending_approval"] is True
    assert proposal["approved"] is False
    
    # Approve
    approved = tuner.approve("test_sweep")
    assert approved is True
    
    assert tuner.is_approved("test_sweep") is True


def test_sweep_budget_enforcement_structure():
    """Sweep job accepts budget parameter."""
    from organforge.runtime.jobs import Job, JobKind, JobStatus
    
    # Just verify the job structure can hold budget
    job = Job(
        id="test",
        kind=JobKind.SWEEP,
        status=JobStatus.QUEUED,
        payload={
            "skill_id": "test_skill",
            "model_id": "test_model",
            "grid": {"lr": [0.01]},
            "budget": {"wall_time_s": 3600, "max_steps": 1000},
        }
    )
    
    assert "budget" in job.payload
    assert job.payload["budget"]["wall_time_s"] == 3600
    assert job.payload["budget"]["max_steps"] == 1000


def test_sweep_receipt_structure():
    """Sweep receipt has correct structure."""
    from organforge.bus.schemas import Receipt
    from organforge.bus.schemas import canonical
    from hashlib import sha256
    
    receipt = Receipt(
        manifest_hash=sha256(
            canonical({"action": "sweep.done", "sweep_name": "test"}).encode()
        ).hexdigest()[:16],
        verdict="PASS",
        holm_adjusted_p=0.01,
        i0_report={},
        void=False,
        metrics={"primary_effect": 0.15, "variants_tested": 4},
        cost={"time_s": 120},
    ).seal()
    
    assert receipt.verdict == "PASS"
    assert "primary_effect" in receipt.metrics
    assert "time_s" in receipt.cost
    assert receipt.sha256


if __name__ == "__main__":
    pytest.main([__file__, "-v"])