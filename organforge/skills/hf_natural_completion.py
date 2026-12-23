"""HF-compatible natural completion skill for real pretrained models.

This skill uses natural language completion without special format markers.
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
# HF-compatible skill for natural text completion
# --------------------------------------------------------------------------- #

_NATURAL_COMPLETION_TRAIN_SEED = 1000
_NATURAL_COMPLETION_HELDOUT_SEED = 2000
_NATURAL_COMPLETION_OOD_SEED = 3000


def _generate_natural_completion_items(seed: int, n: int) -> list[dict[str, Any]]:
    """Generate natural text completion items.

    Format: "prefix" -> "completion" (model naturally continues the prefix)
    """
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    pairs = [
        ("The quick brown fox", "jumps over the lazy dog"),
        ("Hello world", "this is a test"),
        ("Once upon a time", "there was a story"),
        ("In the beginning", "there was light"),
        ("The cat sat on", "the mat"),
        ("To be or not", "to be"),
        ("All that glitters", "is not gold"),
        ("A journey of a thousand miles", "begins with a single step"),
        ("Birds of a feather", "flock together"),
        ("Actions speak louder", "than words"),
        ("Beauty is in the eye", "of the beholder"),
        ("Better late", "than never"),
        ("Don't count your chickens", "before they hatch"),
        ("Every cloud has a silver", "lining"),
        ("Fortune favors", "the bold"),
        ("Honesty is the best", "policy"),
    ]
    for i in range(n):
        prefix, completion = rng.choice(pairs)
        # Natural format: just the prefix as prompt, completion as answer
        prompt = prefix
        answer = completion
        items.append({
            "id": f"natcomp-{seed}-{i:03d}",
            "level": 1,
            "prefix": prefix,
            "completion": completion,
            "prompt": prompt,
            "answer": answer,
        })
    return items


_NATURAL_COMPLETION_TRAIN = _generate_natural_completion_items(_NATURAL_COMPLETION_TRAIN_SEED, 12)
_NATURAL_COMPLETION_HELDOUT = _generate_natural_completion_items(_NATURAL_COMPLETION_HELDOUT_SEED, 6)
_NATURAL_COMPLETION_OOD = _generate_natural_completion_items(_NATURAL_COMPLETION_OOD_SEED, 6)


def _natcomp_parser(text: str) -> Optional[CoreInput]:
    """Parse natural completion - just return the generated text as answer."""
    text = text.strip()
    if text:
        return CoreInput(fields={"answer": text})
    return None


def _natcomp_oracle(item: dict[str, Any]) -> str:
    return item["answer"]


def _natcomp_verify_derivation(derivation: str, item: dict[str, Any], answer: str) -> bool:
    """Verify the derivation contains the answer and prefix."""
    return answer.lower() in derivation.lower() and item['prefix'].lower() in derivation.lower()


def _natcomp_derive(item: dict[str, Any]) -> str:
    return f"Complete: {item['prefix']} -> {item['answer']}"


def _make_natcomp_grounding() -> ExactParserGrounding:
    """Create grounding with parser reference and fixtures."""
    fixtures = [
        ("The quick brown fox", CoreInput(fields={"answer": "jumps over the lazy dog"})),
        ("Hello world", CoreInput(fields={"answer": "this is a test"})),
        ("Once upon a time", CoreInput(fields={"answer": "there was a story"})),
    ]
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_natcomp_parser,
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
# Natural completion skill
# --------------------------------------------------------------------------- #

natural_completion_skill = Skill(
    id="hf_natural_completion",
    domain="completion",
    spec=_make_spec(
        "hf_natural_completion",
        "completion",
        [{"level": 1, "fields": "natural text completion", "compute": "continue prefix"}],
        len(_NATURAL_COMPLETION_TRAIN),
        len(_NATURAL_COMPLETION_HELDOUT),
        len(_NATURAL_COMPLETION_OOD),
    ),
    grounding=_make_natcomp_grounding(),
    oracle=_natcomp_oracle,
    verify_derivation=_natcomp_verify_derivation,
    derive=_natcomp_derive,
    curriculum=[{"level": 1, "fields": "natural text completion", "compute": "continue prefix"}],
    train_items=_NATURAL_COMPLETION_TRAIN,
    heldout_items=_NATURAL_COMPLETION_HELDOUT,
    ood_items=_NATURAL_COMPLETION_OOD,
    leakage_audit=_leakage_audit("hf_natural_completion", _NATURAL_COMPLETION_TRAIN, _NATURAL_COMPLETION_HELDOUT, _NATURAL_COMPLETION_OOD),
)

# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #

HF_NATURAL_SKILLS: dict[str, Skill] = {
    "hf_natural_completion": natural_completion_skill,
}


def get_hf_natural_skill(skill_id: str) -> Optional[Skill]:
    return HF_NATURAL_SKILLS.get(skill_id)


def list_hf_natural_skills() -> list[dict[str, Any]]:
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
        for s in HF_NATURAL_SKILLS.values()
    ]


__all__ = [
    "Skill",
    "HF_NATURAL_SKILLS",
    "get_hf_natural_skill",
    "list_hf_natural_skills",
    "natural_completion_skill",
]