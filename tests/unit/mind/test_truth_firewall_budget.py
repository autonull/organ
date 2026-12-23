"""M6-1 acceptance: truth ledger, epistemic firewall, budget, trust-alpha.

- Dependent organ output never upgrades belief confidence (I6/G2)
- trust-alpha boundary values: f=0.5 => alpha=0; f=1 => alpha=alpha_max
- Budget charges dimension; refusal names TerminationReason
- Firewall blocks dependent upgrades
"""

from __future__ import annotations

from organforge.mind.firewall import Budget, BudgetExceeded, EpistemicFirewall, TerminationReason
from organforge.mind.truth import TruthLedger, trust_alpha


def test_trust_alpha_boundaries():
    """f=0.5 => alpha=0 (base); f=1 => alpha=alpha_max."""
    assert trust_alpha(0.5) == 0.0
    assert trust_alpha(1.0) == 1.0
    assert trust_alpha(0.0) == 0.0
    assert trust_alpha(0.75, alpha_max=0.8) == 0.4


def test_dependent_output_does_not_upgrade_confidence():
    """I6/G2: dependent organ output never upgrades belief confidence."""
    ledger = TruthLedger()
    ledger.believe("sky-is-blue", 0.6, {"source": "base"}, dependent=False)
    assert ledger.confidence("sky-is-blue") == 0.6

    # Dependent proposal with higher confidence: blocked at current.
    ledger.believe("sky-is-blue", 0.9, {"source": "organ"}, dependent=True)
    assert ledger.confidence("sky-is-blue") == 0.6

    # Independent proposal can upgrade.
    ledger.believe("sky-is-blue", 0.9, {"source": "verified"}, dependent=False)
    assert ledger.confidence("sky-is-blue") == 0.9


def test_firewall_blocks_dependent_upgrade():
    firewall = EpistemicFirewall()
    conf, allowed, reason = firewall.filter_proposal(
        "p", 0.9, dependent=True, current_confidence=0.6,
    )
    assert allowed is False
    assert conf == 0.6
    assert "I6/G2" in reason

    conf, allowed, reason = firewall.filter_proposal(
        "p", 0.9, dependent=False, current_confidence=0.6,
    )
    assert allowed is True
    assert conf == 0.9


def test_budget_charges_and_refuses():
    budget = Budget(dimension="vram_mb", limit=100.0, consumed=60.0)
    budget.charge(30.0)  # 60+30 = 90 ≤ 100 OK
    assert budget.consumed == 90.0
    assert budget.remaining() == 10.0

    try:
        budget.charge(20.0)  # 90+20 = 110 > 100 => refuse
    except BudgetExceeded as exc:
        assert exc.reason == TerminationReason.BUDGET_EXCEEDED
        assert "budget_exceeded" in str(exc.reason.value)
    else:
        raise AssertionError("over-cap charge should be refused")

    # consumed unchanged after refusal
    assert budget.consumed == 90.0
