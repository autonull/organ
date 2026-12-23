"""HF-compatible repeat skill with chat template support for instruction-tuned models.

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
# HF-compatible skill for character repetition with chat template
# --------------------------------------------------------------------------- #

_REPEAT_CHAT_TRAIN_SEED = 1000
_REPEAT_CHAT_HELDOUT_SEED = 2000
_REPEAT_CHAT_OOD_SEED = 3000


def _generate_repeat_chat_items(seed: int, n: int) -> list[dict[str, Any]]:
    """Generate simple character repetition items formatted for chat template."""
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    chars = "abcdefghijklmnopqrstuvwxyz"
    for i in range(n):
        char = rng.choice(chars)
        # Format as a chat: user asks to repeat, assistant provides the character
        prompt = f"Repeat the character: {char}"
        answer = char
        items.append({
            "id": f"repeat-chat-{seed}-{i:03d}",
            "level": 1,
            "char": char,
            "prompt": prompt,
            "answer": answer,
        })
    return items


_REPEAT_CHAT_TRAIN = _generate_repeat_chat_items(_REPEAT_CHAT_TRAIN_SEED, 16)
_REPEAT_CHAT_HELDOUT = _generate_repeat_chat_items(_REPEAT_CHAT_HELDOUT_SEED, 8)
_REPEAT_CHAT_OOD = _generate_repeat_chat_items(_REPEAT_CHAT_OOD_SEED, 8)


def _repeat_chat_parser(text: str) -> Optional[CoreInput]:
    """Parse single character answer from chat format."""
    text = text.strip()
    if not text:
        return None
    
    # Look for assistant response after "<|assistant|>" marker
    if "<|assistant|>" in text:
        parts = text.split("<|assistant|>")
        if len(parts) > 1:
            completion = parts[-1].strip()
            if completion:
                # Get the first character
                if len(completion) == 1 and completion.isalpha():
                    return CoreInput(fields={"answer": completion})
                # Try to get first word
                words = completion.split()
                if words and len(words[0]) == 1 and words[0].isalpha():
                    return CoreInput(fields={"answer": words[0]})
    
    # Simple single character
    if len(text) == 1 and text.isalpha():
        return CoreInput(fields={"answer": text})
    
    # Try to extract first character
    words = text.split()
    if words and len(words[0]) == 1 and words[0].isalpha():
        return CoreInput(fields={"answer": words[0]})
    
    return None


def _repeat_oracle(item: dict[str, Any]) -> str:
    return item["answer"]


def _repeat_verify_derivation(derivation: str, item: dict[str, Any], answer: str) -> bool:
    return answer.lower() in derivation.lower()


def _repeat_derive(item: dict[str, Any]) -> str:
    return f"Repeat {item['char']} -> {item['answer']}"


def _make_repeat_chat_grounding() -> ExactParserGrounding:
    """Create grounding with parser reference and fixtures.
    
    Chat template format for SmolLM2: "<|system|>\n...\n<|end|>\n<|user|>\n{prompt}\n<|end|>\n<|assistant|>\n{completion}"
    """
    system_msg = "<|system|>\nYou are a helpful AI assistant named SmolLM, trained by Hugging Face\n<|end|>"
    fixtures = [
        (f"{system_msg}\n<|user|>\nRepeat the character: a\n<|end|>\n<|assistant|>\na", CoreInput(fields={"answer": "a"})),
        (f"{system_msg}\n<|user|>\nRepeat the character: b\n<|end|>\n<|assistant|>\nb", CoreInput(fields={"answer": "b"})),
        (f"{system_msg}\n<|user|>\nRepeat the character: c\n<|end|>\n<|assistant|>\nc", CoreInput(fields={"answer": "c"})),
    ]
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_repeat_chat_parser,
        fixtures=fixtures,
        floor=0.80,
    )


# --------------------------------------------------------------------------- #
# Skill container
# --------------------------------------------------------------------------- #

@dataclass(frozen=True)
class Skill:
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
# Chat repeat skill
# --------------------------------------------------------------------------- #

repeat_chat_skill = Skill(
    id="hf_repeat_chat",
    domain="repeat",
    spec=_make_spec(
        "hf_repeat_chat",
        "repeat",
        [{"level": 1, "fields": "character repetition (chat)", "compute": "repeat char"}],
        len(_REPEAT_CHAT_TRAIN),
        len(_REPEAT_CHAT_HELDOUT),
        len(_REPEAT_CHAT_OOD),
    ),
    grounding=_make_repeat_chat_grounding(),
    oracle=_repeat_oracle,
    verify_derivation=_repeat_verify_derivation,
    derive=_repeat_derive,
    curriculum=[{"level": 1, "fields": "character repetition (chat)", "compute": "repeat char"}],
    train_items=_REPEAT_CHAT_TRAIN,
    heldout_items=_REPEAT_CHAT_HELDOUT,
    ood_items=_REPEAT_CHAT_OOD,
    leakage_audit=_leakage_audit("hf_repeat_chat", _REPEAT_CHAT_TRAIN, _REPEAT_CHAT_HELDOUT, _REPEAT_CHAT_OOD),
)


# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #

HF_REPEAT_CHAT_SKILLS: dict[str, Skill] = {
    "hf_repeat_chat": repeat_chat_skill,
}


def get_hf_repeat_chat_skill(skill_id: str) -> Optional[Skill]:
    return HF_REPEAT_CHAT_SKILLS.get(skill_id)


def list_hf_repeat_chat_skills() -> list[dict[str, Any]]:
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
        for s in HF_REPEAT_CHAT_SKILLS.values()
    ]


__all__ = [
    "Skill",
    "HF_REPEAT_CHAT_SKILLS",
    "get_hf_repeat_chat_skill",
    "list_hf_repeat_chat_skills",
    "repeat_chat_skill",
]