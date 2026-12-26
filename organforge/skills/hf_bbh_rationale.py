"""Certified multi-token rationale variant of BBH boolean_expressions (TODO8 T4-BOLD).

Turns each official BBH boolean item into a multi-token target: a step-by-step
derivation produced by the independent AST evaluator and verified against the
shunting-yard evaluator, ending with `Answer: True|False`. Used to test whether
prefill-only socket steering changes an autoregressive trajectory, not just the
first token.
"""
from __future__ import annotations

import ast
import hashlib
import json
import operator
import re
from typing import Any, Optional

from organforge.bus.schemas import DataSource, Grounding, SkillSpec
from organforge.grounding.exact_core_solver import (
    _eval_bool_shunting_yard,
    extract_boolean_expression,
)
from organforge.grounding.exact_parser import CoreInput, ExactParserGrounding
from organforge.skills.hf_instruct import Skill

_DATA = (
    __import__("pathlib").Path(__file__).resolve().parent
    / "public_data" / "bbh_boolean.json"
)
_CORE_SPLITS = ("train", "dev", "confirmation", "fresh_ood")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _certified_derivation(expr: str) -> str:
    tree = ast.parse(expr, mode="eval")
    lines: list[str] = []

    def ev(node: ast.AST) -> bool:
        if isinstance(node, ast.Constant) and isinstance(node.value, bool):
            return node.value
        if isinstance(node, ast.UnaryOp) and isinstance(node.op, ast.Not):
            val = not ev(node.operand)
            lines.append(f"not {ast.unparse(node.operand)} = {val}")
            return val
        if isinstance(node, ast.BoolOp):
            op = "and" if isinstance(node.op, ast.And) else "or"
            fn = operator.and_ if op == "and" else operator.or_
            vals = [ev(v) for v in node.values]
            result = bool(vals[0])
            for v in vals[1:]:
                result = bool(fn(result, v))
            lines.append(f"{ast.unparse(node)} = {result}")
            return result
        raise ValueError(f"Unsupported boolean node: {type(node).__name__}")

    ast_value = ev(tree.body)
    sy_value = _eval_bool_shunting_yard(expr)
    if ast_value != sy_value:
        raise ValueError("Independent evaluators disagree")
    lines.append(f"Answer: {'True' if ast_value else 'False'}")
    return "\n".join(lines)


def _rationale_parser(text: str) -> Optional[CoreInput]:
    m = re.findall(r"Answer:\s*(True|False)\b", text, re.IGNORECASE)
    if not m:
        m = re.findall(r"\b(True|False)\b", text, re.IGNORECASE)
    if not m:
        return None
    return CoreInput(fields={"answer": "True" if m[-1].lower() == "true" else "False"})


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
    payload = json.loads(_DATA.read_text())
    splits = {}
    for name, rows in payload["splits"].items():
        out = []
        for row in rows:
            expr = extract_boolean_expression(row["prompt"])
            if expr is None:
                raise ValueError(f"Cannot parse boolean expression: {row['prompt']!r}")
            deriv = _certified_derivation(expr)
            expected = str(row["answer"]).strip()
            if not deriv.endswith(f"Answer: {expected}"):
                raise ValueError("Certified derivation answer mismatch")
            it = dict(row)
            it["expression"] = expr
            it["answer"] = deriv
            it["final_answer"] = expected
            out.append(it)
        splits[name] = out
    audit = _audit(splits)
    spec = SkillSpec(
        id=skill_id,
        domain="bbh_boolean_rationale",
        core_impl="certified_ast_derivation",
        grounding=Grounding(mode="exact_parser", parser_ref="parser", floor=0.90),
        curriculum={"levels": [{"level": 1, "fields": "boolean_expressions",
                                "compute": "multi-token certified derivation"}]},
        data_source=DataSource(
            kind="public",
            ref="lukaemon/bbh:boolean_expressions + certified AST derivation",
            leakage_audit=audit,
            provenance="official public split; derivation independently verified",
        ),
        target={"format": "multi-token derivation ending with Answer: True|False"},
        gates={
            "grounding_panel": "N/N exact_parser",
            "derivation_verifier": "independent shunting-yard evaluator",
            "leakage": "id/content overlap across frozen splits == 0",
        },
    )

    def parse(text: str) -> Optional[CoreInput]:
        return _rationale_parser(text)

    fixtures = [
        ("not False = True\nAnswer: True", CoreInput(fields={"answer": "True"})),
        ("False and True = False\nAnswer: False", CoreInput(fields={"answer": "False"})),
    ]
    grounding = ExactParserGrounding(
        mode="exact_parser", parser_ref=parse, fixtures=fixtures, floor=0.90
    )

    if fewshot:
        examples = "\n\n".join(
            f"Example:\n{it['prompt']}\n{it['answer']}"
            for it in splits["train"][:2]
        )
        prefix = examples + "\n\n"
        for key in splits:
            splits[key] = [{**it, "prompt": prefix + it["prompt"]} for it in splits[key]]

    skill = Skill(
        id=skill_id,
        domain="bbh_boolean_rationale",
        spec=spec,
        grounding=grounding,
        oracle=lambda it: str(it["final_answer"]),
        verify_derivation=lambda derivation, it, ans: (
            derivation.strip().endswith(f"Answer: {ans}")
            and _certified_derivation(it["expression"]).endswith(f"Answer: {ans}")
        ),
        derive=lambda it: _certified_derivation(it["expression"]),
        curriculum=spec.curriculum["levels"],
        train_items=splits["train"],
        heldout_items=splits["dev"],
        ood_items=splits["fresh_ood"],
        leakage_audit=audit,
    )
    object.__setattr__(skill, "confirmation_items", splits["confirmation"])
    object.__setattr__(skill, "fresh_ood_items", splits["fresh_ood"])
    object.__setattr__(skill, "full_test_items", splits["confirmation"] + splits["fresh_ood"])
    object.__setattr__(skill, "all_official_items",
                       splits["train"] + splits["dev"] + splits["confirmation"] + splits["fresh_ood"])
    object.__setattr__(skill, "split_hashes", payload.get("split_hashes", {}))
    object.__setattr__(skill, "answer_format", "multi-token derivation ending with Answer: True|False")
    return skill


bbh_rationale_skill = _build("hf_public_bbh_boolean_rationale_instruct")
bbh_rationale_fewshot_skill = _build(
    "hf_public_bbh_boolean_rationale_fewshot_instruct", fewshot=True
)

RATIONALE_SKILLS = {
    bbh_rationale_skill.id: bbh_rationale_skill,
    bbh_rationale_fewshot_skill.id: bbh_rationale_fewshot_skill,
}


def get_hf_bbh_rationale_skill(skill_id: str) -> Optional[Skill]:
    return RATIONALE_SKILLS.get(skill_id)


__all__ = [
    "RATIONALE_SKILLS",
    "get_hf_bbh_rationale_skill",
    "bbh_rationale_skill",
    "bbh_rationale_fewshot_skill",
    "_certified_derivation",
    "_rationale_parser",
]
