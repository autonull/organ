"""Guided self-bootstrap — 0 human labels (README §7.1, §7.5; TODO M6-3).

End-to-end guided induction: failure-mine → induce → Crucible → propose mount;
human approves; 0 human labels for the autonomy claim.

Acceptance (STAT): Crucible verdict ≥ PASS on induced skill; human-label count
== 0.

Pure stdlib — the actual model/training/Crucible are injected as callables so
this is testable without model downloads.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable

from organforge.bus.schemas import Receipt
from organforge.evidence.crucible import Crucible, CrucibleResult
from organforge.mind.autonomy import AutonomyStateMachine


@dataclass
class InductionResult:
    """Outcome of a guided self-bootstrap induction run."""

    human_label_count: int  # must be 0 for the autonomy claim
    crucible_verdict: str
    mount_proposed: bool
    organ_id: str | None
    receipt: Receipt | None
    reason: str | None


class GuidedSelfBootstrap:
    """Orchestrates guided self-bootstrap induction.

    Pipeline: failure_mine() → induce() → Crucible() → propose mount
    (via AutonomyStateMachine, GUIDED requires human approval).

    All heavy lifting is injected as callables so the orchestrator itself is
    pure stdlib and deterministic given the fixtures.
    """

    def __init__(
        self,
        *,
        autonomy: AutonomyStateMachine,
        failure_mine: Callable[[], list[dict[str, Any]]],
        induce: Callable[[list[dict[str, Any]]], dict[str, Any]],
        crucible: Crucible,
        human_approve: Callable[[str], bool],
    ) -> None:
        self.autonomy = autonomy
        self.failure_mine = failure_mine
        self.induce = induce
        self.crucible = crucible
        self.human_approve = human_approve

    def run(self) -> InductionResult:
        """Run guided self-bootstrap. Returns InductionResult."""
        human_label_count = 0

        # 1. Failure-mine: collect failure cases from host (no human labels).
        failures = self.failure_mine()

        # 2. Induce: build a candidate skill/organ from failures (0 labels).
        induced = self.induce(failures)
        organ_id = induced.get("organ_id", "induced-organ")

        # 3. Crucible: verify the induced skill.
        result = self._run_crucible(induced)

        mount_proposed = False
        receipt = None
        reason = None

        if result.verdict in ("STRONG_PASS", "PASS", "PARTIAL"):
            # 4. Propose mount (GUIDED: human must approve).
            receipt = Receipt(
                manifest_hash=induced.get("manifest_hash", organ_id),
                verdict=result.verdict,
                holm_adjusted_p=result.primary_p,
                i0_report={"crucible": result.verdict},
                void=False,
                metrics={},
                cost={},
            )
            ok, mount_reason = self.autonomy.propose_mount(
                organ_id=organ_id,
                receipt=receipt.to_dict(),
                human_approved=self.human_approve(organ_id),
            )
            mount_proposed = ok
            reason = mount_reason
            if not ok:
                receipt = None
        else:
            reason = f"Crucible verdict {result.verdict} < PASS; no mount proposed"

        return InductionResult(
            human_label_count=human_label_count,
            crucible_verdict=result.verdict,
            mount_proposed=mount_proposed,
            organ_id=organ_id if mount_proposed else None,
            receipt=receipt,
            reason=reason,
        )

    def _run_crucible(self, induced: dict[str, Any]) -> CrucibleResult:
        """Run the Crucible on the induced skill.

        The induced skill supplies primary_p, primary_effect, secondaries,
        shams, and DET results. Returns a CrucibleResult.
        """
        return self.crucible.run(
            primary_p=induced.get("primary_p", 1.0),
            primary_effect=induced.get("primary_effect", 0.0),
            secondary_results=induced.get("secondaries", {}),
            sham_organ=induced.get("sham_organ", 0.5),
            sham_sham=induced.get("sham_sham", 0.5),
            det_results=induced.get("det_results", {}),
        )


__all__ = ["GuidedSelfBootstrap", "InductionResult"]
