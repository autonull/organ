"""Multi-token GSM8K rationale skill (TODO8 T4-BOLD stretch / strategic Bet A).

Full official GSM8K test (1,319 items) with multi-token rationale targets
(calculator annotations stripped, ending with `The answer is <number>.`),
parsed by final-number exact match. Used only under a separate pre-registration
after the BBH generative-steering primary gate.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from typing import Any, Optional

from datasets import load_dataset

from organforge.bus.schemas import DataSource, Grounding, SkillSpec
from organforge.grounding.exact_parser import CoreInput, ExactParserGrounding
from organforge.skills.hf_instruct import Skill

_CORE_SPLITS = ("train", "dev", "confirmation", "fresh_ood")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _clean_rationale(raw: str, final: str) -> str:
    body = re.sub(r"<<[^<>]*>>", "", raw).split("####")[0].strip()
    body = re.sub(r"\s+", " ", body)
    return f"{body}\nThe answer is {final}."


def _answer_parser(text: str) -> Optional[CoreInput]:
    m = re.findall(r"The answer is\s*(-?\d+(?:\.\d+)?)", text, re.IGNORECASE)
    if not m:
        m = re.findall(r"(?<![A-Za-z0-9])(-?\d+(?:\.\d+)?)(?![A-Za-z0-9])", text)
    return CoreInput(fields={"answer": m[-1]}) if m else None


def _audit(items: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    ids = {k: {str(it["id"]) for it in items[k]} for k in _CORE_SPLITS}
    hashes = {
        k: {hashlib.sha256(_norm(str(it["content"])).encode()).hexdigest()
            for it in items[k]}
        for k in _CORE_SPLITS
    }
    overlap = {}
    for i, a in enumerate(_CORE_SPLITS):
        for b in _CORE_SPLITS[i + 1:]:
            overlap[f"{a}_{b}_id"] = sorted(ids[a] & ids[b])
            overlap[f"{a}_{b}_content"] = sorted(hashes[a] & hashes[b])
    total = sum(len(v) for v in overlap.values())
    return {
        "core_splits": list(_CORE_SPLITS),
        "split_overlaps": overlap,
        "total_split_overlap": total,
        "leakage_free": total == 0,
    }


def _build(skill_id: str, fewshot: bool = False) -> Skill:
    train_raw = load_dataset("openai/gsm8k", "main", split="train")
    test_raw = load_dataset("openai/gsm8k", "main", split="test")

    def rows(ds, prefix):
        out = []
        for i, r in enumerate(ds):
            m = re.search(r"####\s*([^\s]+)", r["answer"])
            if not m:
                continue
            final = m.group(1).replace(",", "")
            out.append({
                "id": f"{prefix}-{i:05d}",
                "content": r["question"],
                "question": r["question"],
                "final_answer": final,
                "answer": _clean_rationale(r["answer"], final),
                "raw_solution": r["answer"],
            })
        return out

    train_rows = rows(train_raw, "gsm8k-train")
    test_rows = rows(test_raw, "gsm8k-test")
    rng = random.Random(8101)
    rng.shuffle(train_rows)
    rng2 = random.Random(8102)
    rng2.shuffle(test_rows)
    splits = {
        "train": train_rows[:512],
        "dev": train_rows[512:640],
        "confirmation": test_rows[:128],
        "fresh_ood": test_rows[128:256],
        "full_test": test_rows,
    }
    audit = _audit(splits)
    spec = SkillSpec(
        id=skill_id,
        domain="gsm8k_rationale",
        core_impl="multi_token_rationale",
        grounding=Grounding(mode="exact_parser", parser_ref="parser", floor=0.90),
        curriculum={"levels": [{"level": 1, "fields": "grade_school_math",
                                "compute": "multi-token rationale + final number"}]},
        data_source=DataSource(
            kind="public",
            ref="openai/gsm8k:main",
            leakage_audit=audit,
            provenance="official public split; calculator annotations removed",
        ),
        target={"format": "multi-token reasoning ending with The answer is <number>."},
        gates={
            "grounding_panel": "N/N exact_parser",
            "leakage": "id/content overlap across frozen splits == 0",
        },
    )
    fixtures = [
        ("2 + 2 = 4.\nThe answer is 4.", CoreInput(fields={"answer": "4"})),
        ("The answer is 72.", CoreInput(fields={"answer": "72"})),
    ]
    grounding = ExactParserGrounding(
        mode="exact_parser", parser_ref=_answer_parser,
        fixtures=fixtures, floor=0.90,
    )
    def prompt_of(it):
        return (
            "Solve the problem step by step and finish with 'The answer is <number>.'\n"
            f"{it['question'].strip()}\nSolution:"
        )

    for key in splits:
        for it in splits[key]:
            it["prompt"] = prompt_of(it)

    if fewshot:
        prefix = "\n\n".join(
            f"Example:\n{it['question']}\n{it['answer']}"
            for it in splits["train"][:2]
        ) + "\n\n"
        for key in splits:
            splits[key] = [{**it, "prompt": prefix + it["prompt"]} for it in splits[key]]

    skill = Skill(
        id=skill_id,
        domain="gsm8k_rationale",
        spec=spec,
        grounding=grounding,
        oracle=lambda it: str(it["final_answer"]),
        verify_derivation=lambda derivation, it, ans: (
            derivation.strip().endswith(f"The answer is {ans}.")
        ),
        derive=lambda it: it["answer"],
        curriculum=spec.curriculum["levels"],
        train_items=splits["train"],
        heldout_items=splits["dev"],
        ood_items=splits["fresh_ood"],
        leakage_audit=audit,
    )
    object.__setattr__(skill, "confirmation_items", splits["confirmation"])
    object.__setattr__(skill, "fresh_ood_items", splits["fresh_ood"])
    object.__setattr__(skill, "full_test_items", splits["full_test"])
    object.__setattr__(skill, "split_hashes", {
        k: hashlib.sha256(json.dumps(v, sort_keys=True).encode()).hexdigest()
        for k, v in splits.items()
    })
    object.__setattr__(skill, "answer_format", "multi-token reasoning ending with The answer is <number>.")
    return skill


gsm8k_rationale_skill = _build("hf_public_gsm8k_rationale_instruct")
gsm8k_rationale_fewshot_skill = _build(
    "hf_public_gsm8k_rationale_fewshot_instruct", fewshot=True
)
RATIONALE_SKILLS = {
    gsm8k_rationale_skill.id: gsm8k_rationale_skill,
    gsm8k_rationale_fewshot_skill.id: gsm8k_rationale_fewshot_skill,
}


def get_hf_gsm8k_rationale_skill(skill_id: str) -> Optional[Skill]:
    return RATIONALE_SKILLS.get(skill_id)


__all__ = [
    "RATIONALE_SKILLS",
    "get_hf_gsm8k_rationale_skill",
    "gsm8k_rationale_skill",
    "gsm8k_rationale_fewshot_skill",
]
