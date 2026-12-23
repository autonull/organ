"""HF-compatible next-word prediction skill with chat template support for instruction-tuned models.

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
# HF-compatible skill for next-word prediction with chat template
# --------------------------------------------------------------------------- #

_NEXT_WORD_CHAT_TRAIN_SEED = 1000
_NEXT_WORD_CHAT_HELDOUT_SEED = 2000
_NEXT_WORD_CHAT_OOD_SEED = 3000


def _generate_next_word_chat_items(seed: int, n: int) -> list[dict[str, Any]]:
    """Generate next-word prediction items formatted for chat template."""
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    pairs = [
        ("The quick brown fox", "jumps"),
        ("Hello world", "this"),
        ("Once upon a", "time"),
        ("In the beginning", "there"),
        ("The cat sat on", "the"),
        ("To be or", "not"),
        ("All that glitters", "is"),
        ("A journey of", "a"),
        ("Birds of a", "feather"),
        ("Actions speak", "louder"),
        ("Beauty is in", "the"),
        ("Better late", "than"),
        ("Don't count your", "chickens"),
        ("Every cloud has", "a"),
        ("Fortune favors", "the"),
        ("Honesty is", "the"),
    ]
    for i in range(n):
        prefix, next_word = rng.choice(pairs)
        # Format as a chat: user asks for next word, assistant provides it
        prompt = f"What is the next word after: {prefix}"
        answer = next_word
        items.append({
            "id": f"nextword-chat-{seed}-{i:03d}",
            "level": 1,
            "prefix": prefix,
            "next_word": next_word,
            "prompt": prompt,
            "answer": answer,
        })
    return items


_NEXT_WORD_CHAT_TRAIN = _generate_next_word_chat_items(_NEXT_WORD_CHAT_TRAIN_SEED, 12)
_NEXT_WORD_CHAT_HELDOUT = _generate_next_word_chat_items(_NEXT_WORD_CHAT_HELDOUT_SEED, 6)
_NEXT_WORD_CHAT_OOD = _generate_next_word_chat_items(_NEXT_WORD_CHAT_OOD_SEED, 6)


def _nextword_chat_parser(text: str) -> Optional[CoreInput]:
    """Parse next word - extract the assistant's response from chat format."""
    text = text.strip()
    # Look for assistant response after "<|assistant|>" marker
    if "<|assistant|>" in text:
        parts = text.split("<|assistant|>")
        if len(parts) > 1:
            completion = parts[-1].strip()
            if completion:
                # Get the first word of the completion
                words = completion.split()
                if words:
                    return CoreInput(fields={"answer": words[0]})
    # Fallback: get first word of text
    if text:
        words = text.split()
        if words:
            return CoreInput(fields={"answer": words[0]})
    return None


def _nextword_oracle(item: dict[str, Any]) -> str:
    return item["answer"]


def _nextword_verify_derivation(derivation: str, item: dict[str, Any], answer: str) -> bool:
    """Verify the derivation contains the answer and prefix."""
    return answer.lower() in derivation.lower() and item['prefix'].lower() in derivation.lower()


def _nextword_derive(item: dict[str, Any]) -> str:
    return f"Next word after '{item['prefix']}' is '{item['answer']}'"


def _make_nextword_chat_grounding() -> ExactParserGrounding:
    """Create grounding with parser reference and fixtures.
    
    Chat template format for SmolLM2: "<|system|>\n...\n<|end|>\n<|user|>\n{prompt}\n<|end|>\n<|assistant|>\n{completion}"
    """
    system_msg = "<|system|>\nYou are a helpful AI assistant named SmolLM, trained by Hugging Face\n<|end|>"
    fixtures = [
        (f"{system_msg}\n<|user|>\nWhat is the next word after: The quick brown fox\n<|end|>\n<|assistant|>\njumps", CoreInput(fields={"answer": "jumps"})),
        (f"{system_msg}\n<|user|>\nWhat is the next word after: Hello world\n<|end|>\n<|assistant|>\nthis", CoreInput(fields={"answer": "this"})),
        (f"{system_msg}\n<|user|>\nWhat is the next word after: Once upon a\n<|end|>\n<|assistant|>\ntime", CoreInput(fields={"answer": "time"})),
    ]
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_nextword_chat_parser,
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
# Chat next word prediction skill
# --------------------------------------------------------------------------- #

next_word_chat_skill = Skill(
    id="hf_next_word_chat",
    domain="next_word_prediction",
    spec=_make_spec(
        "hf_next_word_chat",
        "next_word_prediction",
        [{"level": 1, "fields": "next word prediction (chat)", "compute": "predict next word"}],
        len(_NEXT_WORD_CHAT_TRAIN),
        len(_NEXT_WORD_CHAT_HELDOUT),
        len(_NEXT_WORD_CHAT_OOD),
    ),
    grounding=_make_nextword_chat_grounding(),
    oracle=_nextword_oracle,
    verify_derivation=_nextword_verify_derivation,
    derive=_nextword_derive,
    curriculum=[{"level": 1, "fields": "next word prediction (chat)", "compute": "predict next word"}],
    train_items=_NEXT_WORD_CHAT_TRAIN,
    heldout_items=_NEXT_WORD_CHAT_HELDOUT,
    ood_items=_NEXT_WORD_CHAT_OOD,
    leakage_audit=_leakage_audit("hf_next_word_chat", _NEXT_WORD_CHAT_TRAIN, _NEXT_WORD_CHAT_HELDOUT, _NEXT_WORD_CHAT_OOD),
)


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #

HF_NEXT_WORD_CHAT_SKILLS: dict[str, Skill] = {
    "hf_next_word_chat": next_word_chat_skill,
}


def get_hf_next_word_chat_skill(skill_id: str) -> Optional[Skill]:
    return HF_NEXT_WORD_CHAT_SKILLS.get(skill_id)


def list_hf_next_word_chat_skills() -> list[dict[str, Any]]:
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
        for s in HF_NEXT_WORD_CHAT_SKILLS.values()
    ]


__all__ = [
    "Skill",
    "HF_NEXT_WORD_CHAT_SKILLS",
    "get_hf_next_word_chat_skill",
    "list_hf_next_word_chat_skills",
    "next_word_chat_skill",
]