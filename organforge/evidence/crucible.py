"""Crucible verdict ladder + statistical machinery (README §8.1–8.3; TODO M5-1).

Runs a skill through the Crucible: primary gate + Holm-corrected secondaries +
two mandatory shams + nulls + effect floors + min-N rule. Produces a verdict:

- STRONG_PASS: all DET + primary p < 0.01 + effect ≥ floor
- PASS: p < 0.05 + effect ≥ floor
- PARTIAL: primary met, secondary missed
- HOLD: honest null (valid, but not passing)
- FAIL: any DET violated

Pure stdlib, deterministic given a seed — no model, no network, no GPU.

All thresholds, N, seeds, and the primary gate are pre-registered; a
post-hoc change sets `receipt.void = true`.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class CrucibleSpec:
    """Pre-registered Crucible specification (immutable once registered)."""

    # One ★primary gate per spec.
    primary_gate: str
    # PASS requires p < primary_p_threshold (default 0.05) + effect ≥ floor.
    # STRONG_PASS additionally requires p < 0.01.
    primary_p_threshold: float = 0.05
    primary_effect_floor: float = 0.20

    # Secondaries (Holm-corrected).
    secondaries: dict[str, dict[str, Any]] = field(default_factory=dict)
    # e.g. {"false_fire": {"p_threshold": 0.05, "effect_floor": 0.0},
    #       "route_steal": {"p_threshold": 0.05, "effect_floor": 0.0}}

    # Mandatory shams (README §8.2).
    sham_chance: float = 0.5          # chance level for sham tasks
    sham_tolerance: float = 0.10      # sham ≤ chance + 0.10
    organ_minus_sham_min: float = 0.30  # organ − sham ≥ 0.30

    # Nulls.
    nulls: list[str] = field(default_factory=lambda: ["shuffled", "haar"])

    # Sample size / seeds / correction.
    N: int = 96
    seeds: list[int] = field(default_factory=lambda: [7])
    correction: str = "holm"

    # Min-N rule: E[fixes] ≥ 2 × threshold.
    min_n_threshold: float | None = None
    expected_fixes: float | None = None

    # DET (deterministic) gates that must all hold (README I2: recall ≥ 0.90,
    # neutral KL ≤ ε target 0).
    det_gates: dict[str, bool] = field(
        default_factory=lambda: {"recall_ge_090": True, "neutral_kl": True}
    )


@dataclass
class CrucibleResult:
    """Outcome of a Crucible run."""

    verdict: str  # STRONG_PASS | PASS | PARTIAL | HOLD | FAIL
    primary_p: float | None
    primary_effect: float | None
    primary_met: bool
    secondaries: dict[str, dict[str, Any]] = field(default_factory=dict)
    sham_pass: bool = False
    sham_margin: float | None = None  # organ − sham
    sham_abs: float | None = None     # sham absolute
    det_ok: bool = True
    min_n_ok: bool = True
    void: bool = False
    reason: str | None = None

    @property
    def passed(self) -> bool:
        return self.verdict in ("STRONG_PASS", "PASS", "PARTIAL")


def _holm_adjust(p_values: dict[str, float]) -> dict[str, float]:
    """Holm step-down adjustment. Returns {name: adjusted_p}."""
    n = len(p_values)
    if n == 0:
        return {}
    # Sort by p ascending.
    ordered = sorted(p_values.items(), key=lambda kv: kv[1])
    adjusted: dict[str, float] = {}
    for rank, (name, p) in enumerate(ordered, start=1):
        adj = p * (n - rank + 1)
        adjusted[name] = min(adj, 1.0)
    # Enforce monotonicity (adjusted p non-decreasing with rank).
    max_so_far = 0.0
    for name, _ in ordered:
        max_so_far = max(max_so_far, adjusted[name])
        adjusted[name] = max_so_far
    return adjusted


class Crucible:
    """Deterministic Crucible verdict engine."""

    def __init__(self, spec: CrucibleSpec) -> None:
        self.spec = spec

    def run(
        self,
        *,
        primary_p: float | None,
        primary_effect: float | None,
        secondary_results: dict[str, dict[str, Any]] | None = None,
        sham_organ: float | None = None,
        sham_sham: float | None = None,
        det_results: dict[str, bool] | None = None,
        post_hoc_changed: bool = False,
    ) -> CrucibleResult:
        """Compute a verdict from pre-registered spec + measured results.

        All inputs are numbers (no model access) so the Crucible is fully
        deterministic and reproducible.
        """
        spec = self.spec
        secondaries = secondary_results or {}
        det_results = det_results or {}
        secondary_results = secondaries or {}

        # ---- DET gates (all must hold; any violation ⇒ FAIL) ----
        det_ok = True
        det_failures: list[str] = []
        for name, ok in spec.det_gates.items():
            actual = det_results.get(name, ok)
            if not actual:
                det_ok = False
                det_failures.append(name)
        for name in det_failures:
            pass

        # ---- Min-N rule ----
        min_n_ok = True
        if spec.min_n_threshold is not None and spec.expected_fixes is not None:
            min_n_ok = spec.expected_fixes >= 2 * spec.min_n_threshold

        # ---- Primary gate ----
        primary_met = False
        if primary_p is not None and primary_effect is not None:
            primary_met = (
                primary_p < spec.primary_p_threshold
                and primary_effect >= spec.primary_effect_floor
            )

        # ---- Holm-corrected secondaries ----
        sec_p_values = {
            name: r.get("p", 1.0) for name, r in secondary_results.items()
            if "p" in r
        }
        holm_adjusted = _holm_adjust(sec_p_values)
        secondaries_out: dict[str, dict[str, Any]] = {}
        all_secondaries_met = True
        for name, res in secondary_results.items():
            p = res.get("p")
            effect = res.get("effect")
            floor = res.get("effect_floor", 0.0)
            p_threshold = res.get("p_threshold", 0.05)
            adj_p = holm_adjusted.get(name, p)
            met = (p is not None and effect is not None
                   and adj_p < p_threshold and effect >= floor)
            secondaries_out[name] = {
                "p": p, "holm_adjusted_p": adj_p, "effect": effect,
                "effect_floor": floor, "met": met,
            }
            if not met:
                all_secondaries_met = False

        # ---- Mandatory shams ----
        sham_pass = False
        sham_margin = None
        sham_abs = None
        if sham_organ is not None and sham_sham is not None:
            sham_abs = sham_sham
            sham_margin = sham_organ - sham_sham
            sham_pass = (
                sham_sham <= spec.sham_chance + spec.sham_tolerance
                and sham_margin >= spec.organ_minus_sham_min
            )

        # ---- Post-hoc change ⇒ void ----
        void = bool(post_hoc_changed)

        # ---- Verdict ladder ----
        if not det_ok:
            verdict = "FAIL"
            reason = f"DET gate(s) violated: {', '.join(det_failures)}"
        elif not min_n_ok:
            verdict = "HOLD"
            reason = "min-N rule not satisfied (E[fixes] < 2 × threshold)"
        elif void:
            verdict = "HOLD"
            reason = "post-hoc change to thresholds/N/seed/primary ⇒ receipt void"
        elif primary_met and sham_pass and all_secondaries_met:
            if primary_p is not None and primary_p < 0.01:
                verdict = "STRONG_PASS"
                reason = "all DET + primary p<0.01 + effect ≥ floor + shams + secondaries"
            else:
                verdict = "PASS"
                reason = "primary p<0.05 + effect ≥ floor + shams + secondaries"
        elif primary_met and sham_pass and not all_secondaries_met:
            verdict = "PARTIAL"
            reason = "primary met, one or more secondaries missed"
        else:
            verdict = "HOLD"
            reason = "honest null: primary not met or shams not satisfied"

        return CrucibleResult(
            verdict=verdict,
            primary_p=primary_p,
            primary_effect=primary_effect,
            primary_met=primary_met,
            secondaries=secondaries_out,
            sham_pass=sham_pass,
            sham_margin=sham_margin,
            sham_abs=sham_abs,
            det_ok=det_ok,
            min_n_ok=min_n_ok,
            void=void,
            reason=reason,
        )


__all__ = ["Crucible", "CrucibleResult", "CrucibleSpec"]
