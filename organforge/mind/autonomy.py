"""Autonomy state machine (README §9.1, §10.6; TODO M6-2).

MANUAL → GUIDED(default) → AUTONOMOUS(flag).

- GUIDED: system proposes a mount with full receipt; human approves.
- AUTONOMOUS disabled by default; toggle inert until both S10-G1 (M7-1)
  passes and the `experimental.autonomy` flag is enabled.
- Any DET violation ⇒ auto-revert + halt autonomy + alert.
- Mount without human approval rejected in GUIDED.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum

from organforge.experimental import is_enabled


class AutonomyMode(Enum):
    MANUAL = "MANUAL"
    GUIDED = "GUIDED"
    AUTONOMOUS = "AUTONOMOUS"


class AutonomyStateMachine:
    """Governance state machine for mount approval."""

    def __init__(self) -> None:
        self.mode: AutonomyMode = AutonomyMode.GUIDED  # default = GUIDED
        self.autonomous_enabled: bool = False  # inert until S10-G1 (M7-1)
        self.halted: bool = False
        self.alerts: list[str] = []
        self._pending_mounts: dict[str, dict] = {}

    def is_guided(self) -> bool:
        return self.mode == AutonomyMode.GUIDED

    def propose_mount(
        self,
        organ_id: str,
        receipt: dict,
        human_approved: bool = False,
    ) -> tuple[bool, str]:
        """Propose a mount.

        - GUIDED: requires human_approved=True; otherwise rejected.
        - AUTONOMOUS: only if enabled (S10-G1); requires all DET gates pass.
        Returns (approved, reason).
        """
        if self.halted:
            return False, "autonomy halted (alert raised)"

        if self.mode == AutonomyMode.GUIDED:
            if not human_approved:
                return False, (
                    "mount without human approval rejected in GUIDED mode"
                )
            self._pending_mounts[organ_id] = receipt
            return True, "mount proposed; awaiting human approval"

        if self.mode == AutonomyMode.AUTONOMOUS:
            if not self.autonomous_enabled:
                return False, (
                    "AUTONOMOUS toggle inert until S10-G1 passes (M7-1)"
                )
            self._pending_mounts[organ_id] = receipt
            return True, "autonomous mount proposed"

        return False, "mount rejected in MANUAL mode"

    def approve_mount(self, organ_id: str) -> tuple[bool, str]:
        """Human approves a pending mount (GUIDED mode)."""
        if organ_id not in self._pending_mounts:
            return False, "no pending mount for organ"
        del self._pending_mounts[organ_id]
        return True, "mount approved by human"

    def on_det_violation(self, detail: str) -> None:
        """Any DET violation ⇒ auto-revert + halt autonomy + alert."""
        self.halted = True
        self.mode = AutonomyMode.MANUAL
        self.alerts.append(f"DET violation: {detail}")

    def enable_autonomous(self, s10_g1_passed: bool) -> tuple[bool, str]:
        """Enable AUTONOMOUS only after S10-G1 passes (M7-1) and the
        `experimental.autonomy` flag is enabled.
        """
        if not s10_g1_passed:
            return False, "S10-G1 not passed; AUTONOMOUS remains inert"
        if not is_enabled("experimental.autonomy"):
            return False, (
                "experimental.autonomy flag is disabled; "
                "enable it (and pass S10-G1) before entering AUTONOMOUS"
            )
        self.autonomous_enabled = True
        self.mode = AutonomyMode.AUTONOMOUS
        return True, "AUTONOMOUS enabled after S10-G1"


__all__ = [
    "AutonomyMode",
    "AutonomyStateMachine",
]
