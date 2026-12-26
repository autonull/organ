"""HF-compatible wrappers for the certified exact cores (TODO8 T5).

Wraps `z8_ledger` (multi-step state tracking) and `z4_kv_arith` (key-value
arithmetic) from `organforge.skills.builtin` into the same `Skill` container
used by HF public slices: chat-friendly prompt, exact parser grounding,
independent stdlib oracle, derivation verifier, disjoint splits, leakage audit.

Exact cores are a separate certified execution path; they never mutate host
weights (BaseMut=0 stays intact).
"""
from __future__ import annotations

import hashlib
import re
from typing import Any, Callable, Optional

from organforge.bus.schemas import DataSource, Grounding, SkillSpec
from organforge.grounding.exact_parser import CoreInput, ExactParserGrounding
from organforge.skills import builtin
from organforge.skills.hf_instruct import Skill


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _audit(skill_id: str, splits: dict[str, list[dict[str, Any]]]) -> dict[str, Any]:
    keys = ("train", "heldout", "confirmation", "fresh_ood")
    ids = {k: {str(it["id"]) for it in splits[k]} for k in keys}
    hashes = {
        k: {hashlib.sha256(_norm(it["content"]).encode()).hexdigest() for it in splits[k]}
        for k in keys
    }
    overlap = {}
    for i, a in enumerate(keys):
        for b in keys[i + 1:]:
            overlap[f"{a}_{b}_id"] = sorted(ids[a] & ids[b])
            overlap[f"{a}_{b}_content"] = sorted(hashes[a] & hashes[b])
    total = sum(len(v) for v in overlap.values())
    return {
        "skill_id": skill_id,
        "core_splits": list(keys),
        "split_overlaps": overlap,
        "total_split_overlap": total,
        "leakage_free": total == 0,
    }


def _spec(skill_id: str, domain: str, answer_format: str, audit: dict[str, Any],
          core_impl: str) -> SkillSpec:
    return SkillSpec(
        id=skill_id,
        domain=domain,
        core_impl=core_impl,
        grounding=Grounding(mode="exact_parser", parser_ref="parser", floor=0.90),
        curriculum={"levels": [{"level": 1, "fields": domain, "compute": "exact core"}]},
        data_source=DataSource(
            kind="certified_exact_core",
            ref=f"organforge.skills.builtin:{core_impl}",
            leakage_audit=audit,
            provenance="oracle-generated certified exact core; 0 human labels",
        ),
        target={"format": answer_format},
        gates={
            "grounding_panel": "N/N exact_parser",
            "oracle_independent": True,
            "derivation_verifier": "stdlib",
            "leakage": "id/content overlap across splits == 0",
        },
    )


_LEDGER_HEADER = (
    "Ledger state tracking. Follow each operation in order and answer with "
    "the requested balance as a single number.\n"
)
_KV_HEADER = (
    "Key-value arithmetic. Read the stored values, compute the expression, "
    "and answer with the final number only.\n"
)


def _ledger_core_text(item: dict[str, Any]) -> str:
    ops = "; ".join(f"{op} {amt}" for op, amt in item["operations"])
    return f"ledger balance={item['initial_balance']}; {ops}; question={item['question']}"


def _kv_core_text(item: dict[str, Any]) -> str:
    assigns = "; ".join(f"{k}={v}" for k, v in item["fields"].items())
    return f"{assigns}; compute={item['compute']}"


def _ledger_prompt(item: dict[str, Any]) -> str:
    return _LEDGER_HEADER + _ledger_core_text(item) + "\nAnswer:"


def _kv_prompt(item: dict[str, Any]) -> str:
    return _KV_HEADER + _kv_core_text(item) + "\nAnswer:"


def _exact_answer_parser(prediction: str) -> Optional[CoreInput]:
    m = re.search(r"-?\d+(?:\.\d+)?", prediction.replace(",", ""))
    return CoreInput(fields={"answer": m.group(0)}) if m else None


