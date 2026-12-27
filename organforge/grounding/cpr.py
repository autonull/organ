"""Certified control-program core registry (TODO10 §0, §3 P0/P1/P3).

A portable control program is a host-agnostic manifest binding a one-token
selector scheme to exact certified cores plus a derivation verifier. The tiny
zero-init socket emits only a selector token; the core computes and certifies.
Every digest and verification step here is pure stdlib and host-independent.
"""

from __future__ import annotations

import hashlib
import json
import re
from typing import Any

from organforge.grounding.exact_core_solver import solve_boolean_expression, verify_gsm8k_derivation
from organforge.grounding.exact_cores_extra import (
    SOLVERS as EXTRA_SOLVERS, certify as certify_extra,
)
from organforge.grounding.exact_ops_cores import (
    SOLVERS as OPS_SOLVERS, certify as certify_ops,
)
from organforge.grounding import dual_core
from organforge.grounding.t9_verifier import certify as certify_curriculum

ABSTAIN_TOKEN = "Q"
ABSTAIN_CORE = "QUIET_HOST"
VALID_EXECUTION_MODES = ("incumbent", "declarative", "dual")
_EXACT_ERRORS = (ValueError, KeyError, IndexError, SyntaxError, TypeError, ArithmeticError)

CORE_SPECS: dict[str, dict[str, Any]] = {
    "z8_ledger": {
        "selector": "A",
        "family": "ledger",
        "verifier_ref": "organforge.grounding.t9_verifier.certify",
        "derivation_format": "ledger_steps",
        "requires_gold_answer": False,
    },
    "z4_kv_arith": {
        "selector": "B",
        "family": "kv_arith",
        "verifier_ref": "organforge.grounding.t9_verifier.certify",
        "derivation_format": "annotated_arithmetic",
        "requires_gold_answer": False,
    },
    "ast_boolean": {
        "selector": "C",
        "family": "boolean_ast",
        "verifier_ref": "organforge.grounding.t9_verifier.certify",
        "derivation_format": "expr_answer",
        "requires_gold_answer": False,
    },
    "bbh_boolean": {
        "selector": "D",
        "family": "boolean_dual_eval",
        "verifier_ref": "organforge.grounding.cpr.certify_core",
        "derivation_format": "expr_ast_independent_answer",
        "requires_gold_answer": False,
    },
    "gsm8k_arith": {
        "selector": "E",
        "family": "gsm8k_annotated_arithmetic",
        "verifier_ref": "organforge.grounding.exact_core_solver.verify_gsm8k_derivation",
        "derivation_format": "gold_worked_solution",
        "requires_gold_answer": True,
    },
    "unit_convert": {
        "selector": "F",
        "family": "exact_unit_conversion",
        "verifier_ref": "organforge.grounding.exact_cores_extra.certify",
        "derivation_format": "factor_replay",
        "requires_gold_answer": False,
    },
    "date_arith": {
        "selector": "G",
        "family": "exact_datetime_arithmetic",
        "verifier_ref": "organforge.grounding.exact_cores_extra.certify",
        "derivation_format": "datetime_replay",
        "requires_gold_answer": False,
    },
    "json_query": {
        "selector": "H",
        "family": "exact_json_path",
        "verifier_ref": "organforge.grounding.exact_cores_extra.certify",
        "derivation_format": "path_replay",
        "requires_gold_answer": False,
    },
    "py_ast_eval": {
        "selector": "I",
        "family": "dual_arithmetic_eval",
        "verifier_ref": "organforge.grounding.exact_cores_extra.certify",
        "derivation_format": "ast_fraction_replay",
        "requires_gold_answer": False,
    },
    "regex_extract": {
        "selector": "J",
        "family": "exact_regex_table",
        "verifier_ref": "organforge.grounding.exact_cores_extra.certify",
        "derivation_format": "pattern_replay",
        "requires_gold_answer": False,
    },
    "sql_query": {
        "selector": "K",
        "family": "exact_readonly_sql",
        "verifier_ref": "organforge.grounding.exact_ops_cores.certify",
        "derivation_format": "sql_result_replay",
        "requires_gold_answer": False,
    },
    "cidr_arith": {
        "selector": "L",
        "family": "exact_cidr_math",
        "verifier_ref": "organforge.grounding.exact_ops_cores.certify",
        "derivation_format": "cidr_replay",
        "requires_gold_answer": False,
    },
    "calendar_arith": {
        "selector": "S",
        "family": "exact_calendar_recurrence",
        "verifier_ref": "organforge.grounding.exact_calendar_core.certify",
        "derivation_format": "calendar_replay",
        "requires_gold_answer": False,
    },
}

SELECTOR_TO_CORE: dict[str, str] = {
    spec["selector"]: core_id for core_id, spec in CORE_SPECS.items()
}
SELECTOR_TO_CORE[ABSTAIN_TOKEN] = ABSTAIN_CORE


def sha256_canonical(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode()
    ).hexdigest()


