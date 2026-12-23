"""Law-18 two-stage router gate (README §6.1; TODO M2-2).

Per request, the router computes `s* = argmax P(slot | h_last)` and fires the
organ only if `p* >= p_min` **and** `cos(h_last, μ_s*) >= τ_s*`; otherwise it
falls to QUIET_HOST (slot 0). Ambiguous input below thresholds => bit-identical
base (I2).

Zero third-party dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass, field


def cosine_similarity(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    """Cosine similarity between two vectors (0.0 if either is zero-length)."""
    if len(a) != len(b) or len(a) == 0:
        return 0.0
    dot = sum(x * y for x, y in zip(a, b))
    na = sum(x * x for x in a) ** 0.5
    nb = sum(y * y for y in b) ** 0.5
    if na == 0.0 or nb == 0.0:
        return 0.0
    return dot / (na * nb)


@dataclass
class Law18Gate:
    """Two-stage gate: score threshold + cosine-prototype threshold.

    `taus` maps slot_id -> cosine threshold; `mus` maps slot_id -> prototype
    hidden-state vector for that slot. `p_min` is the minimum router score.
    """

    p_min: float
    taus: dict[int, float] = field(default_factory=dict)
    mus: dict[int, tuple[float, ...]] = field(default_factory=dict)

    def tau(self, slot_id: int) -> float:
        return self.taus.get(slot_id, 1.0)  # default: never fire

    def mu(self, slot_id: int) -> tuple[float, ...]:
        return self.mus.get(slot_id, ())

    def decide(
        self,
        hidden_state: tuple[float, ...],
        slot_scores: dict[int, float],
    ) -> tuple[int, bool]:
        """Return `(slot_id, fire)`.

        `s* = argmax P(slot | h_last)`. Fire iff `p* >= p_min` and
        `cos(h_last, μ_s*) >= τ_s*`. Otherwise returns `(0, False)` =
        QUIET_HOST.
        """
        if not slot_scores:
            return (0, False)

        # s* = argmax P(slot | h_last)
        s_star = max(slot_scores, key=slot_scores.get)
        p_star = slot_scores[s_star]

        # Stage 1: score threshold
        if p_star < self.p_min:
            return (0, False)

        # Stage 2: cosine-prototype threshold
        mu_s = self.mu(s_star)
        if not mu_s:
            return (0, False)
        sim = cosine_similarity(hidden_state, mu_s)
        if sim < self.tau(s_star):
            return (0, False)

        return (s_star, True)
