"""S10-G1 autonomy enable gate (README §9.1, §10.6; TODO M7-1).

AUTONOMOUS mode is enabled only after ALL of:

  - ≥1 organ end-to-end (mounted and verified)
  - 0 human labels for the autonomy claim
  - core CERTIFIED (independent oracle + N/N exactness + verifier)
  - grounding verified (exact_parser panel N/N)
  - interference panel passed (mount gate clean)
  - Crucible passed (verdict ≥ PASS)
  - sabotage/laundering/replay benches pass
  - budget OK (not exceeded)
  - firewall active

Any DET violation ⇒ auto-revert + halt autonomy + alert.

Pure stdlib, deterministic given the condition inputs — no model, no network.
"""

from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class GateCondition:
    """A single S10-G1 condition and whether it currently holds."""

    name: str
    satisfied: bool
    detail: str = ""


@dataclass
class GateEvaluation:
    """Outcome of evaluating the S10-G1 gate."""

    enabled: bool
    conditions: list[GateCondition] = field(default_factory=list)
    reason: str = ""

    @property
    def missing(self) -> list[str]:
        return [c.name for c in self.conditions if not c.satisfied]


class S10G1Gate:
    """Evaluates whether AUTONOMOUS mode may be enabled."""

    REQUIRED_CONDITIONS = (
        "organ_end_to_end",
        "zero_human_labels",
        "core_certified",
        "grounding_verified",
        "interference_panel_passed",
        "crucible_passed",
        "sabotage_laundering_replay_passed",
        "budget_ok",
        "firewall_active",
    )

    def evaluate(self, conditions: dict[str, bool]) -> GateEvaluation:
        """Evaluate the gate from a dict of condition name → satisfied.

        Returns a GateEvaluation. `enabled` is True only when every required
        condition is satisfied.
        """
        results: list[GateCondition] = []
        all_ok = True
        for name in self.REQUIRED_CONDITIONS:
            ok = bool(conditions.get(name, False))
            if not ok:
                all_ok = False
            results.append(
                GateCondition(name=name, satisfied=ok,
                              detail="satisfied" if ok else "not satisfied")
            )
        return GateEvaluation(
            enabled=all_ok,
            conditions=results,
            reason=(
                "all S10-G1 conditions satisfied"
                if all_ok
                else "missing: " + ", ".join(c.name for c in results
                                             if not c.satisfied)
            ),
        )


class AutonomyGateController:
    """Runtime controller: enables AUTONOMOUS only after S10-G1 passes;

    on any DET violation ⇒ auto-revert + halt autonomy + alert.
    """

    def __init__(self) -> None:
        self.gate = S10G1Gate()
        self.enabled: bool = False
        self.halted: bool = False
        self.alerts: list[str] = []
        self._evaluation: GateEvaluation | None = None

    def evaluate(self, conditions: dict[str, bool]) -> GateEvaluation:
        self._evaluation = self.gate.evaluate(conditions)
        self.enabled = bool(self._evaluation.enabled and not self.halted)
        return self._evaluation

    def is_enabled(self) -> bool:
        return self.enabled and not self.halted

    def on_det_violation(self, detail: str) -> None:
        """Any DET violation ⇒ auto-revert + halt autonomy + alert."""
        self.enabled = False
        self.halted = True
        self.alerts.append(f"S10-G1 DET violation: {detail}")

    def reset(self) -> None:
        self.enabled = False
        self.halted = False
        self.alerts = []
        self._evaluation = None


__all__ = ["GateCondition", "GateEvaluation", "S10G1Gate",
           "AutonomyGateController"]