def core_spec_digest(core_id: str) -> str:
    if core_id not in CORE_SPECS:
        raise ValueError(f"Unknown exact core: {core_id!r}")
    return sha256_canonical({"core_id": core_id, **CORE_SPECS[core_id]})


def core_specs_digest(core_refs: list[str]) -> str:
    return sha256_canonical({c: core_spec_digest(c) for c in sorted(core_refs)})


def exact_answer(core_id: str, prompt: str, *, derivation: str | None = None,
                 gold_answer: str | None = None) -> str:
    """Compute the certified answer from the prompt (or gold derivation for GSM8K)."""
    if core_id == "gsm8k_arith":
        if derivation is None or gold_answer is None:
            raise ValueError("gsm8k_arith requires gold worked derivation and answer")
        cert = verify_gsm8k_derivation(derivation, gold_answer)
        if not cert["certified"] or cert["answer"] != gold_answer:
            raise ValueError(f"GSM8K gold derivation not certified: {cert['reason']}")
        return gold_answer
    from organforge.grounding.t9_verifier import certified_answer

    if core_id in ("z8_ledger", "z4_kv_arith", "ast_boolean"):
        return certified_answer(core_id, prompt)
    if core_id == "bbh_boolean":
        res = solve_boolean_expression(prompt)
        if not res["solved"]:
            raise ValueError(f"BBH exact core failed: {res['reason']}")
        return res["answer"]
    if core_id in EXTRA_SOLVERS:
        res = EXTRA_SOLVERS[core_id](prompt)
        if not res["solved"]:
            raise ValueError(f"Extra exact core failed: {res['reason']}")
        return res["answer"]
    if core_id in OPS_SOLVERS:
        res = OPS_SOLVERS[core_id](prompt)
        if not res["solved"]:
            raise ValueError(f"Ops exact core failed: {res['reason']}")
        return res["answer"]
    if core_id == "calendar_arith":
        from organforge.grounding.exact_calendar_core import solve as solve_calendar

        res = solve_calendar(prompt)
        if not res["solved"]:
            raise ValueError(f"Calendar exact core failed: {res['reason']}")
        return res["answer"]
    raise ValueError(f"Unknown exact core: {core_id!r}")


def exact_derivation(core_id: str, prompt: str, *, derivation: str | None = None,
                     gold_answer: str | None = None) -> str:
    """Return the canonical derivation emitted by the exact core."""
    answer = exact_answer(core_id, prompt, derivation=derivation, gold_answer=gold_answer)
    if core_id == "gsm8k_arith":
        assert derivation is not None
        return derivation
    if core_id == "bbh_boolean":
        res = solve_boolean_expression(prompt)
        return res["derivation"]
    if core_id in EXTRA_SOLVERS:
        return EXTRA_SOLVERS[core_id](prompt)["derivation"]
    if core_id in OPS_SOLVERS:
        return OPS_SOLVERS[core_id](prompt)["derivation"]
    if core_id == "calendar_arith":
        from organforge.grounding.exact_calendar_core import solve as solve_calendar

        return solve_calendar(prompt)["derivation"]
    from organforge.grounding.t9_verifier import COMPACT_VERIFIERS, VERIFIERS

    assert core_id in VERIFIERS
    if COMPACT_VERIFIERS[core_id](prompt, derivation or "", answer):
        return derivation or ""
    for cand in (derivation or "",):
        if VERIFIERS[core_id](prompt, cand, answer):
            return cand
    return ""


