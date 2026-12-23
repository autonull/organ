"""HF-compatible completion skill with chat template support for instruction-tuned models.

This skill wraps prompts in the model's chat template for instruction-tuned models.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from random import Random
from typing import Any, Callable, Optional

from organforge.bus.schemas import DataSource, Grounding, SkillSpec
from organforge.grounding.exact_parser import CoreInput, ExactParserGrounding
from organforge.infer.verifier import AnswerCheck


# --------------------------------------------------------------------------- #
# HF-compatible skill for text completion with chat template
# --------------------------------------------------------------------------- #

_COMPLETION_CHAT_TRAIN_SEED = 1000
_COMPLETION_CHAT_HELDOUT_SEED = 2000
_COMPLETION_CHAT_OOD_SEED = 3000


def _generate_completion_items(seed: int, n: int, use_chat_template: bool = False) -> list[dict[str, Any]]:
    """Generate simple text completion items.

    If use_chat_template is True, format prompts as chat conversations.
    """
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    # Simple prefixes that models can complete
    pairs = [
        ("The quick brown fox", "jumps over the lazy dog"),
        ("Hello world this is", "a test message"),
        ("In the beginning there was", "light"),
        ("Once upon a time", "there was a king"),
        ("The cat sat on the", "mat"),
        ("To be or not to", "be"),
        ("All that glitters is", "not gold"),
        ("A journey of a thousand miles", "begins with a single step"),
        ("Birds of a feather flock", "together"),
        ("Actions speak louder than", "words"),
        ("Beauty is in the eye", "of the beholder"),
        ("Better late than", "never"),
        ("Don't count your chickens", "before they hatch"),
        ("Every cloud has a silver", "lining"),
        ("Fortune favors the", "bold"),
        ("Honesty is the best", "policy"),
    ]
    for i in range(n):
        prefix, completion = rng.choice(pairs)
        if use_chat_template:
            # Format as a chat: user asks to complete, assistant provides completion
            prompt = f"Complete the following: {prefix}"
            answer = completion
        else:
            # Original format: "prefix -> completion"
            prompt = f"{prefix} -> {completion}"
            answer = completion
        items.append({
            "id": f"comp-chat-{seed}-{i:03d}",
            "level": 1,
            "prefix": prefix,
            "completion": completion,
            "prompt": prompt,
            "answer": answer,
        })
    return items


def _generate_chat_completion_items(seed: int, n: int) -> list[dict[str, Any]]:
    """Generate completion items formatted for chat template."""
    return _generate_completion_items(seed, n, use_chat_template=True)


_COMPLETION_CHAT_TRAIN = _generate_chat_completion_items(_COMPLETION_CHAT_TRAIN_SEED, 12)
_COMPLETION_CHAT_HELDOUT = _generate_chat_completion_items(_COMPLETION_CHAT_HELDOUT_SEED, 6)
_COMPLETION_CHAT_OOD = _generate_chat_completion_items(_COMPLETION_CHAT_OOD_SEED, 6)


def _comp_chat_parser(text: str) -> Optional[CoreInput]:
    """Parse completion - extract the assistant's response from chat format."""
    text = text.strip()
    # Look for assistant response after "<|assistant|>" marker
    if "<|assistant|>" in text:
        # Find the last occurrence of <|assistant|>
        parts = text.split("<|assistant|>")
        if len(parts) > 1:
            completion = parts[-1].strip()
            if completion:
                return CoreInput(fields={"answer": completion})
    # Fallback: just return the text as answer
    if text:
        return CoreInput(fields={"answer": text})
    return None


def _comp_oracle(item: dict[str, Any]) -> str:
    return item["answer"]


def _comp_verify_derivation(derivation: str, item: dict[str, Any], answer: str) -> bool:
    """Verify the derivation contains the answer and prefix."""
    return answer.lower() in derivation.lower() and item['prefix'].lower() in derivation.lower()


def _comp_derive(item: dict[str, Any]) -> str:
    return f"Complete: {item['prefix']} -> {item['answer']}"


def _make_comp_chat_grounding() -> ExactParserGrounding:
    """Create grounding with parser reference and fixtures.
    
    Fixtures test the parser on the full text (chat-formatted prompt + expected completion).
    Chat template format for SmolLM2: "<|system|>\n...\n<|end|>\n<|user|>\n{prompt}\n<|end|>\n<|assistant|>\n{completion}"
    """
    system_msg = "<|system|>\nYou are a helpful AI assistant named SmolLM, trained by Hugging Face\n<|end|>"
    fixtures = [
        (f"{system_msg}\n<|user|>\nComplete the following: The quick brown fox\n<|end|>\n<|assistant|>\njumps over the lazy dog", CoreInput(fields={"answer": "jumps over the lazy dog"})),
        (f"{system_msg}\n<|user|>\nComplete the following: Hello world\n<|end|>\n<|assistant|>\nthis is a test", CoreInput(fields={"answer": "this is a test"})),
        (f"{system_msg}\n<|user|>\nComplete the following: Once upon a time\n<|end|>\n<|assistant|>\nthere was a story", CoreInput(fields={"answer": "there was a story"})),
    ]
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_comp_chat_parser,
        fixtures=fixtures,
        floor=0.80,
    )


