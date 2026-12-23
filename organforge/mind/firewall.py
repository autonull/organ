"""Epistemic firewall + budget (README §3.1 I8, §9; TODO M6-1).

Epistemic firewall: dependent organ output never upgrades belief confidence.
Budget: charges declared dimension per train/fire; refusal names TerminationReason.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum


class TerminationReason(Enum):
    BUDGET_EXCEEDED = "budget_exceeded"
    FIREWALL_REJECTION = "firewall_rejection"
    GATE_VIOLATION = "gate_violation"
    INVALID_INPUT = "invalid_input"


@dataclass
class Budget:
    """Budget charges a declared dimension per train/fire (I8).

    charge(dim, amount) refuses over-cap with a named TerminationReason.
    """

    dimension: str
    limit: float
    consumed: float = 0.0

    def charge(self, amount: float) -> None:
        if amount < 0:
            raise ValueError("charge amount must be non-negative")
        if self.consumed + amount > self.limit:
            raise BudgetExceeded(
                f"budget exceeded: {self.consumed:.3f} + {amount:.3f} > "
                f"{self.limit:.3f} ({self.dimension})",
                TerminationReason.BUDGET_EXCEEDED,
            )
        self.consumed += amount

    def remaining(self) -> float:
        return max(0.0, self.limit - self.consumed)


class BudgetExceeded(Exception):
    """Raised when a job over-charges the budget. Names the refusal reason."""

    def __init__(self, message: str, reason: TerminationReason) -> None:
        super().__init__(message)
        self.reason = reason


@dataclass
class EpistemicFirewall:
    """Firewall: dependent organ output never upgrades belief confidence (I6/G2).

    Filters proposals before they reach the TruthLedger; dependent proposals
    are blocked or downgraded.
    """

    def filter_proposal(
        self,
        proposition: str,
        confidence: float,
        dependent: bool,
        current_confidence: float,
    ) -> tuple[float, bool, str | None]:
        """Return (allowed_confidence, allowed, reason).

        If dependent and confidence would upgrade above current, block the
        upgrade (confidence stays at current).
        """
        if dependent and confidence > current_confidence:
            return current_confidence, False, (
                "dependent organ output cannot upgrade belief confidence (I6/G2)"
            )
        return confidence, True, None


__all__ = [
    "Budget",
    "BudgetExceeded",
    "TerminationReason",
    "EpistemicFirewall",
]
