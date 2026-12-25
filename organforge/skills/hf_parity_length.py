"""Length-extrapolation parity family (TODO7 R4).

Train on short strings (L<=4: lengths 3/4), test fresh OOD on long strings
in two length bands (L8: 7/8/9; L16: 15/16/17), balanced even/odd within
each band. Answers follow the verified word-length parity format:
A = even letter count, B = odd letter count.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from dataclasses import dataclass
from typing import Any, Callable, Optional

from organforge.bus.schemas import DataSource, Grounding, SkillSpec
from organforge.grounding.exact_parser import CoreInput, ExactParserGrounding
from organforge.skills.hf_instruct import Skill

_ONSETS = "bcdfghjklmnpqrstvwxz"
_VOWELS = "aeiou"
_CODAS = "bdgklmnprstxz"


def _syllable(rng: random.Random) -> str:
    return rng.choice(_ONSETS) + rng.choice(_VOWELS) + (
        rng.choice(_CODAS) if rng.random() < 0.45 else ""
    )


def _word_of_length(rng: random.Random, length: int) -> str:
    while True:
        out = ""
        while len(out) < length:
            out += _syllable(rng)
        if len(out) == length:
            return out


def _existing_inventory() -> set[str]:
    from organforge.skills.hf_instruct import HF_INSTRUCT_SKILLS

    used: set[str] = set()
    for skill in HF_INSTRUCT_SKILLS.values():
        for split in (skill.train_items, skill.heldout_items, skill.ood_items):
            for item in split:
                if "word" in item:
                    used.add(str(item["word"]).lower())
    return used


def _make_words(seed: int, counts: list[tuple[int, int]], used: set[str]) -> list[tuple[str, int]]:
    rng = random.Random(seed)
    out: list[tuple[str, int]] = []
    for length, n in counts:
        got = 0
        while got < n:
            w = _word_of_length(rng, length)
            if w in used:
                continue
            used.add(w)
            out.append((w, length))
            got += 1
    rng.shuffle(out)
    return out


def _build_items(
    prefix: str, seed: int, band: str, counts: list[tuple[int, int]],
    used: set[str],
) -> list[dict[str, Any]]:
    rows = _make_words(seed, counts, used)
    return [
        {
            "id": f"parity-len-{prefix}-{i:03d}",
            "level": 1,
            "word": w,
            "length": length,
            "category": band,
            "prompt": (
                f"Word: {w}. If the word has an even number of letters "
                "answer A; if it has an odd number of letters answer B. "
                "Answer with one letter."
            ),
            "answer": "A" if length % 2 == 0 else "B",
        }
        for i, (w, length) in enumerate(rows)
    ]


def _audit(train: list, dev: list, ood8: list, ood16: list) -> dict[str, Any]:
    splits = {
        "train": train, "dev": dev, "fresh_ood_8": ood8, "fresh_ood_16": ood16,
    }
    words = {k: {it["word"] for it in v} for k, v in splits.items()}
    ids = {k: {it["id"] for it in v} for k, v in splits.items()}
    keys = list(splits)
    overlaps: dict[str, list[str]] = {}
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            overlaps[f"{a}_{b}_word"] = sorted(words[a] & words[b])
            overlaps[f"{a}_{b}_id"] = sorted(ids[a] & ids[b])
    total = sum(len(v) for v in overlaps.values())
    return {
        "skill_id": "hf_parity_length_extrapolate_instruct",
        "split_overlaps": overlaps,
        "total_split_overlap": total,
        "leakage_free": total == 0,
    }


def _parser(text: str) -> Optional[CoreInput]:
    m = re.search(r"(?<![A-Za-z])([AB])(?![A-Za-z])", text)
    return CoreInput(fields={"answer": m.group(1)}) if m else None


def _grounding() -> ExactParserGrounding:
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=_parser,
        fixtures=[
            ("A", CoreInput(fields={"answer": "A"})),
            ("The answer is B.", CoreInput(fields={"answer": "B"})),
        ],
        floor=0.90,
    )


def _make_skill() -> Skill:
    used = _existing_inventory()
    train = _build_items("train", 15001, "L4", [(4, 32), (3, 32)], used)
    dev = _build_items("dev", 15002, "L4", [(4, 16), (3, 16)], used)
    ood8 = _build_items("ood8", 15003, "L8", [(8, 32), (7, 16), (9, 16)], used)
    ood16 = _build_items("ood16", 15004, "L16", [(16, 32), (15, 16), (17, 16)], used)
    audit = _audit(train, dev, ood8, ood16)
    spec = SkillSpec(
        id="hf_parity_length_extrapolate_instruct",
        domain="parity_length_extrapolate",
        core_impl="exact_parser",
        grounding=Grounding(mode="exact_parser", parser_ref="parser", floor=0.90),
        curriculum={
            "levels": [
                {"level": 1, "fields": "short word length parity", "compute": "L<=4"},
                {"level": 2, "fields": "long word length parity", "compute": "L8/L16 OOD"},
            ]
        },
        data_source=DataSource(
            kind="synthetic",
            ref="builtin:hf_parity_length_extrapolate_instruct",
            leakage_audit=audit,
            provenance="0 human labels; deterministic syllable generator",
        ),
        target={"format": "grounded CoreInput + oracle answer + derivation"},
        gates={
            "grounding_panel": "N/N exact_parser",
            "oracle_independent": True,
            "leakage": "word/id overlap across splits == 0",
        },
    )
    skill = Skill(
        id=spec.id,
        domain=spec.domain,
        spec=spec,
        grounding=_grounding(),
        oracle=lambda it: str(it["answer"]),
        verify_derivation=lambda d, it, ans: ans in d and str(it["length"]) in d,
        derive=lambda it: f"{it['word']} has {it['length']} letters: answer {it['answer']}.",
        curriculum=spec.curriculum["levels"],
        train_items=train,
        heldout_items=dev,
        ood_items=ood8 + ood16,
        leakage_audit=audit,
    )
    object.__setattr__(skill, "fresh_ood_8", ood8)
    object.__setattr__(skill, "fresh_ood_16", ood16)
    return skill


parity_length_extrapolate_skill = _make_skill()

HF_PARITY_LENGTH_SKILLS: dict[str, Skill] = {
    parity_length_extrapolate_skill.id: parity_length_extrapolate_skill,
}


def get_hf_parity_length_skill(skill_id: str) -> Optional[Skill]:
    return HF_PARITY_LENGTH_SKILLS.get(skill_id)


def list_hf_parity_length_skills() -> list[dict[str, Any]]:
    s = parity_length_extrapolate_skill
    return [{
        "id": s.id,
        "domain": s.domain,
        "n_train": len(s.train_items),
        "n_dev": len(s.heldout_items),
        "n_ood_8": len(s.fresh_ood_8),
        "n_ood_16": len(s.fresh_ood_16),
        "leakage_free": s.leakage_audit["leakage_free"],
    }]


__all__ = [
    "HF_PARITY_LENGTH_SKILLS",
    "get_hf_parity_length_skill",
    "list_hf_parity_length_skills",
    "parity_length_extrapolate_skill",
]
