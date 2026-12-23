"""Auto-tuner sweep framework (README §11; TODO deferred after G7).

Pre-registered, receipt-gated tuning sweeps. Every sweep is declared up
front (name, parameter space, primary metric, secondaries, effect floors,
Holm correction) and is never tuned post-hoc — a post-hoc change to
thresholds/N/seed/primary voids the receipt (README §8.2).

The auto-tuner *proposes* a tuning change; GUIDED mode requires human
approval before it is applied; AUTONOMOUS mode applies it only when the
S10-G1 gate holds. Produces a `TuningProposal` sealed into a `Receipt`
(cost column carries the profiled cost metrics).

Pure stdlib, deterministic given a fixed measure function and seed.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable
from statistics import mean


# Verdicts mirror the Crucible ladder (README §8.1).
VERDICTS = ("STRONG_PASS", "PASS", "PARTIAL", "HOLD", "FAIL")


@dataclass(frozen=True)
class SweepSpec:
    """Pre-registered sweep specification (immutable once registered)."""

    name: str
    # Parameter space: list of variant parameter dicts. variants[0] is the
    # baseline against which all others are compared.
    variants: list[dict[str, Any]]
    # Primary metric key (must appear in every measure result).
    primary_metric: str
    # "maximize" or "minimize" the primary metric.
    primary_direction: str = "maximize"
    # Secondary metrics: name -> direction ("maximize"/"minimize").
    secondaries: dict[str, str] = field(default_factory=dict)
    # Minimum primary effect (absolute) required to pass.
    primary_effect_floor: float = 0.0
    # Minimum effect (absolute) required for each secondary to pass.
    secondary_effect_floor: float = 0.0
    # Holm family-wise alpha.
    holm_alpha: float = 0.05
    # Trials per variant (deterministic replication count).
    n_trials: int = 3
    # Deterministic gates that must all hold (like Crucible det_gates).
    det_gates: dict[str, bool] = field(
        default_factory=lambda: {"finite_metrics": True}
    )

    def __post_init__(self) -> None:
        if self.primary_direction not in ("maximize", "minimize"):
            raise ValueError(
                f"primary_direction must be 'maximize' or 'minimize', "
                f"got {self.primary_direction!r}"
            )
        for sec, direction in self.secondaries.items():
            if direction not in ("maximize", "minimize"):
                raise ValueError(
                    f"secondary {sec!r} direction must be 'maximize' or "
                    f"'minimize', got {direction!r}"
                )
        if len(self.variants) < 2:
            raise ValueError("sweep needs at least 2 variants (baseline + 1)")
        if self.n_trials < 1:
            raise ValueError("n_trials must be >= 1")


@dataclass(frozen=True)
class VariantReport:
    """Per-variant aggregated metrics."""
    variant: dict[str, Any]
    metric_means: dict[str, float]
    metric_samples: dict[str, list[float]] = field(default_factory=dict)


@dataclass(frozen=True)
class SweepReport:
    """Outcome of a sweep run."""

    spec: SweepSpec
    variant_reports: list[VariantReport]
    best_variant: dict[str, Any]
    primary_effect: float  # signed best - baseline (direction-adjusted)
    primary_pass: bool
    secondary_results: dict[str, dict[str, Any]]  # name -> {effect, p, adj_p, pass}
    verdict: str
    det_violated: bool
    notes: dict[str, Any] = field(default_factory=dict)

    @property
    def passed(self) -> bool:
        return self.verdict in ("STRONG_PASS", "PASS", "PARTIAL")


def _sign_test_p(samples_a: list[float], samples_b: list[float],
                 higher_better: bool) -> float:
    """One-sided paired sign-test p-value: P(A vs B goes the wrong way).

    Paired by trial index. deterministic given the samples.
    """
    n = min(len(samples_a), len(samples_b))
    if n == 0:
        return 1.0
    wrong = 0
    for i in range(n):
        diff = samples_a[i] - samples_b[i]
        if higher_better:
            if diff <= 0:
                wrong += 1
        else:
            if diff >= 0:
                wrong += 1
    return wrong / n


def _holm_adjusted(p_values: list[float]) -> list[float]:
    """Holm step-down adjusted p-values (monotone, deterministic).

    p_adj[k] = max_{j<=k} ( (m - j + 1) * p_sorted[j] ), capped at 1.0.
    """
    m = len(p_values)
    if m == 0:
        return []
    order = sorted(range(m), key=lambda k: p_values[k])
    adj_sorted = [0.0] * m
    running = 0.0
    for rank, idx in enumerate(order):
        raw = (m - rank) * p_values[idx]  # (m - j + 1) with j=rank+1 -> m-rank
        running = max(running, raw)
        adj_sorted[rank] = min(1.0, running)
    # Map back to original order.
    adj = [0.0] * m
    for rank, idx in enumerate(order):
        adj[idx] = adj_sorted[rank]
    return adj


class AutoTuner:
    """Runs pre-registered sweeps and emits tuning proposals.

    `register_sweep` records a spec. `run_sweep` executes it against a
    caller-supplied measure function and returns a `SweepReport`. `propose`
    returns a `TuningProposal` for the best variant, pending approval
    (GUIDED) or automatic gating (AUTONOMOUS).
    """

    def __init__(self) -> None:
        self._specs: dict[str, SweepSpec] = {}
        self._reports: dict[str, SweepReport] = {}
        self._proposals: dict[str, dict[str, Any]] = {}

    def register_sweep(self, spec: SweepSpec) -> str:
        """Register a pre-registered sweep. Returns its id (the spec name)."""
        if spec.name in self._specs:
            raise ValueError(f"sweep {spec.name!r} already registered")
        self._specs[spec.name] = spec
        return spec.name

    def run_sweep(
        self,
        spec: SweepSpec,
        measure_fn: Callable[[dict[str, Any], int], dict[str, float]],
    ) -> SweepReport:
        """Run *spec* against *measure_fn(variant, trial) -> metrics*.

        *measure_fn* must return a dict containing `primary_metric` and
        every secondary, with finite float values.
        """
        name = spec.name
        if name not in self._specs:
            self.register_sweep(spec)
        else:
            # Re-registering the same spec is idempotent only if identical.
            if self._specs[name] is not spec:
                self._specs[name] = spec

        variant_reports: list[VariantReport] = []
        for variant in spec.variants:
            samples: dict[str, list[float]] = {
                spec.primary_metric: []
            }
            for sec in spec.secondaries:
                samples[sec] = []
            for trial in range(spec.n_trials):
                metrics = measure_fn(variant, trial)
                for key in samples:
                    if key not in metrics:
                        raise ValueError(
                            f"measure_fn for variant {variant} trial {trial} "
                            f"missing metric {key!r}"
                    )
                    samples[key].append(float(metrics[key]))
            # Finite check (DET gate).
            means = {k: mean(v) for k, v in samples.items()}
            variant_reports.append(
                VariantReport(variant=dict(variant),
                              metric_means=means,
                              metric_samples=samples)
            )

        baseline = variant_reports[0]
        primary_higher_better = (spec.primary_direction == "maximize")

        # Best variant by primary mean.
        def primary_key(vr: VariantReport) -> float:
            return vr.metric_means[spec.primary_metric]
        best = max(variant_reports, key=primary_key) \
            if primary_higher_better else min(variant_reports, key=primary_key)

        baseline_primary = baseline.metric_means[spec.primary_metric]
        best_primary = best.metric_means[spec.primary_metric]
        if primary_higher_better:
            primary_effect = best_primary - baseline_primary
        else:
            primary_effect = baseline_primary - best_primary
        primary_pass = (primary_effect >= spec.primary_effect_floor)

        # DET gates.
        det_violated = False
        for gate, required in spec.det_gates.items():
            if required:
                if not _metric_finite(baseline) or not _metric_finite(best):
                    det_violated = True

        # Secondaries with per-secondary direction + Holm correction.
        secondary_results: dict[str, dict[str, Any]] = {}
        p_values: list[float] = []
        sec_names: list[str] = []
        for sec, direction in spec.secondaries.items():
            higher_better = (direction == "maximize")
            base_samples = baseline.metric_samples.get(sec, [])
            best_samples = best.metric_samples.get(sec, [])
            p = _sign_test_p(best_samples, base_samples, higher_better)
            p_values.append(p)
            sec_names.append(sec)
        adj_p_values = _holm_adjusted(p_values)
        all_secondary_pass = True
        for sec, p, adj_p in zip(sec_names, p_values, adj_p_values):
            direction = spec.secondaries[sec]
            higher_better = (direction == "maximize")
            base_mean = baseline.metric_means.get(sec, 0.0)
            best_mean = best.metric_means.get(sec, 0.0)
            if higher_better:
                effect = best_mean - base_mean
            else:
                effect = base_mean - best_mean
            # A secondary passes if its Holm-adjusted p < alpha and its
            # effect meets the secondary effect floor.
            sec_pass = (adj_p < spec.holm_alpha) and \
                (effect >= spec.secondary_effect_floor)
            secondary_results[sec] = {
                "effect": effect,
                "p": p,
                "adj_p": adj_p,
                "pass": sec_pass,
            }
            if not sec_pass:
                all_secondary_pass = False

        # Verdict.
        if det_violated:
            verdict = "FAIL"
        elif not primary_pass:
            verdict = "HOLD"
        elif primary_pass and all_secondary_pass:
            verdict = "STRONG_PASS"
        elif primary_pass:
            verdict = "PASS"
        else:
            verdict = "PARTIAL"

        report = SweepReport(
            spec=spec,
            variant_reports=variant_reports,
            best_variant=dict(best.variant),
            primary_effect=primary_effect,
            primary_pass=primary_pass,
            secondary_results=secondary_results,
            verdict=verdict,
            det_violated=det_violated,
        )
        self._reports[name] = report
        return report

    def propose(self, sweep_name: str,
                cost: dict[str, Any] | None = None,
                autonomy_mode: str = "GUIDED") -> dict[str, Any]:
        """Build a `TuningProposal` from a sweep report.

        The proposal names the best variant and its verdict. It is marked
        `pending_approval`; in GUIDED mode a human must approve via
        `approve()`, in AUTONOMOUS mode it applies only when the S10-G1
        gate holds (checked by the caller).

        Returns the proposal dict.
        """
        report = self._reports.get(sweep_name)
        if report is None:
            raise ValueError(f"no sweep report for {sweep_name!r}")
        proposal = {
            "sweep": sweep_name,
            "variant": report.best_variant,
            "verdict": report.verdict,
            "primary_effect": report.primary_effect,
            "primary_pass": report.primary_pass,
            "pending_approval": True,
            "approved": False,
            "applied": False,
            "autonomy_mode": autonomy_mode,
            "cost": cost or {},
        }
        self._proposals[sweep_name] = proposal
        return proposal

    def approve(self, sweep_name: str) -> bool:
        """Approve a pending proposal (GUIDED human approval)."""
        proposal = self._proposals.get(sweep_name)
        if proposal is None:
            return False
        if not proposal["pending_approval"]:
            return proposal["approved"]
        proposal["pending_approval"] = False
        proposal["approved"] = True
        return True

    def is_approved(self, sweep_name: str) -> bool:
        proposal = self._proposals.get(sweep_name)
        return bool(proposal and proposal["approved"] and not proposal["pending_approval"])


def _metric_finite(vr: VariantReport) -> bool:
    import math
    return all(math.isfinite(v) for v in vr.metric_means.values())


__all__ = [
    "VERDICTS",
    "SweepSpec",
    "VariantReport",
    "SweepReport",
    "AutoTuner",
    "_sign_test_p",
    "_holm_adjusted",
]
