"""Self-label safety (README §7.5; TODO M4-5).

Self-labeling (host generates labels for its own training data) is permitted
only when ALL of:
  - core is CERTIFIED (independent oracle + N/N exactness + verifier)
  - grounding is verified (exact_parser panel N/N, meets floor)
  - leakage audit == 0 (item_overlap = 0, name_overlap = 0)
  - every label carries `derivationId` with `verifyRecord.ok == True`

Labels missing `derivationId` or with `verifyRecord.ok == False` are
discarded. A non-CERTIFIED (PROVISIONAL) core cannot self-label — blocks
self-delusion for user-supplied cores.

Human-label count must be 0 for the autonomy claim.

Zero third-party dependencies: stdlib only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class Label:
    """A training label produced by self-labeling."""

    text: str
    core_input: Any  # CoreInput from grounding
    derivation_id: str  # required; ties label to a verifiable derivation
    verify_record: dict[str, Any]  # must have verifyRecord.ok == True


@dataclass
class LabelDecision:
    """Outcome of evaluating a single label for acceptance."""

    accepted: bool
    label: Label | None
    reason: str | None


@dataclass
class SelfLabelResult:
    """Outcome of a self-label job over a batch of candidate labels."""

    accepted: list[Label]
    discarded: list[tuple[Label, str]]  # (label, reason)
    human_label_count: int  # must be 0 for the autonomy claim

    @property
    def accepted_count(self) -> int:
        return len(self.accepted)

    @property
    def discarded_count(self) -> int:
        return len(self.discarded)


class SelfLabeler:
    """Applies self-label safety gates before accepting host-generated labels."""

    def __init__(
        self,
        *,
        core_certified: bool,
        grounding_verified: bool,
        leakage_audit: dict[str, Any],
    ) -> None:
        self.core_certified = bool(core_certified)
        self.grounding_verified = bool(grounding_verified)
        self.leakage_audit = dict(leakage_audit or {})

    def _eligible(self) -> tuple[bool, str | None]:
        """Return (eligible, reason) — whether self-labeling is allowed at all."""
        if not self.core_certified:
            return False, "core is not CERTIFIED (self-label disabled for PROVISIONAL cores)"
        if not self.grounding_verified:
            return False, "grounding not verified (exact_parser panel not N/N / below floor)"
        # Support both key formats for backward compat:
        # - legacy: "item_overlap", "name_overlap"
        # - current (P3-1): "item_id_overlap_with_eval_panels", "item_name_overlap_with_eval_panels"
        item_overlap = int(
            self.leakage_audit.get("item_overlap", 0)
            or self.leakage_audit.get("item_id_overlap_with_eval_panels", 0)
        )
        name_overlap = int(
            self.leakage_audit.get("name_overlap", 0)
            or self.leakage_audit.get("item_name_overlap_with_eval_panels", 0)
        )
        if item_overlap > 0 or name_overlap > 0:
            return False, (
                f"leakage audit not zero (item_overlap={item_overlap}, "
                f"name_overlap={name_overlap})"
            )
        return True, None

    def label(self, text: str, core_input: Any,
              derivation_id: str | None,
              verify_record: dict[str, Any] | None) -> LabelDecision:
        """Evaluate a single candidate label; accept or discard with reason."""
        eligible, reason = self._eligible()
        if not eligible:
            return LabelDecision(accepted=False, label=None, reason=reason)

        label = Label(
            text=text,
            core_input=core_input,
            derivation_id=derivation_id or "",
            verify_record=verify_record or {},
        )

        if not derivation_id:
            return LabelDecision(accepted=False, label=label,
                                 reason="label missing derivationId")
        vr = verify_record or {}
        if not vr.get("ok", False):
            return LabelDecision(accepted=False, label=label,
                                 reason="verifyRecord.ok is false")
        return LabelDecision(accepted=True, label=label, reason=None)

    def run_job(self, candidates: list[dict[str, Any]]) -> SelfLabelResult:
        """Run a self-label job over candidate label dicts.

        Each candidate dict: {text, core_input, derivation_id, verify_record}.
        Returns accepted + discarded labels; human_label_count == 0.
        """
        eligible, reason = self._eligible()
        accepted: list[Label] = []
        discarded: list[tuple[Label, str]] = []

        if not eligible:
            # All candidates discarded with the same reason.
            for c in candidates:
                label = Label(
                    text=c.get("text", ""),
                    core_input=c.get("core_input"),
                    derivation_id=c.get("derivation_id", "") or "",
                    verify_record=c.get("verify_record", {}) or {},
                )
                discarded.append((label, reason or "ineligible"))
            return SelfLabelResult(
                accepted=accepted, discarded=discarded, human_label_count=0,
            )

        for c in candidates:
            decision = self.label(
                text=c.get("text", ""),
                core_input=c.get("core_input"),
                derivation_id=c.get("derivation_id"),
                verify_record=c.get("verify_record"),
            )
            if decision.accepted and decision.label is not None:
                accepted.append(decision.label)
            elif decision.label is not None:
                discarded.append((decision.label, decision.reason or "discarded"))

        return SelfLabelResult(
            accepted=accepted, discarded=discarded, human_label_count=0,
        )


__all__ = ["Label", "LabelDecision", "SelfLabeler", "SelfLabelResult"]
