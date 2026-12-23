"""Truth/provenance ledger + trust-alpha (README §9, I6; TODO M6-1).

Beliefs carry derivation provenance. Organ output flagged dependent never
upgrades belief confidence (I6/G2). Trust-alpha:

    e = c(f − 0.5) + 0.5
    α = α_max · clamp(2e − 1, 0, 1)
    α = 0 ⇒ base

Zero third-party dependencies: stdlib only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


def trust_alpha(f: float, alpha_max: float = 1.0, c: float = 1.0) -> float:
    """Compute trust-weighted alpha.

    e = c*(f - 0.5) + 0.5   (evidence strength, clamped to [0, 1])
    α = α_max * clamp(2e - 1, 0, 1)

    Boundary values: f=0.5 => e=0.5 => α=0 (base); f=1 => e=1 => α=α_max.
    """
    e = c * (f - 0.5) + 0.5
    e = max(0.0, min(1.0, e))
    alpha = alpha_max * max(0.0, min(1.0, 2 * e - 1))
    return alpha


@dataclass
class Belief:
    """A belief with derivation provenance."""

    proposition: str
    confidence: float  # in [0, 1]
    provenance: dict[str, Any]  # derivation provenance
    dependent: bool = False  # True if derived from organ output


@dataclass
class TruthLedger:
    """Beliefs carry derivation provenance (I6).

    Organ output flagged dependent never upgrades belief confidence (I6/G2).
    """

    beliefs: dict[str, Belief] = field(default_factory=dict)

    def believe(
        self,
        proposition: str,
        confidence: float,
        provenance: dict[str, Any] | None,
        dependent: bool = False,
    ) -> None:
        """Record/update a belief.

        If the source is dependent (organ output), confidence never upgrades
        above the existing confidence (I6).
        """
        provenance = provenance or {}
        existing = self.beliefs.get(proposition)
        if existing is None:
            self.beliefs[proposition] = Belief(
                proposition=proposition,
                confidence=confidence,
                provenance=provenance,
                dependent=dependent,
            )
            return

        # Dependent output never upgrades confidence (I6).
        if dependent and confidence > existing.confidence:
            confidence = existing.confidence

        self.beliefs[proposition] = Belief(
            proposition=proposition,
            confidence=max(0.0, min(1.0, confidence)),
            provenance=provenance,
            dependent=existing.dependent or dependent,
        )

    def confidence(self, proposition: str) -> float:
        b = self.beliefs.get(proposition)
        return b.confidence if b else 0.0


__all__ = ["Belief", "TruthLedger", "trust_alpha"]
