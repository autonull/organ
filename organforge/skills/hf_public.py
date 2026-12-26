"""Frozen public-benchmark slices as HF-compatible skills (TODO7 R2).

Each skill loads a frozen JSON inventory written by
``tools/build_public_slices.py``. Splits (train / dev / confirmation /
fresh_ood) are disjoint by id and normalized content hash.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any, Callable, Optional

from organforge.bus.schemas import DataSource, Grounding, SkillSpec
from organforge.grounding.exact_parser import CoreInput, ExactParserGrounding
from organforge.skills.hf_instruct import Skill

_DATA_DIR = Path(__file__).resolve().parent / "public_data"
_CORE_SPLITS = ("train", "dev", "confirmation", "fresh_ood")

_SST2_MAP = {0: "A", 1: "B"}
_AGNEWS_MAP = {0: "A", 1: "B", 2: "C", 3: "D"}
_TREC_MAP = {i: chr(ord("A") + i) for i in range(6)}
_DBPEDIA_MAP = {i: chr(ord("A") + i) for i in range(14)}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _audit(
    name: str,
    splits: dict[str, list[dict[str, Any]]],
    full_split_meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    core = {k: splits[k] for k in _CORE_SPLITS if k in splits}
    ids = {k: {it["id"] for it in v} for k, v in core.items()}
    hashes = {
        k: {
            hashlib.sha256(
                _normalize(it.get("content", it["prompt"])).encode()
            ).hexdigest()
            for it in v
        }
        for k, v in core.items()
    }
    keys = list(core)
    id_overlaps: dict[str, list[str]] = {}
    content_overlaps: dict[str, list[str]] = {}
    for i in range(len(keys)):
        for j in range(i + 1, len(keys)):
            a, b = keys[i], keys[j]
            id_overlaps[f"{a}_{b}_id_overlap"] = sorted(ids[a] & ids[b])
            content_overlaps[f"{a}_{b}_content_overlap"] = sorted(
                hashes[a] & hashes[b]
            )
    total = (
        sum(len(v) for v in id_overlaps.values())
        + sum(len(v) for v in content_overlaps.values())
    )
    return {
        "skill_id": name,
        "core_splits": keys,
        "split_overlaps": {**id_overlaps, **content_overlaps},
        "full_split_meta": full_split_meta or {},
        "total_split_overlap": total,
        "leakage_free": total == 0,
    }


def _load(name: str, answer_fn: Callable[[dict[str, Any]], str]) -> dict[str, Any]:
    payload = json.loads((_DATA_DIR / f"{name}.json").read_text())
    out = {}
    for split, rows in payload["splits"].items():
        items = []
        for row in rows:
            item = dict(row)
            item["answer"] = answer_fn(row)
            items.append(item)
        out[split] = items
    return {"meta": payload, "splits": out}


def _sst2_parser(text: str) -> Optional[CoreInput]:
    m = re.search(r"(?<![A-Za-z])([ABab])(?![A-Za-z])", text)
    return CoreInput(fields={"answer": m.group(1).upper()}) if m else None


def _agnews_parser(text: str) -> Optional[CoreInput]:
    m = re.search(r"(?<![A-Za-z])([ABCDabcd])(?![A-Za-z])", text)
    return CoreInput(fields={"answer": m.group(1).upper()}) if m else None


def _bool_parser(text: str) -> Optional[CoreInput]:
    m = re.search(r"\b(True|False)\b", text, re.IGNORECASE)
    if not m:
        return None
    return CoreInput(
        fields={"answer": "True" if m.group(1).lower() == "true" else "False"}
    )


def _letter_parser(text: str, count: int) -> Optional[CoreInput]:
    allowed = "".join(chr(ord("A") + i) for i in range(count))
    m = re.search(rf"(?<![A-Za-z])([{allowed}])(?![A-Za-z])", text.upper())
    return CoreInput(fields={"answer": m.group(1)}) if m else None


def _numeric_parser(text: str) -> Optional[CoreInput]:
    m = re.search(r"-?\d+(?:\.\d+)?", text.replace(",", ""))
    return CoreInput(fields={"answer": m.group(0)}) if m else None


def _grounding(parser, fixtures) -> ExactParserGrounding:
    return ExactParserGrounding(
        mode="exact_parser",
        parser_ref=parser,
        fixtures=fixtures,
        floor=0.90,
    )


def _spec(skill_id: str, domain: str, answer_format: str,
          source: str, audit: dict[str, Any]) -> SkillSpec:
    return SkillSpec(
        id=skill_id,
        domain=domain,
        core_impl="exact_parser",
        grounding=Grounding(mode="exact_parser", parser_ref="parser", floor=0.90),
        curriculum={
            "levels": [
                {"level": 1, "fields": domain, "compute": "public slice"}
            ]
        },
        data_source=DataSource(
            kind="public",
            ref=source,
            leakage_audit=audit,
            provenance="frozen public dataset slice; leakage audit 0",
        ),
        target={
            "format": answer_format,
            "adaptation": "prompt instructions disclose answer labels/letters",
        },
        gates={
            "grounding_panel": "N/N exact_parser",
            "oracle_independent": True,
            "leakage": "id/content overlap across frozen splits == 0",
        },
    )


def _make_skill(
    *,
    skill_id: str,
    domain: str,
    data_name: str,
    answer_fn,
    parser,
    fixtures,
    answer_format: str,
    derive_fn,
) -> Skill:
    payload = _load(data_name, answer_fn)
    splits = payload["splits"]
    meta = payload["meta"]
    items = {
        "train": splits["train"],
        "heldout": splits["dev"],
        "confirmation": splits["confirmation"],
        "fresh_ood": splits["fresh_ood"],
    }
    audit = _audit(skill_id, items, meta.get("full_split_meta"))
    spec = _spec(skill_id, domain, answer_format, meta["source"], audit)
    skill = Skill(
        id=skill_id,
        domain=domain,
        spec=spec,
        grounding=_grounding(parser, fixtures),
        oracle=lambda it: str(it["answer"]),
        verify_derivation=lambda derivation, it, ans: ans in derivation,
        derive=derive_fn,
        curriculum=spec.curriculum["levels"],
        train_items=splits["train"],
        heldout_items=splits["dev"],
        ood_items=splits["fresh_ood"],
        leakage_audit=audit,
    )
    object.__setattr__(skill, "confirmation_items", splits["confirmation"])
    object.__setattr__(skill, "fresh_ood_items", splits["fresh_ood"])
    object.__setattr__(skill, "full_test_items", splits.get("full_test", []))
    object.__setattr__(skill, "full_validation_items", splits.get("full_validation", []))
    object.__setattr__(skill, "split_hashes", meta.get("split_hashes", {}))
    object.__setattr__(skill, "full_split_meta", meta.get("full_split_meta", {}))
    object.__setattr__(skill, "answer_format", answer_format)
    return skill


def _fewshot_prefix(items: list[dict[str, Any]], n: int = 4) -> str:
    lines = [f"{it['prompt']} {it['answer']}" for it in items[:n]]
    return "Examples:\n" + "\n".join(lines) + "\n\n"


def _fewshot_variant(base: Skill, skill_id: str) -> Skill:
    prefix = _fewshot_prefix(base.train_items)
    def add(items):
        return [{**it, "prompt": prefix + it["prompt"]} for it in items]
    few = Skill(
        id=skill_id,
        domain=base.domain,
        spec=base.spec,
        grounding=base.grounding,
        oracle=base.oracle,
        verify_derivation=base.verify_derivation,
        derive=base.derive,
        curriculum=base.curriculum,
        train_items=add(base.train_items),
        heldout_items=add(base.heldout_items),
        ood_items=add(base.ood_items),
        leakage_audit=base.leakage_audit,
    )
    object.__setattr__(
        few, "confirmation_items",
        add(getattr(base, "confirmation_items", base.ood_items)),
    )
    object.__setattr__(
        few, "fresh_ood_items",
        add(getattr(base, "fresh_ood_items", base.ood_items)),
    )
    for attr in ("full_test_items", "full_validation_items"):
        items = getattr(base, attr, [])
        object.__setattr__(few, attr, add(items) if items else [])
    object.__setattr__(few, "split_hashes", getattr(base, "split_hashes", {}))
    object.__setattr__(few, "full_split_meta", getattr(base, "full_split_meta", {}))
    object.__setattr__(few, "answer_format", getattr(base, "answer_format", ""))
    return few


sst2_skill = _make_skill(
    skill_id="hf_public_sst2_instruct",
    domain="sst2",
    data_name="sst2",
    answer_fn=lambda r: _SST2_MAP[int(r["label"])],
    parser=_sst2_parser,
    fixtures=[
        ("A", CoreInput(fields={"answer": "A"})),
        ("The answer is B.", CoreInput(fields={"answer": "B"})),
    ],
    answer_format="single-letter A=negative B=positive",
    derive_fn=lambda it: f"{it['sentence'].strip()} -> {it['answer']}",
)

agnews_skill = _make_skill(
    skill_id="hf_public_agnews_instruct",
    domain="agnews",
    data_name="agnews",
    answer_fn=lambda r: _AGNEWS_MAP[int(r["label"])],
    parser=_agnews_parser,
    fixtures=[
        ("A", CoreInput(fields={"answer": "A"})),
        ("D", CoreInput(fields={"answer": "D"})),
    ],
    answer_format="single-letter A=World B=Sports C=Business D=Sci/Tech",
    derive_fn=lambda it: f"topic -> {it['answer']}",
)

bbh_boolean_skill = _make_skill(
    skill_id="hf_public_bbh_boolean_instruct",
    domain="bbh_boolean",
    data_name="bbh_boolean",
    answer_fn=lambda r: str(r["answer"]).strip(),
    parser=_bool_parser,
    fixtures=[
        ("True", CoreInput(fields={"answer": "True"})),
        ("False", CoreInput(fields={"answer": "False"})),
    ],
    answer_format="single-word True/False",
    derive_fn=lambda it: f"{it['input']} -> {it['answer']}",
)

gsm8k_skill = _make_skill(
    skill_id="hf_public_gsm8k_instruct",
    domain="gsm8k",
    data_name="gsm8k_single_token",
    answer_fn=lambda r: str(r["answer"]).strip(),
    parser=_numeric_parser,
    fixtures=[
        ("72", CoreInput(fields={"answer": "72"})),
        ("The answer is 6.", CoreInput(fields={"answer": "6"})),
    ],
    answer_format="single-token numeric answer (Qwen2.5-0.5B tokenizer)",
    derive_fn=lambda it: f"{it['question']} -> {it['answer']}",
)

trec_skill = _make_skill(
    skill_id="hf_public_trec_instruct",
    domain="trec",
    data_name="trec",
    answer_fn=lambda r: _TREC_MAP[int(r["label"])],
    parser=lambda text: _letter_parser(text, 6),
    fixtures=[
        ("D", CoreInput(fields={"answer": "D"})),
        ("The answer is F.", CoreInput(fields={"answer": "F"})),
    ],
    answer_format="single-letter A=ABBR B=DESC C=ENTY D=HUM E=LOC F=NUM",
    derive_fn=lambda it: f"question type -> {it['answer']}",
)

dbpedia_skill = _make_skill(
    skill_id="hf_public_dbpedia_instruct",
    domain="dbpedia",
    data_name="dbpedia",
    answer_fn=lambda r: _DBPEDIA_MAP[int(r["label"])],
    parser=lambda text: _letter_parser(text, 14),
    fixtures=[
        ("A", CoreInput(fields={"answer": "A"})),
        ("The answer is N.", CoreInput(fields={"answer": "N"})),
    ],
    answer_format="single-letter A..N for classes 0..13",
    derive_fn=lambda it: f"topic -> {it['answer']}",
)

PUBLIC_SKILLS: dict[str, Skill] = {
    sst2_skill.id: sst2_skill,
    agnews_skill.id: agnews_skill,
    trec_skill.id: trec_skill,
    dbpedia_skill.id: dbpedia_skill,
    bbh_boolean_skill.id: bbh_boolean_skill,
    gsm8k_skill.id: gsm8k_skill,
}
for _base in list(PUBLIC_SKILLS.values()):
    _few = _fewshot_variant(_base, _base.id.replace("_instruct", "_fewshot_instruct"))
    PUBLIC_SKILLS[_few.id] = _few


def get_hf_public_skill(skill_id: str) -> Optional[Skill]:
    return PUBLIC_SKILLS.get(skill_id)


def list_hf_public_skills() -> list[dict[str, Any]]:
    return [
        {
            "id": s.id,
            "domain": s.domain,
            "answer_format": getattr(s, "answer_format", ""),
            "n_train": len(s.train_items),
            "n_dev": len(s.heldout_items),
            "n_confirmation": len(getattr(s, "confirmation_items", [])),
            "n_fresh_ood": len(getattr(s, "fresh_ood_items", [])),
            "n_full_test": len(getattr(s, "full_test_items", [])),
            "n_full_validation": len(getattr(s, "full_validation_items", [])),
            "leakage_free": s.leakage_audit["leakage_free"],
        }
        for s in PUBLIC_SKILLS.values()
    ]


__all__ = [
    "PUBLIC_SKILLS",
    "get_hf_public_skill",
    "list_hf_public_skills",
    "sst2_skill",
    "agnews_skill",
    "trec_skill",
    "dbpedia_skill",
    "bbh_boolean_skill",
    "gsm8k_skill",
]