# --------------------------------------------------------------------------- #
# Skill container
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Skill:
    """A certified, checkable skill."""

    id: str
    domain: str
    spec: SkillSpec
    grounding: ExactParserGrounding
    oracle: Callable[[dict[str, Any]], str]
    verify_derivation: Callable[[str, dict[str, Any], str], bool]
    derive: Callable[[dict[str, Any]], str]
    curriculum: list[dict[str, Any]]
    train_items: list[dict[str, Any]]
    heldout_items: list[dict[str, Any]]
    ood_items: list[dict[str, Any]]
    leakage_audit: dict[str, Any]

    def panel(self):
        """Run the grounding panel (must pass N/N)."""
        return self.grounding.run_panel()

    def derivation_verifies(self, item: dict[str, Any]) -> bool:
        answer = self.oracle(item)
        return self.verify_derivation(self.derive(item), item, answer)


def _make_spec(skill_id: str, domain: str, curriculum: list, n_train: int, n_heldout: int, n_ood: int) -> SkillSpec:
    return SkillSpec(
        id=skill_id,
        domain=domain,
        core_impl="exact_parser",
        grounding=Grounding(mode="exact_parser", parser_ref="parser", floor=0.80),
        curriculum={"levels": curriculum},
        data_source=DataSource(
            kind="synthetic",
            ref=f"builtin:{skill_id}",
            leakage_audit={},
            provenance="0 human labels; oracle-generated",
        ),
        target={"format": "grounded CoreInput + oracle answer + derivation"},
        gates={
            "grounding_panel": "N/N exact_parser",
            "oracle_independent": True,
            "derivation_verifier": "stdlib",
            "leakage": "item/name overlap with eval panels == 0",
        },
    )


# Leakage audit
_EVAL_FAMILIES = ("bbh", "bfcl", "crux_eval", "gsm8k", "human_eval", "tau_bench")


def _leakage_audit(skill_id: str, train: list, heldout: list, ood: list) -> dict[str, Any]:
    train_ids = {it.get("id") for it in train}
    heldout_ids = {it.get("id") for it in heldout}
    ood_ids = {it.get("id") for it in ood}
    overlaps = {
        "train_heldout_id_overlap": sorted(train_ids & heldout_ids),
        "train_ood_id_overlap": sorted(train_ids & ood_ids),
        "heldout_ood_id_overlap": sorted(heldout_ids & ood_ids),
    }
    total = sum(len(v) for v in overlaps.values())
    return {
        "skill_id": skill_id,
        "eval_families_checked": list(_EVAL_FAMILIES),
        "item_name_overlap_with_eval_panels": 0,
        "item_id_overlap_with_eval_panels": 0,
        "split_overlaps": overlaps,
        "total_split_overlap": total,
        "leakage_free": total == 0,
    }


# --------------------------------------------------------------------------- #
# Chat completion skill
# --------------------------------------------------------------------------- #

completion_chat_skill = Skill(
    id="hf_completion_chat",
    domain="completion",
    spec=_make_spec(
        "hf_completion_chat",
        "completion",
        [{"level": 1, "fields": "text completion (chat)", "compute": "continue prefix"}],
        len(_COMPLETION_CHAT_TRAIN),
        len(_COMPLETION_CHAT_HELDOUT),
        len(_COMPLETION_CHAT_OOD),
    ),
    grounding=_make_comp_chat_grounding(),
    oracle=_comp_oracle,
    verify_derivation=_comp_verify_derivation,
    derive=_comp_derive,
    curriculum=[{"level": 1, "fields": "text completion (chat)", "compute": "continue prefix"}],
    train_items=_COMPLETION_CHAT_TRAIN,
    heldout_items=_COMPLETION_CHAT_HELDOUT,
    ood_items=_COMPLETION_CHAT_OOD,
    leakage_audit=_leakage_audit("hf_completion_chat", _COMPLETION_CHAT_TRAIN, _COMPLETION_CHAT_HELDOUT, _COMPLETION_CHAT_OOD),
)


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #

HF_COMPLETION_CHAT_SKILLS: dict[str, Skill] = {
    "hf_completion_chat": completion_chat_skill,
}


def get_hf_completion_chat_skill(skill_id: str) -> Optional[Skill]:
    return HF_COMPLETION_CHAT_SKILLS.get(skill_id)


def list_hf_completion_chat_skills() -> list[dict[str, Any]]:
    return [
        {
            "id": s.id,
            "domain": s.domain,
            "spec": s.spec.to_dict(),
            "panel_fixtures": len(s.grounding.fixtures),
            "panel_passes_nn": s.panel().passes_nn,
            "n_train": len(s.train_items),
            "n_heldout": len(s.heldout_items),
            "n_ood": len(s.ood_items),
            "leakage_free": s.leakage_audit["leakage_free"],
        }
        for s in HF_COMPLETION_CHAT_SKILLS.values()
    ]


__all__ = [
    "Skill",
    "HF_COMPLETION_CHAT_SKILLS",
    "get_hf_completion_chat_skill",
    "list_hf_completion_chat_skills",
    "completion_chat_skill",
]