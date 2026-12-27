"""Bounded declarative self-extension depth checks (TODO11 W17 T9_40)."""
from __future__ import annotations

import copy
import json
from typing import Any

from organforge.grounding import declarative_core as dc
from organforge.grounding.cpr import sha256_canonical


def grammar_resource_fuzz(spec: dict[str, Any]) -> dict[str, Any]:
    cases: list[tuple[str, dict[str, Any], bool]] = []
    bad_cases: dict[str, Any] = {
        "exec_key": {"format": dc.FORMAT, "core_id": "x", "input": {
            "line": "first", "field_regex": "(a)=(b)"},
            "tables": {"t": {"a": 1}}, "program": [
                {"op": "let", "var": "x", "expr": ["eval", "1+1"]}]},
        "unknown_op": {"format": dc.FORMAT, "core_id": "x", "input": {
            "line": "first", "field_regex": "(a)=(b)"},
            "tables": {"t": {"a": 1}}, "program": [{"op": "shell", "cmd": "id"}]},
        "unbounded_loop": {"format": dc.FORMAT, "core_id": "x", "input": {
            "line": "first", "field_regex": "(a)=(b)"},
            "tables": {"t": {"a": 1}}, "program": [
                {"op": "let", "var": "xs", "expr": ["literal", ["a"]]},
                {"op": "loop", "items": ["var", "xs"], "var": "i",
                 "max_iterations": 999999, "body": []}]},
        "too_many_statements": {"format": dc.FORMAT, "core_id": "x", "input": {
            "line": "first", "field_regex": "(a)=(b)"},
            "tables": {"t": {"a": 1}},
            "program": [{"op": "parse_fields"}] * 257},
        "limits_overflow": {"format": dc.FORMAT, "core_id": "x", "input": {
            "line": "first", "field_regex": "(a)=(b)"},
            "tables": {"t": {"a": 1}},
            "limits": {"max_steps": 99999}, "program": [{"op": "parse_fields"}]},
        "unknown_top_key": {"format": dc.FORMAT, "core_id": "x",
                            "input": {"line": "first", "field_regex": "(a)=(b)"},
                            "tables": {"t": {"a": 1}},
                            "program": [{"op": "parse_fields"}], "extra": 1},
    }
    for name, bad in bad_cases.items():
        res = dc.validate_declarative_spec(bad)
        cases.append((name, res, not res["valid"]))
    # runtime budget mutation of an otherwise valid spec
    valid = copy.deepcopy(spec)
    valid["limits"] = {"max_loop_iterations": 4, "max_steps": 32}
    if any(stmt.get("op") == "loop" for stmt in valid["program"]):
        valid["program"].insert(0, {"op": "parse_fields"})
        deep = copy.deepcopy(valid["program"])
        deep.insert(1, {"op": "loop", "items": ["literal", [1, 2, 3, 4, 5]],
                        "var": "it", "max_iterations": 4, "body": []})
        try:
            dc.execute_declarative_core({**valid, "program": deep},
                                        "ledger balance=1")
            overflow_rejected = False
        except Exception:
            overflow_rejected = True
        cases.append(("runtime_loop_bound", {"rejected": overflow_rejected}, overflow_rejected))
    # mutation fuzz: unknown keys / wrong types in a valid spec.
    mutated_rejected = 0
    mutations = 0
    for i in range(40):
        m = copy.deepcopy(spec)
        if i % 2 == 0:
            m["core_id"] = ""
        else:
            m["program"][0] = {"op": f"unknown_mutation_{i}"}
        mutations += 1
        if not dc.validate_declarative_spec(m)["valid"]:
            mutated_rejected += 1
    return {
        "cases": [{"name": n, "result": r, "ok": ok} for n, r, ok in cases],
        "all_rejected": all(ok for _, _, ok in cases),
        "mutation_total": mutations,
        "mutation_rejected": mutated_rejected,
    }


def differential_check(core_id: str, spec: dict[str, Any],
                      prompts: list[tuple[str, str]]) -> dict[str, Any]:
    mismatches: list[dict[str, Any]] = []
    from organforge.grounding.t9_verifier import answers_equal, certified_answer
    for prompt, expected in prompts:
        res = dc.execute_declarative_core(spec, prompt)
        if (not res.get("solved")
                or not answers_equal(core_id, str(res["answer"]), str(expected))):
            mismatches.append({"prompt": prompt, "kind": "declarative",
                               "got": res.get("answer"), "expected": expected})
            continue
        oracle = certified_answer(core_id, prompt)
        if not answers_equal(core_id, str(res["answer"]), str(oracle)):
            mismatches.append({"prompt": prompt, "kind": "certifier_oracle",
                               "got": res.get("answer"), "oracle": oracle})
        replay = dc.declarative_certify(spec, prompt, res["derivation"], expected)
        if not replay.get("certified"):
            mismatches.append({"prompt": prompt, "kind": "replay",
                               "reason": replay.get("reason")})
    return {
        "core_id": core_id, "n": len(prompts),
        "mismatches": len(mismatches),
        "mismatch_examples": mismatches[:5],
    }


def admit_candidate(proposal: dict[str, Any]) -> dict[str, Any]:
    """Verifier-authority admission gate; a model proposal cannot self-admit."""
    checks = {
        "human_preregistered": bool(
            isinstance(proposal.get("prereg_sha256"), str)
            and len(proposal["prereg_sha256"]) == 64
            and proposal.get("human_approved") is True
        ),
        "independent_oracle": bool(proposal.get("oracle_ref")),
        "differential_checked": (
            proposal.get("differential", {}).get("mismatches") == 0
            and int(proposal.get("differential", {}).get("n", 0)) > 0
        ),
        "dual_checked": bool(proposal.get("dual_ok")),
        "fuzz_checked": bool(proposal.get("fuzz", {}).get("all_rejected")),
        "bounded": bool(proposal.get("bounded_ok")),
        "spec_digest_bound": bool(
            proposal.get("spec_sha256")
            == sha256_canonical(proposal.get("spec"))
        ),
        "self_admit_forbidden": proposal.get("requested_by", "") != "model_only" or proposal.get("verifier_approved") is True,
    }
    return {
        "accepted": all(checks.values()),
        "checks": checks,
        "spec_sha256": proposal.get("spec_sha256"),
        "reason": "admitted" if all(checks.values()) else "rejected_by_verifier_gate",
    }


__all__ = ["admit_candidate", "differential_check", "grammar_resource_fuzz"]
