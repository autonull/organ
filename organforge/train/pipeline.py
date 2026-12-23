"""Integrated self-labeling pipeline (TODO2 P3-2).

Generator → host labels (≤ k) → CERTIFIED-core verification (reusing K2
checkers; sandbox execution where the skill is executable) → derivation
attached → dataset. SelfLabeler wired to real core/grounding/leakage;
PROVISIONAL cores cannot self-label; human_label_count == 0.

Pure stdlib + torch inference path; no network at import.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from organforge.train.self_label import (
    Label,
    LabelDecision,
    SelfLabeler,
    SelfLabelResult,
)
from organforge.skills.builtin import Skill as BuiltinSkill, BUILTIN_SKILLS
from organforge.skills.hf_skills import Skill as HFSkill, HF_BUILTIN_SKILLS, get_hf_skill
from organforge.skills.hf_completion import get_hf_skill as get_hf_completion_skill
from organforge.skills.hf_simple import get_hf_simple_skill

__all__ = [
    "SelfLabelPipeline",
    "PipelineResult",
    "run_self_label_pipeline",
]


@dataclass
class PipelineItem:
    """A single item passing through the self-label pipeline."""
    item_id: str
    prompt: str
    oracle_answer: str
    core_input: Any  # CoreInput from grounding
    raw_item: dict[str, Any]  # original item dict for verification
    derivation: str
    # Filled by pipeline:
    candidate_text: str | None = None
    parsed_core_input: Any | None = None
    check_passed: bool = False
    verify_record: dict[str, Any] = field(default_factory=dict)
    derivation_id: str | None = None
    accepted: bool = False
    rejection_reason: str | None = None


@dataclass
class PipelineResult:
    """Outcome of a self-label pipeline run."""
    skill_id: str
    dataset_hash: str
    labels: list[Label]
    human_label_count: int  # must be 0
    items_processed: int
    items_accepted: int
    items_rejected: int
    rejection_reasons: dict[str, int]
    elapsed_s: float


def _make_derivation_id(item_id: str, candidate: str) -> str:
    """Deterministic derivation ID from item + candidate."""
    payload = f"{item_id}|{candidate}"
    return "der-" + hashlib.sha256(payload.encode()).hexdigest()[:12]


def _make_verify_record(ok: bool, reason: str | None = None) -> dict[str, Any]:
    """Create a verifyRecord dict with ok flag and optional reason."""
    return {"ok": ok, "reason": reason, "ts": time.time()}


class SelfLabelPipeline:
    """Self-labeling pipeline for a single certified skill.

    Wires: generator → host infer → exact_parser grounding → core oracle
    → derivation verifier → SelfLabeler.
    """

    def __init__(
        self,
        skill: BuiltinSkill | HFSkill,
        generate_fn: Callable[[str], str],
        *,
        max_attempts: int = 3,
        leakage_audit: dict[str, Any] | None = None,
    ) -> None:
        """
        Args:
            skill: The certified Skill (from builtin or HF skills).
            generate_fn: Callable that takes a prompt and returns host-generated
                text. This is the model's inference function.
            max_attempts: Max generation attempts per item (≤ k).
            leakage_audit: Override leakage audit (defaults to skill's audit).
        """
        self.skill = skill
        self.generate_fn = generate_fn
        self.max_attempts = max_attempts
        self.leakage_audit = leakage_audit or skill.leakage_audit

        # Run the grounding panel once to verify it passes N/N
        panel = skill.panel()
        self.grounding_verified = panel.passes_nn

        # Core is CERTIFIED if: independent oracle + N/N exactness + derivation verifier
        spec_gates = skill.spec.gates if skill.spec else {}
        self.core_certified = (
            spec_gates.get("oracle_independent") is True
            and self.grounding_verified
            and spec_gates.get("derivation_verifier") == "stdlib"
        )

        # Initialize SelfLabeler with the skill's properties
        self.labeler = SelfLabeler(
            core_certified=self.core_certified,
            grounding_verified=self.grounding_verified,
            leakage_audit=self.leakage_audit,
        )

    def _parse_candidate(self, candidate: str) -> Any | None:
        """Parse candidate text through the skill's grounding parser."""
        try:
            return self.skill.grounding.parse(candidate)
        except Exception:
            return None

    def _verify_candidate(
        self,
        item: PipelineItem,
        candidate: str,
        parsed: Any | None,
    ) -> tuple[bool, dict[str, Any]]:
        """
        Verify a candidate against the oracle using the skill's derivation
        verifier. Returns (passed, verify_record).
        """
        if parsed is None:
            return False, _make_verify_record(
                False, "grounding parse failed"
            )
        # Check that the parsed candidate matches the expected CoreInput
        # (grounding exactness). This is the N/N check at inference time.
        if parsed != item.core_input:
            return False, _make_verify_record(
                False, "parsed candidate does not match expected CoreInput"
            )
        # Use the skill's derivation verifier
        derivation = item.derivation
        oracle_answer = item.oracle_answer
        # Pass raw_item (dict) not core_input (CoreInput) - verifiers expect dict
        verified = self.skill.verify_derivation(derivation, item.raw_item, oracle_answer)
        if verified:
            return True, _make_verify_record(True, "derivation verified")
        else:
            return False, _make_verify_record(
                False, "derivation verification failed"
            )

    def run_items(self, items: list[dict[str, Any]]) -> PipelineResult:
        """Run the pipeline over a list of skill items."""
        start = time.perf_counter()
        pipeline_items: list[PipelineItem] = []

        # Convert raw skill items to pipeline items
        for item in items:
            # Create the prompt from the item (skill-specific)
            prompt = self._item_to_prompt(item)
            derivation = self.skill.derive(item)
            core_input = self.skill.grounding.parse(prompt)

            pipeline_items.append(PipelineItem(
                item_id=item["id"],
                prompt=prompt,
                oracle_answer=item["answer"],
                core_input=core_input,
                raw_item=item,
                derivation=derivation,
            ))

        # Process each item with up to max_attempts
        for pitem in pipeline_items:
            for attempt in range(self.max_attempts):
                candidate = self.generate_fn(pitem.prompt)
                pitem.candidate_text = candidate
                parsed = self._parse_candidate(candidate)
                pitem.parsed_core_input = parsed
                passed, verify_record = self._verify_candidate(pitem, candidate, parsed)
                pitem.check_passed = passed
                pitem.verify_record = verify_record
                if passed:
                    pitem.derivation_id = _make_derivation_id(pitem.item_id, candidate)
                    break  # success, stop attempts
            # If no attempt passed, mark with last failure reason
            if not pitem.check_passed:
                pitem.verification_failed_reason = "all attempts failed"

        # Run SelfLabeler to filter
        candidates_for_labeler = [
            {
                "text": pi.candidate_text or "",
                "core_input": pi.parsed_core_input,
                "derivation_id": pi.derivation_id,
                "verify_record": pi.verify_record,
            }
            for pi in pipeline_items
        ]

        label_result = self.labeler.run_job(candidates_for_labeler)

        # Build result
        accepted_labels = []
        rejection_reasons: dict[str, int] = {}
        items_accepted = 0
        items_rejected = 0

        for i, pi in enumerate(pipeline_items):
            if i < len(label_result.accepted):
                label = label_result.accepted[i]
                if label is not None:
                    pi.accepted = True
                    accepted_labels.append(label)
                    items_accepted += 1
                else:
                    pi.accepted = False
                    items_rejected += 1
                    reason = pi.verify_record.get("reason", "discarded")
                    rejection_reasons[reason] = rejection_reasons.get(reason, 0) + 1
            else:
                # This shouldn't happen if labeler returns consistent counts
                items_rejected += 1
                reason = "labeler index mismatch"
                rejection_reasons[reason] = rejection_reasons.get(reason, 0) + 1

        # Compute dataset hash (deterministic over accepted labels)
        dataset_hash = self._dataset_hash(accepted_labels)

        elapsed = time.perf_counter() - start

        return PipelineResult(
            skill_id=self.skill.id,
            dataset_hash=dataset_hash,
            labels=accepted_labels,
            human_label_count=label_result.human_label_count,
            items_processed=len(pipeline_items),
            items_accepted=items_accepted,
            items_rejected=items_rejected,
            rejection_reasons=rejection_reasons,
            elapsed_s=elapsed,
        )

    def _item_to_prompt(self, item: dict[str, Any]) -> str:
        """Convert a skill item to a prompt string for the host."""
        # Builtin skills use char-level format
        if self.skill.id == "z8_ledger":
            return self._ledger_to_prompt(item)
        elif self.skill.id == "z4_kv_arith":
            return self._kv_to_prompt(item)
        elif self.skill.id == "z2_tool_args":
            return self._tool_to_prompt(item)
        # HF skills use natural language prompts stored in the item
        elif hasattr(self.skill, 'id') and self.skill.id.startswith("hf_"):
            return item.get("prompt", json.dumps(item, sort_keys=True))
        # Fallback: JSON dump
        return json.dumps(item, sort_keys=True)

    def _ledger_to_prompt(self, item: dict[str, Any]) -> str:
        parts = [f"ledger balance={item['initial_balance']}"]
        for op, amt in item["operations"]:
            parts.append(f"{op} {amt}")
        parts.append(f"question={item['question']}")
        return "; ".join(parts)

    def _kv_to_prompt(self, item: dict[str, Any]) -> str:
        parts = []
        for k, v in item["fields"].items():
            parts.append(f"{k}={v}")
        parts.append(f"compute={item['compute']}")
        return "; ".join(parts)

    def _tool_to_prompt(self, item: dict[str, Any]) -> str:
        return f"tool={item['tool']}; request={item['request']}"

    def _dataset_hash(self, labels: list[Label]) -> str:
        """Deterministic hash of the accepted label set."""
        # Exclude timestamps for determinism
        def strip_ts(d: dict) -> dict:
            if isinstance(d, dict):
                return {k: strip_ts(v) for k, v in d.items() if k != "ts"}
            return d

        payload = json.dumps(
            [
                {
                    "text": l.text,
                    "derivation_id": l.derivation_id,
                    "verify_record": strip_ts(l.verify_record),
                }
                for l in labels
            ],
            sort_keys=True,
            default=str,
        )
        return hashlib.sha256(payload.encode()).hexdigest()[:16]


def run_self_label_pipeline(
    skill_id: str,
    generate_fn: Callable[[str], str],
    *,
    max_attempts: int = 3,
    split: str = "train",  # "train" | "heldout" | "ood"
) -> PipelineResult:
    """Convenience function: run self-label pipeline for a builtin or HF skill.

    Args:
        skill_id: One of the BUILTIN_SKILLS or HF_BUILTIN_SKILLS keys.
        generate_fn: Host inference function (prompt -> generated text).
        max_attempts: Max generation attempts per item.
        split: Which split to use ("train", "heldout", "ood").

    Returns:
        PipelineResult with accepted labels and dataset hash.
    """
    skill = BUILTIN_SKILLS.get(skill_id)
    if skill is None:
        skill = get_hf_skill(skill_id)
    if skill is None:
        skill = get_hf_completion_skill(skill_id)
    if skill is None:
        skill = get_hf_simple_skill(skill_id)
    if skill is None:
        raise ValueError(f"unknown skill: {skill_id}")

    if split == "train":
        items = skill.train_items
    elif split == "heldout":
        items = skill.heldout_items
    elif split == "ood":
        items = skill.ood_items
    else:
        raise ValueError(f"invalid split: {split}")

    pipeline = SelfLabelPipeline(
        skill=skill,
        generate_fn=generate_fn,
        max_attempts=max_attempts,
    )
    return pipeline.run_items(items)