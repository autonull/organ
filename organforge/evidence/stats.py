"""Shared statistics (TODO2 K1: `organforge/evidence/stats.py`).

Pure-stdlib statistical machinery shared by every evidence gate:
Holm step-down correction, Wilson score interval, Cohen's d effect size,
paired pre/post comparison. Deterministic given a seed — no model, no
network, no GPU, no third-party dependencies.

Extracted from the Crucible (crucible.py) so the same Holm/Wilson logic
is used by P1-5 repair evidence, P3 Crucible, P7 portability, and any
future gate.
"""

from __future__ import annotations

import math
from typing import Any


def holm_adjust(p_values: dict[str, float]) -> dict[str, float]:
    """Holm step-down adjustment.

    Returns {name: adjusted_p}. Strongly controls the family-wise error
    rate across secondary gates. Monotonic (adjusted p non-decreasing
    with rank).
    """
    n = len(p_values)
    if n == 0:
        return {}
    ordered = sorted(p_values.items(), key=lambda kv: kv[1])
    adjusted: dict[str, float] = {}
    for rank, (name, p) in enumerate(ordered, start=1):
        adj = p * (n - rank + 1)
        adjusted[name] = min(adj, 1.0)
    # Enforce monotonicity.
    max_so_far = 0.0
    for name, _ in ordered:
        max_so_far = max(max_so_far, adjusted[name])
        adjusted[name] = max_so_far
    return adjusted


def wilson_score(
    successes: int, trials: int, confidence: float = 0.95
) -> dict[str, float]:
    """Wilson score interval for a binomial proportion.

    Returns {center, lower, upper} — the Wilson interval for successes/trials
    at the given confidence. Never fabricates: returns zeros when trials=0.
    """
    if trials <= 0:
        return {"center": 0.0, "lower": 0.0, "upper": 0.0}
    p = successes / trials
    # z-score for confidence: 0.95 -> 1.96, 0.99 -> 2.576, 0.90 -> 1.645.
    z_table = {0.90: 1.645, 0.95: 1.96, 0.99: 2.576}
    z = z_table.get(confidence, 1.96)
    denom = 1 + z * z / trials
    center = (p + z * z / (2 * trials)) / denom
    half = (
        z
        * math.sqrt(p * (1 - p) / trials + z * z / (4 * trials * trials))
        / denom
    )
    return {
        "center": round(center, 6),
        "lower": round(max(0.0, center - half), 6),
        "upper": round(min(1.0, center + half), 6),
    }


def cohens_d(mean_a: float, mean_b: float, pooled_sd: float) -> float:
    """Cohen's d effect size = (mean_a − mean_b) / pooled_sd.

    Returns 0.0 when pooled_sd is 0 (no measurable spread).
    """
    if pooled_sd == 0:
        return 0.0
    return (mean_a - mean_b) / pooled_sd


def paired_stats(
    raw: list[float], repaired: list[float]
) -> dict[str, Any]:
    """Paired pre/post comparison of raw vs repaired scores.

    Assumes raw[i] and repaired[i] are paired by item. Returns:
      - n, mean_raw, mean_repaired, mean_lift (paired diff mean)
      - sd_diff (std of paired differences)
      - cohens_d (lift / sd_diff) — null when undefined (zero variance, zero lift)
      - wilson (pass-rate CI for repaired)
      - p_approx (sign-approximation two-sided p for paired diffs) — null when non-discriminating
      - discriminating: bool — True if evaluation has informative pairs
    """
    n = min(len(raw), len(repaired))
    if n == 0:
        return {
            "n": 0, "mean_raw": 0.0, "mean_repaired": 0.0,
            "mean_lift": 0.0, "sd_diff": 0.0, "cohens_d": None,
            "wilson": wilson_score(0, 0), "p_approx": None,
            "discriminating": False,
            "non_discriminating_reason": "no_pairs",
        }
    diffs = [repaired[i] - raw[i] for i in range(n)]
    mean_raw = sum(raw[:n]) / n
    mean_repaired = sum(repaired[:n]) / n
    mean_lift = sum(diffs) / n
    if n > 1:
        variance = sum((d - mean_lift) ** 2 for d in diffs) / (n - 1)
        sd_diff = math.sqrt(variance)
    else:
        sd_diff = 0.0
    
    # Check for non-discriminating conditions
    discriminating = True
    non_discriminating_reason = None
    
    if mean_raw == 0.0 and mean_repaired == 0.0:
        discriminating = False
        non_discriminating_reason = "both_arms_at_floor"
    elif mean_raw == 1.0 and mean_repaired == 1.0:
        discriminating = False
        non_discriminating_reason = "both_arms_at_ceiling"
    elif sd_diff == 0.0 and mean_lift == 0.0:
        discriminating = False
        non_discriminating_reason = "zero_variance_zero_lift"
    
    # Compute effect size — None when undefined (zero pooled SD with no lift)
    if sd_diff == 0.0:
        cohens_d_val = None
    else:
        cohens_d_val = cohens_d(mean_repaired, mean_raw, sd_diff)
    
    passes = sum(1 for r in repaired[:n] if r >= 0.5)
    wilson = wilson_score(passes, n)
    
    # Sign test approximation: count positive diffs.
    pos = sum(1 for d in diffs if d > 0)
    # Binomial tail (two-sided) under null p=0.5.
    # Only meaningful if discriminating; otherwise return None
    if discriminating:
        p_approx = _binom_tail_two_sided(pos, n)
    else:
        p_approx = None
    
    return {
        "n": n,
        "mean_raw": round(mean_raw, 6),
        "mean_repaired": round(mean_repaired, 6),
        "mean_lift": round(mean_lift, 6),
        "sd_diff": round(sd_diff, 6),
        "cohens_d": round(cohens_d_val, 6) if cohens_d_val is not None else None,
        "wilson": wilson,
        "p_approx": round(p_approx, 6) if p_approx is not None else None,
        "discriminating": discriminating,
        "non_discriminating_reason": non_discriminating_reason,
    }


