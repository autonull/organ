"""Simultaneous multi-organ composition (README §6.3; TODO deferred after G7).

`experimental.composition`: summing multiple organ deltas requires a
pairwise interference matrix, KL-under-composition, dose-response, and a
pre-registered `S-comp` spec. May HOLD. Not enabled by default.

This module evaluates whether simultaneously activating multiple organs
(summing their deltas) is safe. It is purely an analysis/gate — it does not
change the conservative default (at most one organ fires per request).

Model (deterministic, injected callables):

  - Each organ has a scalar delta magnitude per core state.
  - Simultaneous composition = summing the delta magnitudes.
  - P = output(combined delta)              — output when organs fire together
  - Q = mixture of output(individual delta) — output expected if independent
  - KL-under-composition = KL(P || Q)       — should be ~0 for safe composition
  - Pairwise interference = KL for each organ pair

All inputs are injected callables, so the gate is deterministic and
testable without real models or a GPU. Gate decisions are guarded behind the
`experimental.composition` flag (default `False`).

Pure stdlib.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from itertools import combinations
from math import exp, log
from typing import Any, Callable

from organforge.experimental import is_enabled


# ---------------------------------------------------------------------------
# Pre-registered S-comp spec
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class SCompSpec:
    """Pre-registered simultaneous-composition specification (README §6.3).

    Immutable once registered. A composition is considered safe only if all
    of the following hold:

      - pairwise KL-under-composition ≤ pairwise_interference_max for every pair
      - aggregate KL-under-composition ≤ kl_under_composition_max
      - dose-response per-organ effect does not collapse below
        dose_response_floor as organs are added
      - all DET gates hold
    """

    name: str
    max_organs: int = 2                    # max simultaneously active organs
    pairwise_interference_max: float = 0.05
    kl_under_composition_max: float = 0.01
    dose_response_floor: float = 0.0       # min per-organ effect when summed
    neutral_kl_max: float = 0.0            # KL on neutral paths ≤ ε
    det_gates: dict[str, bool] = field(
        default_factory=lambda: {"false_fire_zero": True}
    )


# ---------------------------------------------------------------------------
# Analysis results
# ---------------------------------------------------------------------------


@dataclass
class InterferenceMeasure:
    """Pairwise interference between two organs."""

    organ_a: str
    organ_b: str
    interference: float          # KL between combined and independent output
    kl_combined_vs_individual: float  # same value, kept for clarity


@dataclass
class CompositionReport:
    """Outcome of evaluating simultaneous-composition safety."""

    spec: SCompSpec
    pairwise: dict[tuple[str, str], InterferenceMeasure]
    max_pairwise_interference: float
    kl_under_composition: float
    dose_response: list[tuple[int, float]]   # (n_organs, mean effect)
    neutral_kl: float
    safe: bool
    reasons: list[str] = field(default_factory=list)

    @property
    def rejected(self) -> bool:
        return not self.safe


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _kl_divergence(p: list[float], q: list[float]) -> float:
    """Discrete KL divergence KL(P||Q) over probability distributions.

    Returns 0.0 if either distribution is empty or degenerate. Zeros in q
    are clipped to avoid log(0).
    """
    if not p or not q or len(p) != len(q):
        return 0.0
    total = 0.0
    for pi, qi in zip(p, q):
        if pi <= 0.0:
            continue
        qi = max(qi, 1e-12)
        pi = max(pi, 1e-12)
        total += pi * log(pi / qi)
    return total


def _softmax(values: list[float]) -> list[float]:
    if not values:
        return []
    m = max(values)
    exps = [exp(v - m) for v in values]
    s = sum(exps)
    if s <= 0.0:
        n = len(values)
        return [1.0 / n] * n
    return [e / s for e in exps]


def _mixture(dists: list[list[float]]) -> list[float]:
    """Uniform mixture of distributions (same length)."""
    if not dists:
        return []
    n = len(dists[0])
    mixed = [0.0] * n
    for d in dists:
        for i, v in enumerate(d):
            mixed[i] += v
    k = len(dists)
    return [v / k for v in mixed] if k else mixed


# ---------------------------------------------------------------------------
# Composition gate
# ---------------------------------------------------------------------------


class CompositionGate:
    """Evaluates whether simultaneous multi-organ composition is safe.

    Injected callables (all deterministic):

      - delta(organ_id, state) -> float: scalar effect of one organ on a
        core state.
      - output(delta_sum) -> list[float]: output distribution given a summed
        delta magnitude.
      - states() -> list[Any]: core states to evaluate over.

    The gate is a no-op (reports unsafe) unless `experimental.composition`
    is enabled.
    """

    def __init__(
        self,
        spec: SCompSpec,
        delta: Callable[[str, Any], float],
        output: Callable[[float], list[float]],
        states: list[Any],
    ) -> None:
        self.spec = spec
        self._delta = delta
        self._output = output
        self._states = states

    def _organ_delta(self, organ_id: str) -> float:
        """Aggregate scalar delta for an organ across all states."""
        if not self._states:
            return 0.0
        return sum(self._delta(organ_id, s) for s in self._states) / len(
            self._states
        )

    def evaluate(self, organ_ids: list[str]) -> CompositionReport:
        """Evaluate simultaneous composition of *organ_ids*.

        Returns a CompositionReport. If `experimental.composition` is not
        enabled, reports unsafe with a reason.
        """
        spec = self.spec
        reasons: list[str] = []

        # ---- Feature flag gate ----
        if not is_enabled("experimental.composition"):
            return CompositionReport(
                spec=spec,
                pairwise={},
                max_pairwise_interference=0.0,
                kl_under_composition=0.0,
                dose_response=[],
                neutral_kl=0.0,
                safe=False,
                reasons=[
                    "experimental.composition flag is disabled; "
                    "simultaneous composition is not permitted",
                ],
            )

        if len(organ_ids) < 2:
            return CompositionReport(
                spec=spec,
                pairwise={},
                max_pairwise_interference=0.0,
                kl_under_composition=0.0,
                dose_response=[(len(organ_ids), 0.0)],
                neutral_kl=0.0,
                safe=True,
                reasons=["composition requires >= 2 organs; trivially safe"],
            )
        if len(organ_ids) > spec.max_organs:
            reasons.append(
                f"requested {len(organ_ids)} organs > max_organs "
                f"{spec.max_organs}"
            )

        # Scalar delta per organ (aggregated over states).
        organ_delta: dict[str, float] = {
            oid: self._organ_delta(oid) for oid in organ_ids
        }

        # ---- Pairwise interference matrix ----
        pairwise: dict[tuple[str, str], InterferenceMeasure] = {}
        max_interference = 0.0
        max_kl = 0.0
        for a, b in combinations(organ_ids, 2):
            da, db = organ_delta[a], organ_delta[b]
            combined = da + db

            # P: output when both organs fire together (summed delta).
            p = self._output(combined) if self._states else []
            # Q: mixture of individual outputs (independent expectation).
            q = _mixture(
                [self._output(da) if self._states else [],
                 self._output(db) if self._states else []]
            )

            kl = _kl_divergence(p, q)
            # Interference = KL between combined and independent output.
            interference = kl

            pairwise[(a, b)] = InterferenceMeasure(
                organ_a=a,
                organ_b=b,
                interference=interference,
                kl_combined_vs_individual=kl,
            )
            max_interference = max(max_interference, interference)
            max_kl = max(max_kl, kl)

        # ---- KL-under-composition (aggregate, all organs together) ----
        combined_all = sum(organ_delta.values())
        p_all = self._output(combined_all) if self._states else []
        q_all = _mixture(
            [self._output(organ_delta[oid]) if self._states else []
             for oid in organ_ids]
        )
        kl_under_composition = _kl_divergence(p_all, q_all)
        max_kl = max(max_kl, kl_under_composition)

        # ---- Dose-response: effect with 1..n organs ----
        dose_response: list[tuple[int, float]] = []
        for n in range(1, len(organ_ids) + 1):
            subset = organ_ids[:n]
            n_effect = sum(organ_delta[oid] for oid in subset)
            dose_response.append((n, n_effect))

        # mean per-organ effect at max dose (should not collapse)
        per_organ_effect = (
            dose_response[-1][1] / len(organ_ids) if dose_response else 0.0
        )
        dose_ok = per_organ_effect >= spec.dose_response_floor
        if not dose_ok:
            reasons.append(
                f"dose-response per-organ effect {per_organ_effect:.4f} < "
                f"floor {spec.dose_response_floor}"
            )

        # ---- DET gates ----
        det_ok = True
        for gate, required in spec.det_gates.items():
            if required and not _det_gate_holds(gate, pairwise, max_kl):
                det_ok = False
                reasons.append(f"DET gate {gate} violated")

        # ---- Verdict ----
        interference_ok = max_interference <= spec.pairwise_interference_max + 1e-9
        kl_ok = kl_under_composition <= spec.kl_under_composition_max + 1e-9

        if not interference_ok:
            reasons.append(
                f"max pairwise interference {max_interference:.4f} > max "
                f"{spec.pairwise_interference_max}"
            )
        if not kl_ok:
            reasons.append(
                f"KL-under-composition {kl_under_composition:.6f} > max "
                f"{spec.kl_under_composition_max}"
            )

        safe = (
            interference_ok
            and kl_ok
            and dose_ok
            and det_ok
            and len(organ_ids) <= spec.max_organs
        )

        return CompositionReport(
            spec=spec,
            pairwise=pairwise,
            max_pairwise_interference=max_interference,
            kl_under_composition=kl_under_composition,
            dose_response=dose_response,
            neutral_kl=0.0,
            safe=safe,
            reasons=reasons,
        )


def _det_gate_holds(
    gate: str,
    pairwise: dict[tuple[str, str], InterferenceMeasure],
    max_kl: float,
) -> bool:
    if gate == "false_fire_zero":
        # Proxy: extreme pairwise interference would indicate false-fire risk.
        return all(m.interference <= 1.0 for m in pairwise.values())
    return True


__all__ = [
    "SCompSpec",
    "InterferenceMeasure",
    "CompositionReport",
    "CompositionGate",
    "_kl_divergence",
    "_softmax",
    "_mixture",
]
