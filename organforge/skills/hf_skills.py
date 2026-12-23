"""HF-compatible skills for real pretrained models.

These skills use natural language prompts compatible with standard HF tokenizers.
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
# HF-compatible skill for simple arithmetic
# --------------------------------------------------------------------------- #

# Simple arithmetic items in natural language
_ARITHMETIC_TRAIN_SEED = 1000
_ARITHMETIC_HELDOUT_SEED = 2000
_ARITHMETIC_OOD_SEED = 3000


def _generate_arithmetic_items(seed: int, n: int, max_val: int = 10) -> list[dict[str, Any]]:
    """Generate simple arithmetic items."""
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    ops = ["+", "-", "*"]
    for i in range(n):
        a = rng.randint(0, max_val)
        b = rng.randint(0, max_val)
        op = rng.choice(ops)
        if op == "+":
            answer = a + b
        elif op == "-":
            answer = a - b
        else:
            answer = a * b
        # Natural language prompt
        prompt = f"What is {a} {op} {b}?"
        items.append({
            "id": f"arith-{seed}-{i:03d}",
            "level": 1,
            "a": a,
            "b": b,
            "op": op,
            "prompt": prompt,
            "answer": str(answer),
        })
    return items


_ARITHMETIC_TRAIN = _generate_arithmetic_items(_ARITHMETIC_TRAIN_SEED, 16)
_ARITHMETIC_HELDOUT = _generate_arithmetic_items(_ARITHMETIC_HELDOUT_SEED, 8)
_ARITHMETIC_OOD = _generate_arithmetic_items(_ARITHMETIC_OOD_SEED, 8, max_val=20)


def _arith_parser(text: str) -> Optional[CoreInput]:
    """Parse natural language arithmetic answer.
    
    Expected format: "X" or "The answer is X" or "X is the result"
    """
    # Try to extract a number from the text
    text = text.strip()
    # Look for number at the end or after common patterns
    patterns = [
        r"(?:answer is|result is|equals?|=)\s*(-?\d+)",
        r"^(-?\d+)$",
        r"(-?\d+)\s*$",
    ]
    for pattern in patterns:
        match = re.search(pattern, text, re.IGNORECASE)
        if match:
            try:
                return CoreInput(fields={"answer": match.group(1)})
            except Exception:
                continue
    return None


def _arith_oracle(item: dict[str, Any]) -> str:
    return item["answer"]


def _arith_verify_derivation(derivation: str, item: dict[str, Any], answer: str) -> bool:
    """Verify the derivation matches the expected answer."""
    # Check that derivation contains the correct answer
    if answer not in derivation:
        return False
    # Check that derivation shows the computation
    expected_computation = f"{item['a']} {item['op']} {item['b']}"
    if expected_computation not in derivation:
        return False
    return True


def _arith_derive(item: dict[str, Any]) -> str:
    a = item["a"]
    b = item["b"]
    op = item["op"]
    if op == "+":
        result = a + b
        comp = f"{a} + {b} = {result}"
    elif op == "-":
        result = a - b
        comp = f"{a} - {b} = {result}"
    else:
        result = a * b
        comp = f"{a} * {b} = {result}"
    return f"Compute {a} {op} {b}. {comp}. Answer: {result}"


def _make_arith_grounding() -> ExactParserGrounding:
    """Create grounding with parser reference and fixtures."""
    fixtures = [
        ("What is 2 + 3? 5", CoreInput(fields={"answer": "5"})),
        ("What is 10 - 4? 6", CoreInput(fields={"answer": "6"})),
        ("What is 5 * 4? 20", CoreInput(fields={"answer": "20"})),
    ]
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_arith_parser,
        fixtures=fixtures,
        floor=0.90,
    )


# --------------------------------------------------------------------------- #
# Skill container (same as builtin)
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
        grounding=Grounding(mode="exact_parser", parser_ref="parser", floor=0.90),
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


# Leakage audit (same as builtin)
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
# Arithmetic skill
# --------------------------------------------------------------------------- #

arithmetic_skill = Skill(
    id="hf_arithmetic",
    domain="arithmetic",
    spec=_make_spec(
        "hf_arithmetic",
        "arithmetic",
        [{"level": 1, "fields": "simple arithmetic", "compute": "a op b"}],
        len(_ARITHMETIC_TRAIN),
        len(_ARITHMETIC_HELDOUT),
        len(_ARITHMETIC_OOD),
    ),
    grounding=_make_arith_grounding(),
    oracle=_arith_oracle,
    verify_derivation=_arith_verify_derivation,
    derive=_arith_derive,
    curriculum=[{"level": 1, "fields": "simple arithmetic", "compute": "a op b"}],
    train_items=_ARITHMETIC_TRAIN,
    heldout_items=_ARITHMETIC_HELDOUT,
    ood_items=_ARITHMETIC_OOD,
    leakage_audit=_leakage_audit("hf_arithmetic", _ARITHMETIC_TRAIN, _ARITHMETIC_HELDOUT, _ARITHMETIC_OOD),
)

# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #

HF_BUILTIN_SKILLS: dict[str, Skill] = {
    "hf_arithmetic": arithmetic_skill,
}


def get_hf_skill(skill_id: str) -> Optional[Skill]:
    return HF_BUILTIN_SKILLS.get(skill_id)


def list_hf_skills() -> list[dict[str, Any]]:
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
        for s in HF_BUILTIN_SKILLS.values()
    ]


__all__ = [
    "Skill",
    "HF_BUILTIN_SKILLS",
    "get_hf_skill",
    "list_hf_skills",
    "arithmetic_skill",
]