def certify_core(
    core_id: str,
    prompt: str,
    derivation: str,
    expected: str | None = None,
) -> dict[str, Any]:
    """Certify a derivation against the prompt's independent exact core.

    `expected` must come from the trusted source (oracle / gold answer), never
    from `derivation`. This closes derivation-replay and answer-substitution
    attacks.
    """
    spec_sha = core_spec_digest(core_id)
    der_sha = sha256_canonical(derivation)
    base = {
        "core_id": core_id,
        "core_spec_sha256": spec_sha,
        "derivation_sha256": der_sha,
        "verifier_ref": CORE_SPECS[core_id]["verifier_ref"],
        "certified": False,
        "reason": "not_certified",
    }
    if expected is None:
        if CORE_SPECS[core_id]["requires_gold_answer"]:
            return {**base, "reason": "missing_gold_answer"}
        try:
            expected = exact_answer(core_id, prompt)
        except _EXACT_ERRORS as exc:
            return {**base, "reason": f"exact_core_error:{type(exc).__name__}"}
    try:
        trusted = exact_answer(core_id, prompt, derivation=derivation, gold_answer=expected)
    except _EXACT_ERRORS as exc:
        return {**base, "reason": f"exact_core_error:{type(exc).__name__}"}
    from organforge.grounding.t9_verifier import answers_equal

    if not answers_equal(core_id, str(trusted), str(expected)):
        return {**base, "reason": "expected_answer_mismatch"}

    if core_id in ("z8_ledger", "z4_kv_arith", "ast_boolean"):
        res = certify_curriculum(core_id, prompt, derivation, str(expected))
        ok = bool(res["certified"])
        reason = "exact_core_derivation" if ok else "derivation_rejected"
    elif core_id == "bbh_boolean":
        expr = solve_boolean_expression(prompt)
        m = re.search(r"expr:\s*(.+)", derivation)
        ans = re.search(r"answer:\s*(True|False)", derivation)
        ok = bool(
            expr["solved"]
            and expr["answer"] == str(expected)
            and m is not None and m.group(1).strip() == expr["expression"]
            and ans is not None and ans.group(1) == str(expected)
            and "ast_eval: " in derivation and "independent_eval: " in derivation
        )
        reason = "dual_evaluator_certified" if ok else "derivation_rejected"
    elif core_id == "gsm8k_arith":
        cert = verify_gsm8k_derivation(derivation, str(expected))
        ok = bool(cert["certified"] and cert["answer"] == str(expected))
        reason = cert["reason"] if not ok else "gold_derivation_certified"
    elif core_id in EXTRA_SOLVERS:
        cert = certify_extra(core_id, prompt, derivation, str(expected))
        ok = bool(cert["certified"])
        reason = cert["reason"]
    elif core_id in OPS_SOLVERS:
        cert = certify_ops(core_id, prompt, derivation, str(expected))
        ok = bool(cert["certified"])
        reason = cert["reason"]
    elif core_id == "calendar_arith":
        from organforge.grounding.exact_calendar_core import (
            certify as certify_calendar,
        )

        cert = certify_calendar(prompt, derivation, str(expected))
        ok = bool(cert["certified"])
        reason = cert["reason"]
    else:
        return {**base, "reason": "unknown_core"}
    if ok:
        dual = dual_core.dual_check(
            core_id, prompt, derivation=derivation, gold_answer=str(expected),
            primary_answer=str(trusted),
        )
        if not dual["agreed"]:
            return {**base, "reason": dual["reason"]}
    return {
        **base,
        "answer": str(expected),
        "certified": ok,
        "reason": reason,
        "n_steps": cert.get("n_steps", 0) if core_id == "gsm8k_arith" else 0,
    }


def validate_execution_metadata(
    record: dict[str, Any], *, expected_spec_sha256: str | None = None
) -> dict[str, bool]:
    """Validate optional execution metadata without breaking legacy receipts."""
    checks: dict[str, bool] = {}
    if "execution_path" in record:
        checks["execution_path"] = record.get("execution_path") in VALID_EXECUTION_MODES
    if "spec_sha256" in record:
        value = record.get("spec_sha256")
        format_ok = bool(
            isinstance(value, str) and len(value) == 64
            and all(ch in "0123456789abcdef" for ch in value)
        )
        checks["spec_sha256_format"] = format_ok
        if expected_spec_sha256 is not None:
            checks["spec_sha256"] = format_ok and value == expected_spec_sha256
    if "dual_check" in record:
        dual = record.get("dual_check")
        checks["dual_check"] = bool(
            isinstance(dual, dict) and dual.get("agreed") is True
        )
    return checks


def verify_delegation_receipt(receipt: dict[str, Any], *, prompt: str,
                              derivation: str, expected: str | None = None,
                              program_digest: str | None = None,
                              host_fingerprint: str | None = None,
                              expected_spec_sha256: str | None = None) -> dict[str, Any]:
    """Offline-verify a delegation receipt, including semantic tamper checks."""
    core_id = str(receipt.get("core_id", ""))
    checks: dict[str, bool] = {}
    if core_id not in CORE_SPECS:
        return {"verified": False, "reason": "unknown_core", "checks": checks}
    cert = certify_core(core_id, prompt, derivation, expected)
    checks["derivation"] = bool(cert["certified"])
    checks["core_spec_hash"] = receipt.get("core_spec_sha256") == core_spec_digest(core_id)
    checks["derivation_hash"] = receipt.get("derivation_sha256") == sha256_canonical(derivation)
    checks["selector"] = receipt.get("selector_token") == CORE_SPECS[core_id]["selector"]
    checks["answer"] = str(receipt.get("answer", "")) == str(cert.get("answer", "")) and bool(cert["certified"])
    checks.update(validate_execution_metadata(
        receipt, expected_spec_sha256=expected_spec_sha256
    ))
    if program_digest is not None:
        checks["program_digest"] = receipt.get("program_digest") == program_digest
    if host_fingerprint is not None:
        checks["host_fingerprint"] = receipt.get("host_fingerprint") == host_fingerprint
    verified = all(checks.values())
    return {
        "verified": verified,
        "reason": "receipt_verified" if verified else "receipt_tampered",
        "checks": checks,
        "certificate": cert,
    }


__all__ = [
    "ABSTAIN_CORE", "ABSTAIN_TOKEN", "CORE_SPECS", "SELECTOR_TO_CORE",
    "VALID_EXECUTION_MODES", "certify_core", "core_spec_digest",
    "core_specs_digest", "exact_answer", "exact_derivation", "sha256_canonical",
    "validate_execution_metadata", "verify_delegation_receipt",
]