def _binom_tail_two_sided(k: int, n: int) -> float:
    """Two-sided binomial p-value for k successes in n trials, p=0.5."""
    if n == 0:
        return 1.0
    # Probability of exactly k under p=0.5.
    def comb(n_, k_):
        if k_ < 0 or k_ > n_:
            return 0
        k_ = min(k_, n_ - k_)
        num = 1
        den = 1
        for i in range(1, k_ + 1):
            num *= n_ - k_ + i
            den *= i
        return num // den

    total = 2 ** n
    p_k = comb(n, k) / total
    # Two-sided: sum probabilities of outcomes as or more extreme than k.
    # Distance from expected n/2.
    dist_k = abs(k - n / 2)
    p_tail = 0.0
    for x in range(n + 1):
        if abs(x - n / 2) >= dist_k:
            p_tail += comb(n, x) / total
    return min(p_tail, 1.0)



def paired_binary_stats(
    base: list[bool],
    treatment: list[bool],
    alpha: float = 0.05,
) -> dict[str, Any]:
    """Exact paired binary analysis (McNemar-style) for gated experiments.

    Counts discordant pairs b = base wrong/treatment right and
    c = base right/treatment wrong. Exact two-sided McNemar p-value is the
    binomial two-sided tail over n = b + c discordant pairs at p=0.5.
    """
    n = min(len(base), len(treatment))
    if n == 0:
        return {
            "n": 0,
            "discordant_base_wrong_treatment_right": 0,
            "discordant_base_right_treatment_wrong": 0,
            "net_corrected_items": 0,
            "base_accuracy": 0.0,
            "treatment_accuracy": 0.0,
            "accuracy_diff": 0.0,
            "mcnemar_exact_p": 1.0,
            "alpha": alpha,
            "significant": False,
        }
    b = sum(1 for i in range(n) if not base[i] and treatment[i])
    c = sum(1 for i in range(n) if base[i] and not treatment[i])
    n_disc = b + c
    bacc = sum(bool(x) for x in base[:n]) / n
    tacc = sum(bool(x) for x in treatment[:n]) / n
    p = _binom_tail_two_sided_binary(b, n_disc)
    return {
        "n": n,
        "discordant_base_wrong_treatment_right": b,
        "discordant_base_right_treatment_wrong": c,
        "net_corrected_items": b - c,
        "base_accuracy": round(bacc, 6),
        "treatment_accuracy": round(tacc, 6),
        "accuracy_diff": round(tacc - bacc, 6),
        "mcnemar_exact_p": round(p, 6),
        "alpha": alpha,
        "significant": bool(p < alpha and b > c),
    }


def _binom_tail_two_sided_binary(k: int, n: int) -> float:
    """Exact two-sided binomial p-value for k/n at p=0.5 (n=discordant pairs)."""
    if n == 0:
        return 1.0
    dist = abs(k - n / 2)
    total = 2 ** n
    tail = 0
    for x in range(n + 1):
        if abs(x - n / 2) >= dist:
            # integer binomial coefficient
            kk = min(x, n - x)
            num = 1
            den = 1
            for i in range(1, kk + 1):
                num *= n - kk + i
                den *= i
            tail += num // den
    return min(1.0, tail / total)

def effect_floor_ok(effect: float | None, floor: float) -> bool:
    """True when effect meets or exceeds the floor (or floor is None)."""
    if floor is None:
        return True
    if effect is None:
        return False
    return effect >= floor


__all__ = [
    "holm_adjust",
    "wilson_score",
    "cohens_d",
    "paired_stats",
    "paired_binary_stats",
    "effect_floor_ok",
]
