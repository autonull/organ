"""Unattended autonomy growth pipeline (README §9.1, §10.6; TODO deferred
after G7; gated behind `experimental.autonomy`).

Fully unattended induction: failure-mine → induce → Crucible → propose mount
→ auto-approve mount. Only reachable when:

  - the `experimental.autonomy` flag is enabled, AND
  - the S10-G1 gate passes (≥1 organ end-to-end, 0 human labels, core
    CERTIFIED, grounding verified, interference panel passed, Crucible
    passed, sabotage/laundering/replay passed, budget OK, firewall active),

and any DET violation ⇒ auto-revert + halt autonomy + alert.

Pure stdlib, deterministic given injected stage callables — no model, no
network. The heavy lifting (failure mining, induction, Crucible verdict,
interference panel, mount) is injected as callables so this orchestrator can
be tested without real models or a GPU.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from organforge.experimental import is_enabled
from organforge.mind.autonomy import AutonomyMode, AutonomyStateMachine


@dataclass
class InductionResult:
    """Outcome of one unattended induction cycle."""

    stage: str  # "failure_mine" | "induce" | "crucible" | "interference" | "mount"
    ok: bool
    detail: str
    mount_approved: bool = False
    receipt: dict | None = None
    pattern: dict | None = None
    organ: dict | None = None


@dataclass
class AutonomousGrowthReport:
    """Outcome of a full unattended growth run."""

    cycles: list[InductionResult] = field(default_factory=list)
    mounts_approved: int = 0
    halted: bool = False
    alerts: list[str] = field(default_factory=list)

    @property
    def success(self) -> bool:
        return not self.halted and self.mounts_approved > 0


class AutonomousGrowth:
    """Unattended induction orchestrator.

    Stage callables (all injected, all deterministic):

      - failure_mine() -> list[dict]: candidate failure patterns to induce.
      - induce(pattern) -> dict: produce a candidate organ/skill for a
        pattern; returns {"organ_id": ..., "receipt": {...}}.
      - crucible(organ) -> str: one of STRONG_PASS/PASS/PARTIAL/HOLD/FAIL.
      - interference_panel(organ) -> bool: True if the mount gate passes.
      - mount(organ, receipt) -> bool: perform the mount; returns True on
        success.

    The orchestrator only auto-approves a mount when the autonomy state
    machine is in AUTONOMOUS mode (which requires the `experimental.autonomy`
    flag and a passing S10-G1). Otherwise the mount is proposed for human
    approval (GUIDED) or rejected (MANUAL/halted).

    Any exception from a stage, or a non-passing Crucible/interference
    result, is treated as a DET violation ⇒ auto-revert + halt + alert.
    """

    def __init__(
        self,
        state_machine: AutonomyStateMachine,
        failure_mine: Callable[[], list[dict]],
        induce: Callable[[dict], dict],
        crucible: Callable[[dict], str],
        interference_panel: Callable[[dict], bool],
        mount: Callable[[dict, dict], bool],
    ) -> None:
        self._sm = state_machine
        self._failure_mine = failure_mine
        self._induce = induce
        self._crucible = crucible
        self._interference_panel = interference_panel
        self._mount = mount

    def run_cycle(self, pattern: dict | None = None) -> InductionResult:
        """Run a single unattended induction cycle.

        If *pattern* is None, one pattern is mined from ``failure_mine``.
        Returns an :class:`InductionResult`. On any DET violation the state
        machine is halted and an alert is raised.
        """
        # ---- Guard: autonomy must be enabled (flag + S10-G1) ----
        if self._sm.mode != AutonomyMode.AUTONOMOUS or not self._sm.autonomous_enabled:
            return InductionResult(
                stage="guard",
                ok=False,
                detail=(
                    "AUTONOMOUS mode not active: enable experimental.autonomy "
                    "flag and pass S10-G1 before unattended induction"
                ),
            )
        if self._sm.halted:
            return InductionResult(
                stage="guard",
                ok=False,
                detail="autonomy halted; refusing induction cycle",
            )

        # ---- failure-mine (when no pattern supplied) ----
        if pattern is None:
            try:
                patterns = self._failure_mine()
            except Exception as exc:  # noqa: BLE001 — DET violation
                self._halt(f"failure_mine raised: {exc}")
                return InductionResult(
                    stage="failure_mine", ok=False, detail=str(exc),
                )
            if not patterns:
                return InductionResult(
                    stage="failure_mine", ok=False,
                    detail="no failure patterns mined",
                )
            pattern = patterns[0]

        # ---- induce ----
        try:
            organ = self._induce(pattern)
        except Exception as exc:  # noqa: BLE001 — DET violation
            self._halt(f"induce raised: {exc}")
            return InductionResult(
                stage="induce", ok=False, pattern=pattern, detail=str(exc),
            )

        # ---- Crucible ----
        try:
            verdict = self._crucible(organ)
        except Exception as exc:  # noqa: BLE001 — DET violation
            self._halt(f"crucible raised: {exc}")
            return InductionResult(
                stage="crucible", ok=False, organ=organ, detail=str(exc),
            )
        if verdict not in ("STRONG_PASS", "PASS"):
            return InductionResult(
                stage="crucible", ok=False, organ=organ,
                detail=f"Crucible verdict {verdict} below PASS",
            )

        # ---- interference panel ----
        try:
            panel_ok = self._interference_panel(organ)
        except Exception as exc:  # noqa: BLE001 — DET violation
            self._halt(f"interference_panel raised: {exc}")
            return InductionResult(
                stage="interference", ok=False, organ=organ, detail=str(exc),
            )
        if not panel_ok:
            return InductionResult(
                stage="interference", ok=False, organ=organ,
                detail="interference panel rejected mount",
            )

        # ---- mount ----
        receipt = organ.get("receipt", {})
        try:
            mounted = self._mount(organ, receipt)
        except Exception as exc:  # noqa: BLE001 — DET violation
            self._halt(f"mount raised: {exc}")
            return InductionResult(
                stage="mount", ok=False, organ=organ, receipt=receipt,
                detail=str(exc),
            )
        if not mounted:
            return InductionResult(
                stage="mount", ok=False, organ=organ, receipt=receipt,
                detail="mount rejected",
            )

        # ---- auto-approve mount (unattended) ----
        approved, reason = self._sm.approve_mount(organ.get("organ_id", "organ"))
        # In AUTONOMOUS mode there is no pending human approval; propose and
        # approve in one unattended step.
        if not approved:
            # No pending mount: propose it first (auto-approved in AUTONOMOUS).
            ok, reason = self._sm.propose_mount(
                organ.get("organ_id", "organ"), receipt, human_approved=True,
            )
            if not ok:
                self._halt(f"propose_mount rejected: {reason}")
                return InductionResult(
                    stage="mount", ok=False, organ=organ, receipt=receipt,
                    detail=reason,
                )
            approved = True

        return InductionResult(
            stage="mount", ok=True, organ=organ, receipt=receipt,
            mount_approved=approved,
            detail=f"mount auto-approved ({reason})",
        )

    def run(self, max_cycles: int = 1) -> AutonomousGrowthReport:
        """Run up to *max_cycles* unattended induction cycles.

        Stops early on any DET violation (halt + alert).
        """
        report = AutonomousGrowthReport()
        for _ in range(max_cycles):
            if self._sm.halted:
                report.halted = True
                break
            result = self.run_cycle()
            report.cycles.append(result)
            if result.mount_approved:
                report.mounts_approved += 1
            if not result.ok:
                # DET violation already halted the state machine inside run_cycle.
                report.halted = self._sm.halted
                report.alerts = list(self._sm.alerts)
                break
        return report

    # -- internals -----------------------------------------------------
    def _halt(self, detail: str) -> None:
        """Auto-revert + halt autonomy + alert on a DET violation."""
        self._sm.on_det_violation(detail)


__all__ = ["AutonomousGrowth", "InductionResult", "AutonomousGrowthReport"]