def _make_exact_skill(
    *,
    skill_id: str,
    domain: str,
    answer_format: str,
    builtin_skill: builtin.Skill,
    core_parser: Callable[[str], CoreInput],
    core_text: Callable[[dict[str, Any]], str],
    prompt_fn: Callable[[dict[str, Any]], str],
    confirmation_generator: Callable[[], list[dict[str, Any]]],
) -> Skill:
    def convert(items: list[dict[str, Any]], prefix: str) -> list[dict[str, Any]]:
        out = []
        for i, item in enumerate(items):
            core = core_text(item)
            it = dict(item)
            it["id"] = f"{prefix}-{item['id']}"
            it["content"] = core
            it["prompt"] = prompt_fn(item)
            it["answer"] = builtin_skill.oracle(item)
            out.append(it)
        return out

    splits = {
        "train": convert(builtin_skill.train_items, f"{domain}-train"),
        "heldout": convert(builtin_skill.heldout_items, f"{domain}-heldout"),
        "fresh_ood": convert(builtin_skill.ood_items, f"{domain}-ood"),
    }
    seen = {_norm(it["content"]) for items in splits.values() for it in items}
    confirm = []
    for it in confirmation_generator():
        core = core_text(it)
        if _norm(core) in seen:
            continue
        seen.add(_norm(core))
        converted = convert([it], f"{domain}-confirm")
        converted[0]["id"] = f"{domain}-confirm-{len(confirm):04d}"
        confirm.append(converted[0])
    splits["confirmation"] = confirm
    audit = _audit(skill_id, splits)
    core_impl = "z8_ledger" if domain == "z8_ledger" else "z4_kv_arith"
    spec = _spec(skill_id, domain, answer_format, audit, core_impl)

    def parse(text: str) -> Optional[CoreInput]:
        core_line = ""
        for line in text.splitlines():
            if _LEDGER_HEADER.strip() in line or _KV_HEADER.strip() in line:
                continue
            if ";" in line:
                core_line = line.strip()
                break
        if not core_line:
            return None
        return core_parser(core_line)

    fixtures = [
        (splits["train"][0]["content"], core_parser(splits["train"][0]["content"])),
        (splits["heldout"][0]["content"], core_parser(splits["heldout"][0]["content"])),
    ]
    grounding = ExactParserGrounding(
        mode="exact_parser", parser_ref=parse, fixtures=fixtures, floor=0.90
    )

    def oracle(item: dict[str, Any]) -> str:
        structured = {
            "initial_balance": item.get("initial_balance"),
            "operations": item.get("operations"),
            "question": item.get("question"),
            "fields": item.get("fields"),
            "compute": item.get("compute"),
        }
        return builtin_skill.oracle(structured)

    def derive(item: dict[str, Any]) -> str:
        structured = {
            "initial_balance": item.get("initial_balance"),
            "operations": item.get("operations"),
            "question": item.get("question"),
            "fields": item.get("fields"),
            "compute": item.get("compute"),
        }
        return builtin_skill.derive(structured)

    def verify_derivation(derivation: str, item: dict[str, Any], answer: str) -> bool:
        structured = {
            "initial_balance": item.get("initial_balance"),
            "operations": item.get("operations"),
            "question": item.get("question"),
            "fields": item.get("fields"),
            "compute": item.get("compute"),
        }
        return builtin_skill.verify_derivation(derivation, structured, answer)

    skill = Skill(
        id=skill_id,
        domain=domain,
        spec=spec,
        grounding=grounding,
        oracle=oracle,
        verify_derivation=verify_derivation,
        derive=derive,
        curriculum=spec.curriculum["levels"],
        train_items=splits["train"],
        heldout_items=splits["heldout"],
        ood_items=splits["fresh_ood"],
        leakage_audit=audit,
    )
    object.__setattr__(skill, "confirmation_items", splits["confirmation"])
    object.__setattr__(skill, "fresh_ood_items", splits["fresh_ood"])
    object.__setattr__(skill, "exact_core", spec.core_impl)
    object.__setattr__(skill, "answer_format", answer_format)
    return skill


ledger_core_skill = _make_exact_skill(
    skill_id="hf_exact_z8_ledger",
    domain="z8_ledger",
    answer_format="single integer balance",
    builtin_skill=builtin.ledger_skill,
    core_parser=builtin._ledger_parser,
    core_text=_ledger_core_text,
    prompt_fn=_ledger_prompt,
    confirmation_generator=lambda: builtin._ledger_generate(2, 9101, 64),
)

kv_arith_core_skill = _make_exact_skill(
    skill_id="hf_exact_z4_kv_arith",
    domain="z4_kv_arith",
    answer_format="single numeric result",
    builtin_skill=builtin.kv_arith_skill,
    core_parser=builtin._kv_parser,
    core_text=_kv_core_text,
    prompt_fn=_kv_prompt,
    confirmation_generator=lambda: builtin._kv_generate(2, 9201, 64),
)

EXACT_CORE_SKILLS: dict[str, Skill] = {
    ledger_core_skill.id: ledger_core_skill,
    kv_arith_core_skill.id: kv_arith_core_skill,
}


def get_hf_exact_core_skill(skill_id: str) -> Optional[Skill]:
    return EXACT_CORE_SKILLS.get(skill_id)


__all__ = [
    "EXACT_CORE_SKILLS",
    "get_hf_exact_core_skill",
    "ledger_core_skill",
    "kv_arith_core_skill",
    "_exact_answer_parser",
]
