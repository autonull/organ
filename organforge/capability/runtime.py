"""Unified certified-core runtime (TODO10 W14 T9_36).

One `CoreRuntime` executes every exact core through manifest-declared
`execution_modes` (`incumbent`, `declarative`, `dual`) and returns one typed
capability envelope for solve/verify/describe/replay. Legacy manifests without
`execution_modes` or `declarative_cores` keep the incumbent path and receipt
shape unchanged.
"""

from __future__ import annotations

import ast
import re
from typing import Any

from organforge.grounding.cpr import (
    CORE_SPECS, VALID_EXECUTION_MODES, certify_core, core_spec_digest,
    core_specs_digest, exact_answer, exact_derivation, sha256_canonical,
    validate_execution_metadata, verify_delegation_receipt,
)
from organforge.grounding import dual_core
from organforge.grounding.declarative_core import (
    DECLARATIVE_SPEC_FACTORIES, declarative_certify, declarative_spec_digest,
    default_declarative_spec, execute_declarative_core, validate_declarative_spec,
)

ENVELOPE_FORMAT = "organforge-capability-envelope-v1"
CAPABILITY_CARD_FORMAT = "organforge-capability-card-v1"
_EXACT_ERRORS = (ValueError, KeyError, IndexError, SyntaxError, TypeError, ArithmeticError)

_CORE_EXAMPLES = {
    "z8_ledger": "ledger entries...",
    "z4_kv_arith": "kv arithmetic prompt...",
    "ast_boolean": "Evaluate the boolean expression step by step.\nTrue and False",
    "bbh_boolean": "Evaluate: True or (False and True)",
    "gsm8k_arith": "GSM8K prompt with worked gold derivation...",
    "unit_convert": "unit_convert value=12 from=km to=mi",
    "date_arith": "date_arith start=2024-02-28 op=add_days value=3",
    "json_query": 'json_query path=alpha.beta\njson: {"alpha": {"beta": 7}}',
    "py_ast_eval": "py_ast_eval expr=(13 + 4) // 2",
    "regex_extract": "regex_extract pattern=iso_date text=on 2025-03-01 at noon",
    "sql_query": "sql_query table=t\nrows: [...]\nquery: SELECT ...",
    "cidr_arith": "cidr_arith op=network cidr=192.168.1.10/24",
    "calendar_arith": "calendar_arith op=weekday date=2026-12-26",
}


def _noncert_base(core_id: str, prompt: str, derivation: str,
                  reason: str, *, expected: str | None = None) -> dict[str, Any]:
    return {
        "core_id": core_id,
        "core_spec_sha256": core_spec_digest(core_id),
        "derivation_sha256": sha256_canonical(derivation),
        "verifier_ref": CORE_SPECS[core_id]["verifier_ref"],
        "certified": False,
        "reason": reason,
        "answer": "",
        "expected": expected,
    }


def _resolve_declarative_spec(
    program: Any | None, core_id: str
) -> tuple[dict[str, Any] | None, str | None, str | None]:
    """Return `(spec, spec_sha256, error_reason)` from manifest authority."""
    if core_id not in CORE_SPECS:
        return None, None, "unknown_core"
    entries = getattr(program, "declarative_cores", None) if program else None
    if isinstance(entries, dict) and entries:
        if core_id not in entries:
            return None, None, "declarative_spec_unavailable"
        entry = entries.get(core_id)
        if not isinstance(entry, dict) or set(entry) != {"spec", "spec_sha256"}:
            return None, None, "invalid_declarative_spec_entry"
        spec = entry.get("spec")
        recorded = entry.get("spec_sha256")
        if not isinstance(spec, dict) or spec.get("core_id") != core_id:
            return None, None, "invalid_declarative_spec_entry"
        if recorded != declarative_spec_digest(spec):
            return None, None, "spec_digest_mismatch"
        if not validate_declarative_spec(spec)["valid"]:
            return None, None, "invalid_declarative_spec"
        return spec, str(recorded), None
    if core_id not in DECLARATIVE_SPEC_FACTORIES:
        return None, None, "declarative_spec_unavailable"
    spec = default_declarative_spec(core_id)
    if not validate_declarative_spec(spec)["valid"]:
        return None, None, "invalid_declarative_spec"
    return spec, declarative_spec_digest(spec), None


def _certify_incumbent(core_id: str, prompt: str, derivation: str,
                       expected: str | None) -> dict[str, Any]:
    cert = certify_core(core_id, prompt, derivation, expected)
    return {
        "core_id": core_id,
        "core_spec_sha256": cert.get("core_spec_sha256", core_spec_digest(core_id)),
        "derivation_sha256": cert.get("derivation_sha256", sha256_canonical(derivation)),
        "verifier_ref": cert.get("verifier_ref", CORE_SPECS[core_id]["verifier_ref"]),
        "certified": bool(cert.get("certified")),
        "reason": str(cert.get("reason", "not_certified")),
        "answer": str(cert.get("answer", "")),
    }


def _certify_declarative(
    program: Any | None, core_id: str, prompt: str, derivation: str,
    expected: str | None,
) -> tuple[dict[str, Any], str | None]:
    spec, spec_sha, spec_err = _resolve_declarative_spec(program, core_id)
    if spec_err is not None or spec is None:
        return _noncert_base(
            core_id, prompt, derivation, spec_err or "declarative_spec_unavailable",
            expected=expected,
        ), None
    cert = _noncert_base(core_id, prompt, derivation, "derivation_rejected",
                         expected=expected)
    cert["spec_sha256"] = spec_sha
    trusted = expected
    if trusted is None:
        if CORE_SPECS[core_id]["requires_gold_answer"]:
            cert["reason"] = "missing_gold_answer"
            return cert, spec_sha
        try:
            res = execute_declarative_core(spec, prompt)
        except Exception as exc:  # noqa: BLE001 - deterministic abstain reason
            cert["reason"] = f"exact_core_error:{type(exc).__name__}"
            return cert, spec_sha
        if not res.get("solved"):
            cert["reason"] = f"declarative_error:{res.get('reason', 'unsolved')}"
            return cert, spec_sha
        trusted = str(res["answer"])
    try:
        result = declarative_certify(spec, prompt, derivation, str(trusted))
    except Exception as exc:  # noqa: BLE001
        cert["reason"] = f"exact_core_error:{type(exc).__name__}"
        return cert, spec_sha
    if not result.get("certified"):
        cert["reason"] = str(result.get("reason", "derivation_rejected"))
        return cert, spec_sha
    dual = dual_core.dual_check(
        core_id, prompt, derivation=derivation, gold_answer=str(trusted),
        primary_answer=str(trusted),
    )
    if not dual["agreed"]:
        cert["reason"] = str(dual["reason"])
        return cert, spec_sha
    cert["certified"] = True
    cert["answer"] = str(trusted)
    cert["reason"] = str(result.get("reason", "exact_replay_certified"))
    return cert, spec_sha


def _certify_with_mode(
    program: Any | None, core_id: str, prompt: str, derivation: str,
    expected: str | None, mode: str,
) -> dict[str, Any]:
    if core_id not in CORE_SPECS:
        return {"core_id": core_id, "certified": False, "answer": "",
                "reason": "unknown_core", "execution_path": mode}
    if mode == "incumbent":
        cert = _certify_incumbent(core_id, prompt, derivation, expected)
        cert["execution_path"] = "incumbent"
        return cert
    if mode == "declarative":
        cert, spec_sha = _certify_declarative(
            program, core_id, prompt, derivation, expected
        )
        cert["execution_path"] = "declarative"
        if spec_sha is not None:
            cert["spec_sha256"] = spec_sha
        return cert
    if mode != "dual":
        return {"core_id": core_id, "certified": False, "answer": "",
                "reason": f"invalid_mode:{mode}", "execution_path": str(mode)}
    inc = _certify_incumbent(core_id, prompt, derivation, expected)
    dec, spec_sha = _certify_declarative(
        program, core_id, prompt, derivation, expected
    )
    inc_ok, dec_ok = bool(inc["certified"]), bool(dec["certified"])
    answers_agree = bool(
        inc_ok and dec_ok
        and dual_core.answers_agree(core_id, inc.get("answer", ""),
                                    dec.get("answer", ""))
    )
    agreed = (inc_ok == dec_ok) and ((not inc_ok) or answers_agree)
    dual_detail = {
        "agreed": agreed,
        "reason": (
            "incumbent_declarative_agreed" if (agreed and inc_ok)
            else "incumbent_declarative_rejected" if agreed
            else "dual_mode_disagreement"
        ),
        "incumbent_certified": inc_ok,
        "declarative_certified": dec_ok,
        "incumbent_answer": inc.get("answer", ""),
        "declarative_answer": dec.get("answer", ""),
        "incumbent_reason": inc.get("reason", ""),
        "declarative_reason": dec.get("reason", ""),
    }
    base = _noncert_base(core_id, prompt, derivation, "dual_mode_rejected",
                         expected=expected)
    base["execution_path"] = "dual"
    base["dual_check"] = dual_detail
    if spec_sha is not None:
        base["spec_sha256"] = spec_sha
    if not agreed:
        base["reason"] = "dual_mode_disagreement"
        return base
    if not inc_ok:
        base["reason"] = "dual_mode_rejected"
        return base
    base["certified"] = True
    base["answer"] = str(inc["answer"])
    base["reason"] = "dual_mode_agreed"
    return base


def _incumbent_solve(core_id: str, prompt: str) -> tuple[str, str]:
    """Compute canonical answer+derivation with the incumbent exact solver."""
    if core_id == "ast_boolean":
        from organforge.grounding.exact_core_solver import solve_boolean_expression

        expr_line = next(
            (ln.strip() for ln in prompt.splitlines()
             if re.search(r"\b(True|False)\b", ln)
             and re.search(r"\b(and|or|not)\b", ln)
             and not ln.strip().lower().startswith("end with")),
            "",
        )
        res = solve_boolean_expression(f"Evaluate:\n{expr_line}")
        if not res["solved"]:
            raise ValueError(f"Boolean exact core failed: {res.get('reason')}")
        return str(res["answer"]), str(res["derivation"])
    if core_id == "bbh_boolean":
        from organforge.grounding.exact_core_solver import solve_boolean_expression

        res = solve_boolean_expression(prompt)
        if not res["solved"]:
            raise ValueError(f"BBH exact core failed: {res.get('reason')}")
        return str(res["answer"]), str(res["derivation"])
    if core_id == "z8_ledger":
        from organforge.grounding.t9_verifier import _ledger_oracle, _ledger_parser

        fields = _ledger_parser(prompt.splitlines()[0]).fields
        initial = int(fields["initial_balance"])
        ops = [tuple(op) for op in fields["operations"]]
        steps = [initial]
        balance = initial
        for op, amount in ops:
            balance = (
                balance + int(amount) if op == "DEPOSIT" else balance - int(amount)
            )
            steps.append(balance)
        answer = str(_ledger_oracle(fields))
        chunks = [f"s{i}={value}" for i, value in enumerate(steps)]
        chunks.append(f"answer:{answer}")
        return answer, ";".join(chunks)
    if core_id == "z4_kv_arith":
        from organforge.grounding.exact_core_solver import _eval_arith_ast
        from organforge.grounding.t9_verifier import _parse_kv_core

        parsed = _parse_kv_core(prompt.splitlines()[0])
        fields, compute = parsed["fields"], parsed["compute"]
        if not compute:
            raise ValueError("missing compute expression")

        def _subst(match: re.Match[str]) -> str:
            name = match.group(1)
            return str(fields.get(name, name))

        substituted = re.sub(r"\b([A-Za-z_][A-Za-z0-9_]*)\b", _subst, compute)
        value = _eval_arith_ast(ast.parse(substituted, mode="eval").body)
        answer = str(exact_answer(core_id, prompt))
        derivation = f"<<{substituted}={value:.9f}>>;answer:{answer}"
        return answer, derivation
    answer = exact_answer(core_id, prompt)
    derivation = exact_derivation(core_id, prompt)
    if not derivation:
        raise ValueError("derivation_unavailable")
    return str(answer), str(derivation)


def _solve_path(
    program: Any | None, core_id: str, prompt: str, mode: str,
) -> dict[str, Any]:
    """Compute answer+derivation via one execution mode (solve path)."""
    if core_id not in CORE_SPECS:
        return {"solved": False, "status": "error", "reason": "unknown_core",
                "answer": "", "derivation": "", "execution_path": mode}
    if mode == "incumbent":
        try:
            answer, derivation = _incumbent_solve(core_id, prompt)
        except _EXACT_ERRORS as exc:
            return {"solved": False, "status": "abstain",
                    "reason": f"exact_core_error:{type(exc).__name__}",
                    "answer": "", "derivation": "", "execution_path": mode}
        return {"solved": True, "status": "certified", "reason": "exact_core",
                "answer": str(answer), "derivation": str(derivation),
                "execution_path": mode}
    if mode == "declarative":
        spec, spec_sha, spec_err = _resolve_declarative_spec(program, core_id)
        if spec_err is not None or spec is None:
            status = "error" if spec_err in {
                "unknown_core", "invalid_declarative_spec",
                "invalid_declarative_spec_entry", "spec_digest_mismatch",
            } else "abstain"
            return {"solved": False, "status": status,
                    "reason": spec_err or "declarative_spec_unavailable",
                    "answer": "", "derivation": "", "execution_path": mode}
        try:
            res = execute_declarative_core(spec, prompt)
        except Exception as exc:  # noqa: BLE001
            return {"solved": False, "status": "abstain",
                    "reason": f"declarative_error:{type(exc).__name__}",
                    "answer": "", "derivation": "",
                    "execution_path": mode, "spec_sha256": spec_sha}
        if not res.get("solved"):
            return {"solved": False, "status": "abstain",
                    "reason": f"declarative_error:{res.get('reason', 'unsolved')}",
                    "answer": "", "derivation": "",
                    "execution_path": mode, "spec_sha256": spec_sha}
        return {"solved": True, "status": "certified",
                "reason": str(res.get("reason", "declarative_core")),
                "answer": str(res["answer"]), "derivation": str(res["derivation"]),
                "execution_path": mode, "spec_sha256": spec_sha}
    if mode == "dual":
        inc = _solve_path(program, core_id, prompt, "incumbent")
        dec = _solve_path(program, core_id, prompt, "declarative")
        agreed = bool(
            inc["solved"] and dec["solved"]
            and dual_core.answers_agree(core_id, inc["answer"], dec["answer"])
        )
        dual_detail = {
            "agreed": agreed,
            "reason": "incumbent_declarative_agreed" if agreed
            else "dual_mode_disagreement",
            "incumbent_answer": inc.get("answer", ""),
            "declarative_answer": dec.get("answer", ""),
            "incumbent_reason": inc.get("reason", ""),
            "declarative_reason": dec.get("reason", ""),
        }
        if not agreed:
            inc_status, dec_status = inc["status"], dec["status"]
            status = "error" if inc_status == "error" or dec_status == "error" else "abstain"
            return {"solved": False, "status": status,
                    "reason": "dual_mode_disagreement", "answer": "",
                    "derivation": "", "execution_path": "dual",
                    "dual_check": dual_detail,
                    **({"spec_sha256": dec["spec_sha256"]}
                       if dec.get("spec_sha256") else {})}
        if inc["derivation"] != dec["derivation"]:
            return {"solved": False, "status": "abstain",
                    "reason": "dual_derivation_disagreement", "answer": "",
                    "derivation": "", "execution_path": "dual",
                    "dual_check": {**dual_detail, "agreed": False,
                                   "reason": "derivation_disagreement"}}
        return {"solved": True, "status": "certified",
                "reason": "dual_mode_agreed", "answer": str(inc["answer"]),
                "derivation": str(inc["derivation"]), "execution_path": "dual",
                "dual_check": dual_detail,
                **({"spec_sha256": dec["spec_sha256"]}
                   if dec.get("spec_sha256") else {})}
    return {"solved": False, "status": "error",
            "reason": f"invalid_mode:{mode}", "answer": "", "derivation": "",
            "execution_path": str(mode)}


def _draft_receipt(
    program: Any | None, core_id: str, prompt: str, derivation: str,
    expected: str | None, cert: dict[str, Any],
) -> dict[str, Any]:
    pdig = program.program_digest() if hasattr(program, "program_digest") else ""
    hfp = (
        next(iter(program.host_fingerprints.values()), "")
        if hasattr(program, "host_fingerprints") else ""
    )
    receipt: dict[str, Any] = {
        "capability_id": getattr(program, "program_id", "capability"),
        "core": core_id,
        "core_id": core_id,
        "selector_token": CORE_SPECS[core_id]["selector"],
        "core_spec_sha256": core_spec_digest(core_id),
        "derivation_sha256": sha256_canonical(derivation),
        "host_fingerprint": hfp,
        "manifest_sha256": pdig,
        "program_digest": pdig,
        "prompt": prompt,
        "derivation": derivation,
        "expected": expected,
        "answer": str(cert.get("answer", "")),
        "certified": bool(cert.get("certified")),
        "reason": str(cert.get("reason", "")),
    }
    include_meta = bool(getattr(program, "execution_modes", None))
    if include_meta or cert.get("execution_path") not in (None, "incumbent"):
        receipt["execution_path"] = cert.get("execution_path", "incumbent")
    if "spec_sha256" in cert:
        receipt["spec_sha256"] = cert["spec_sha256"]
    if "dual_check" in cert:
        receipt["dual_check"] = cert["dual_check"]
    receipt["receipt_sha256"] = sha256_canonical(receipt)
    return receipt


def _envelope(
    *, status: str, core_id: str, reason: str, answer: str = "",
    derivation: str = "", receipt: dict[str, Any] | None = None,
    proof: dict[str, Any] | None = None, program: Any | None = None,
    cert: dict[str, Any] | None = None, cost: dict[str, Any] | None = None,
    policy: dict[str, Any] | None = None, evidence_level: str | None = None,
    certification_scope: str | None = None, skill_id: str = "",
) -> dict[str, Any]:
    cert = cert or {}
    pdig = program.program_digest() if hasattr(program, "program_digest") else ""
    exact = evidence_level is None
    ev_level = evidence_level or "exact_certified"
    scope = certification_scope or (
        "per_answer" if status == "certified" else "none"
    )
    answered = status in ("certified", "proposal") and not (
        exact and status == "proposal"
    )
    env: dict[str, Any] = {
        "format": ENVELOPE_FORMAT,
        "status": status,
        "answer": str(answer) if answered else "",
        "derivation": str(derivation) if status == "certified" else "",
        "receipt": receipt if status in ("certified", "proposal") else None,
        "proof": proof,
        "program_digest": pdig,
        "core_id": core_id,
        "skill_id": skill_id,
        "selector_token": CORE_SPECS.get(core_id, {}).get("selector", ""),
        "core_spec_sha256": (
            core_spec_digest(core_id) if core_id in CORE_SPECS else ""
        ),
        "spec_sha256": str(cert.get("spec_sha256", "")),
        "execution_path": str(cert.get("execution_path", "incumbent")),
        "dual_check": cert.get("dual_check"),
        "evidence_level": ev_level,
        "certification_scope": scope,
        "cost": cost or {"cpu_only": True, "certifier_calls": 1},
        "policy": policy or {
            "expiry": getattr(program, "metadata", {}).get("expiry")
            if hasattr(program, "metadata") else None,
            "revocable": False,
        },
        "reason": str(reason),
    }
    return env


def _repair_hints(core_id: str, reason: str) -> list[str]:
    if reason == "missing_gold_answer":
        return ["provide_expected_gold_answer_and_gold_rationale"]
    if reason.startswith("declarative_spec") or reason.startswith("invalid_declarative"):
        return ["use_incumbent_mode_or_bind_valid_declarative_spec"]
    if reason.startswith("spec_digest"):
        return ["reject_manifest_spec_and_rebind_digest"]
    if reason in ("unknown_core",):
        return ["select_core_from_manifest_capability_cards"]
    if reason in ("derivation_rejected", "expected_answer_mismatch"):
        return ["regenerate_derivation_with_exact_core", "verify_prompt_and_expected"]
    if reason.startswith("exact_core_error"):
        return ["check_prompt_format_and_abstain_if_unsolvable"]
    if reason.startswith("dual_"):
        return ["abstain_on_path_disagreement", "do_not_emit_certified_answer"]
    return ["verify_candidate_with_exact_core"]


class CoreRuntime:
    """Manifest-bound runtime for certified exact-core operations."""

    def __init__(self, program: Any | None = None):
        self.program = program

    def mode_for(self, core_id: str, mode: str | None = None) -> str:
        if mode is not None:
            return str(mode)
        modes = getattr(self.program, "execution_modes", None) if self.program else None
        if isinstance(modes, dict) and core_id in modes:
            return str(modes[core_id])
        return "incumbent"

    def solve(
        self,
        prompt: str,
        *,
        core_id: str,
        derivation: str | None = None,
        expected: str | None = None,
        mode: str | None = None,
    ) -> dict[str, Any]:
        path_mode = self.mode_for(core_id, mode)
        if core_id not in CORE_SPECS:
            return _envelope(status="error", core_id=core_id,
                             reason="unknown_core", program=self.program,
                             cert={"execution_path": path_mode})
        if path_mode not in VALID_EXECUTION_MODES:
            return _envelope(status="error", core_id=core_id,
                             reason=f"invalid_mode:{path_mode}",
                             program=self.program,
                             cert={"execution_path": path_mode})
        if derivation is None:
            if core_id == "gsm8k_arith":
                return _envelope(
                    status="abstain", core_id=core_id,
                    reason="missing_gold_answer", program=self.program,
                    cert={"execution_path": path_mode},
                )
            solved = _solve_path(self.program, core_id, prompt, path_mode)
            if not solved["solved"]:
                return _envelope(
                    status=solved["status"], core_id=core_id,
                    reason=solved["reason"], program=self.program,
                    cert=solved,
                )
            derivation = str(solved["derivation"])
            if expected is None:
                expected = str(solved["answer"])
        cert = _certify_with_mode(
            self.program, core_id, prompt, str(derivation), expected, path_mode
        )
        if not cert.get("certified"):
            return _envelope(
                status="error" if cert.get("reason") in {
                    "unknown_core", "invalid_declarative_spec",
                    "invalid_declarative_spec_entry", "spec_digest_mismatch",
                    "invalid_mode",
                } or str(cert.get("reason", "")).startswith("invalid_mode") else "abstain",
                core_id=core_id, reason=str(cert.get("reason", "not_certified")),
                program=self.program, cert=cert,
            )
        receipt = _draft_receipt(
            self.program, core_id, prompt, str(derivation), expected, cert
        )
        return _envelope(
            status="certified", core_id=core_id,
            reason=str(cert.get("reason", "certified")),
            answer=str(cert.get("answer", "")), derivation=str(derivation),
            receipt=receipt, program=self.program, cert=cert,
        )

    def verify_candidate(
        self,
        candidate: Any,
        *,
        prompt: str | None = None,
        core_id: str | None = None,
        expected: str | None = None,
        mode: str | None = None,
    ) -> dict[str, Any]:
        candidate_answer: str | None = None
        if isinstance(candidate, str):
            derivation = candidate
        elif isinstance(candidate, dict):
            derivation = candidate.get("derivation")
            if candidate.get("prompt") is not None and prompt is None:
                prompt = candidate.get("prompt")
            if candidate.get("core_id") is not None and core_id is None:
                core_id = candidate.get("core_id")
            if candidate.get("expected") is not None and expected is None:
                expected = candidate.get("expected")
            if candidate.get("answer") is not None:
                candidate_answer = str(candidate.get("answer"))
        else:
            derivation = None
        if core_id is None or prompt is None:
            return _envelope(
                status="error", core_id=core_id or "",
                reason="missing_verify_context", program=self.program,
            )
        if core_id not in CORE_SPECS:
            return _envelope(status="error", core_id=core_id,
                             reason="unknown_core", program=self.program)
        if not isinstance(derivation, str) or not derivation.strip():
            return _envelope(
                status="abstain", core_id=core_id,
                reason="missing_derivation", program=self.program,
                cert={"execution_path": self.mode_for(core_id, mode)},
            )
        path_mode = self.mode_for(core_id, mode)
        cert = _certify_with_mode(
            self.program, core_id, prompt, derivation, expected, path_mode
        )
        if not cert.get("certified"):
            reason = str(cert.get("reason", "derivation_rejected"))
            status = "error" if reason in {
                "unknown_core", "invalid_declarative_spec",
                "invalid_declarative_spec_entry", "spec_digest_mismatch",
            } or reason.startswith("invalid_mode") else "abstain"
            env = _envelope(
                status=status, core_id=core_id, reason=reason,
                program=self.program, cert=cert,
            )
            env["repair_hints"] = _repair_hints(core_id, reason)
            return env
        if candidate_answer is not None and not dual_core.answers_agree(
            core_id, candidate_answer, str(cert.get("answer", ""))
        ):
            env = _envelope(
                status="abstain", core_id=core_id,
                reason="candidate_answer_mismatch", program=self.program,
                cert=cert,
            )
            env["repair_hints"] = ["use_certified_answer"]
            return env
        receipt = _draft_receipt(
            self.program, core_id, prompt, derivation, expected, cert
        )
        env = _envelope(
            status="certified", core_id=core_id,
            reason=str(cert.get("reason", "certified")),
            answer=str(cert.get("answer", "")), derivation=derivation,
            receipt=receipt, program=self.program, cert=cert,
        )
        env["repair_hints"] = []
        return env

    def route(
        self,
        prompt: str,
        *,
        core_id: str | None = None,
        skill_id: str | None = None,
    ) -> dict[str, Any]:
        program = self.program
        routing = getattr(program, "hybrid_routing", {}) if program else {}
        routing = routing if isinstance(routing, dict) else {}
        skills = getattr(program, "neural_skills", {}) if program else {}
        skills = skills if isinstance(skills, dict) else {}
        refs = set(getattr(program, "core_refs", []) or []) if program else set()
        order = routing.get("fallback_order", ["exact_core", "pipeline", "neural_skill", "abstain"])
        selected: list[dict[str, Any]] = []
        if core_id is not None:
            if core_id not in refs or core_id not in CORE_SPECS:
                return {"route": "error", "reason": "unknown_core", "at_most_one": True}
            selected.append({"route": "exact_core", "core_id": core_id})
        prefix = routing.get("skill_prefix")
        target_skill = skill_id or routing.get("neural_skill_id")
        if skill_id is not None:
            if skill_id not in skills:
                return {"route": "error", "reason": "unknown_neural_skill", "at_most_one": True}
            selected.append({"route": "neural_skill", "skill_id": skill_id})
        elif prefix and target_skill in skills and prompt.startswith(str(prefix)):
            selected.append({"route": "neural_skill", "skill_id": str(target_skill)})
        if len(selected) > 1:
            return {"route": "error", "reason": "multiple_routes_forbidden", "at_most_one": False}
        if selected:
            return {**selected[0], "at_most_one": True}
        for arm in order:
            if arm == "abstain":
                break
            if arm == "exact_core" and core_id is None:
                continue
            if arm == "neural_skill" and not skills:
                continue
        return {"route": "abstain", "reason": "no_route_matched", "at_most_one": True}

    def solve_neural_skill(
        self,
        prompt: str,
        *,
        skill_id: str,
        prediction: Any,
        confidence: float | None = None,
        split_sha256: str = "",
        cost: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        program = self.program
        skills = getattr(program, "neural_skills", {}) if program else {}
        if not isinstance(skills, dict) or skill_id not in skills:
            return _envelope(
                status="error", core_id="", skill_id=skill_id,
                reason="unknown_neural_skill", program=program,
                evidence_level="statistical_skill",
                certification_scope="statistical_only",
            )
        entry = skills[skill_id]
        routing = getattr(program, "hybrid_routing", {}) if program else {}
        threshold = (routing or {}).get("abstain_threshold")
        if threshold is not None and (
            confidence is None or float(confidence) < float(threshold)
        ):
            return _envelope(
                status="abstain", core_id="", skill_id=skill_id,
                reason="below_abstain_threshold", program=program,
                evidence_level="statistical_skill",
                certification_scope="statistical_only",
            )
        if isinstance(prediction, dict):
            answer = str(prediction.get("answer", ""))
            skill_receipt_extra = {
                k: prediction[k] for k in ("item_id", "prediction_confidence")
                if k in prediction
            }
        else:
            answer = str(prediction)
            skill_receipt_extra = {}
        pdig = program.program_digest() if hasattr(program, "program_digest") else ""
        receipt: dict[str, Any] = {
            "format": "organforge-neural-skill-receipt-v1",
            "program_digest": pdig,
            "skill_id": skill_id,
            "skill_spec_sha256": entry.get("skill_spec_sha256", ""),
            "socket_sha256": entry.get("socket_sha256", ""),
            "host_fingerprint_ref": entry.get("host_fingerprint_ref", ""),
            "split_sha256": split_sha256,
            "gate": entry.get("gate", {}),
            "prompt_sha256": sha256_canonical({"prompt": prompt}),
            "answer": answer,
            "confidence": confidence,
            "evidence_level": "statistical_skill",
            "certification_scope": "statistical_only",
            "certified": False,
            **skill_receipt_extra,
        }
        receipt["receipt_sha256"] = sha256_canonical(receipt)
        return _envelope(
            status="proposal", core_id="", skill_id=skill_id,
            reason="statistical_skill_proposal", answer=answer,
            receipt=receipt, program=program,
            cost=cost or {"cpu_only": True, "skill_calls": 1},
            evidence_level="statistical_skill",
            certification_scope="statistical_only",
        )

    def solve_hybrid(
        self,
        prompt: str,
        *,
        predictor: Any | None = None,
        core_id: str | None = None,
        skill_id: str | None = None,
        derivation: str | None = None,
        expected: str | None = None,
        mode: str | None = None,
        confidence: float | None = None,
        split_sha256: str = "",
    ) -> dict[str, Any]:
        decision = self.route(prompt, core_id=core_id, skill_id=skill_id)
        route = decision.get("route")
        if route == "exact_core":
            return self.solve(
                prompt, core_id=str(decision["core_id"]), derivation=derivation,
                expected=expected, mode=mode,
            )
        if route == "neural_skill":
            sid = str(decision["skill_id"])
            if predictor is None:
                return _envelope(
                    status="abstain", core_id="", skill_id=sid,
                    reason="neural_predictor_unavailable", program=self.program,
                    evidence_level="statistical_skill",
                    certification_scope="statistical_only",
                )
            pred = predictor(prompt) if callable(predictor) else predictor
            return self.solve_neural_skill(
                prompt, skill_id=sid, prediction=pred, confidence=confidence,
                split_sha256=split_sha256,
            )
        return _envelope(
            status="error" if route == "error" else "abstain",
            core_id=core_id or "", skill_id=skill_id or "",
            reason=str(decision.get("reason", "no_route_matched")),
            program=self.program,
        )

    def verify_neural_receipt(self, receipt: dict[str, Any]) -> dict[str, Any]:
        program = self.program
        skills = getattr(program, "neural_skills", {}) if program else {}
        sid = receipt.get("skill_id")
        entry = skills.get(sid) if isinstance(skills, dict) else None
        checks = {
            "format": receipt.get("format") == "organforge-neural-skill-receipt-v1",
            "skill_bound": entry is not None,
            "evidence_never_certified": (
                receipt.get("evidence_level") == "statistical_skill"
                and receipt.get("certification_scope") == "statistical_only"
                and receipt.get("certified") is False
            ),
            "program_digest": (
                not program
                or receipt.get("program_digest") == program.program_digest()
            ),
        }
        if entry is not None:
            checks["skill_spec_sha256"] = (
                receipt.get("skill_spec_sha256") == entry.get("skill_spec_sha256")
            )
            checks["socket_sha256"] = (
                receipt.get("socket_sha256") == entry.get("socket_sha256")
            )
            checks["host_fingerprint_ref"] = (
                receipt.get("host_fingerprint_ref") == entry.get("host_fingerprint_ref")
            )
            checks["gate"] = receipt.get("gate") == entry.get("gate")
        base = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
        checks["receipt_sha256"] = (
            receipt.get("receipt_sha256") == sha256_canonical(base)
        )
        return {"ok": all(checks.values()), "checks": checks}

    def replay_receipt(self, receipt: dict[str, Any],
                       *, prompt: str | None = None,
                       derivation: str | None = None,
                       expected: str | None = None
                       ) -> dict[str, Any]:
        if receipt.get("format") in {
            "organforge-pipeline-receipt-v1", "organforge-pipeline-receipt-v2"
        }:
            from organforge.capability.pipeline import verify_pipeline_receipt

            res = verify_pipeline_receipt(receipt)
            return {"status": "certified" if res["verified"] else "abstain",
                    "verified": bool(res["verified"]), **res}
        if "receipt_sha256" in receipt:
            payload = {
                k: v for k, v in receipt.items()
                if k not in ("receipt_sha256", "payload_sha256", "merkle")
            }
            if receipt.get("receipt_sha256") != sha256_canonical(payload):
                return {
                    "status": "abstain", "verified": False,
                    "reason": "receipt_sha256_mismatch",
                    "checks": {"receipt_sha256": False},
                }
        res = verify_delegation_receipt(
            receipt,
            prompt=receipt.get("prompt", prompt or ""),
            derivation=receipt.get("derivation", derivation or ""),
            expected=receipt.get("expected", expected),
            program_digest=receipt.get("program_digest"),
            host_fingerprint=receipt.get("host_fingerprint"),
        )
        return {"status": "certified" if res["verified"] else "abstain",
                "verified": bool(res["verified"]), **res}

    def describe(self) -> dict[str, Any]:
        return describe_capabilities(self.program)


def describe_capabilities(program: Any | None) -> dict[str, Any]:
    """Generate capability cards and tool schema from a manifest."""
    metadata = getattr(program, "metadata", {}) if program else {}
    metadata = metadata if isinstance(metadata, dict) else {}
    core_refs = list(getattr(program, "core_refs", list(CORE_SPECS))) if program else list(CORE_SPECS)
    modes_map = getattr(program, "execution_modes", {}) if program else {}
    modes_map = modes_map if isinstance(modes_map, dict) else {}
    declarative = getattr(program, "declarative_cores", {}) if program else {}
    declarative = declarative if isinstance(declarative, dict) else {}
    examples = metadata.get("examples", {})
    examples = examples if isinstance(examples, dict) else {}
    limits = metadata.get("limits", {
        "max_declarative_statements": 256,
        "max_prompt_bytes": 65536,
        "max_steps_per_execution": 1,
    })
    cost = metadata.get("cost", {"cpu_only": True, "certifier": "exact_replay"})
    coverage_stats = metadata.get("coverage_stats", {
        "source": "unreported", "verified_coverage": None, "abstention_rate": None,
    })
    cards: list[dict[str, Any]] = []
    for core_id in core_refs:
        if core_id not in CORE_SPECS:
            continue
        spec = CORE_SPECS[core_id]
        mode = str(modes_map.get(core_id, "incumbent"))
        entry = declarative.get(core_id)
        card: dict[str, Any] = {
            "core_id": core_id,
            "selector_token": spec["selector"],
            "family": spec["family"],
            "derivation_format": spec["derivation_format"],
            "requires_gold_answer": bool(spec["requires_gold_answer"]),
            "core_spec_sha256": core_spec_digest(core_id),
            "verifier_ref": spec["verifier_ref"],
            "default_execution_mode": mode,
            "supported_modes": (
                ["incumbent", "declarative", "dual"] if entry or core_id in DECLARATIVE_SPEC_FACTORIES
                else ["incumbent"]
            ),
            "declarative_spec_sha256": (
                entry.get("spec_sha256") if isinstance(entry, dict) else None
            ),
            "example_prompts": list(examples.get(core_id, [
                _CORE_EXAMPLES.get(core_id, f"{core_id} prompt...")
            ])),
            "limits": limits,
            "cost": cost,
            "coverage_stats": coverage_stats,
        }
        cards.append(card)
    core_enum = [c["core_id"] for c in cards]
    modes_enum = list(VALID_EXECUTION_MODES)
    tool_schemas = [
        {
            "type": "function",
            "function": {
                "name": "organforge_solve",
                "description": "Delegate to a certified exact core and get a typed envelope.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "prompt": {"type": "string"},
                        "core_id": {"type": "string", "enum": core_enum},
                        "mode": {"type": "string", "enum": modes_enum},
                        "derivation": {"type": "string"},
                        "expected": {"type": "string"},
                    },
                    "required": ["prompt", "core_id"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "organforge_verify",
                "description": "Verify a candidate derivation/answer against the certified oracle.",
                "parameters": {
                    "type": "object",
                    "properties": {
                        "prompt": {"type": "string"},
                        "core_id": {"type": "string", "enum": core_enum},
                        "derivation": {"type": "string"},
                        "answer": {"type": "string"},
                        "expected": {"type": "string"},
                        "mode": {"type": "string", "enum": modes_enum},
                    },
                    "required": ["prompt", "core_id", "derivation"],
                },
            },
        },
        {
            "type": "function",
            "function": {
                "name": "organforge_describe_capabilities",
                "description": "Return manifest-generated capability cards and tool schemas.",
                "parameters": {"type": "object", "properties": {}},
            },
        },
        {
            "type": "function",
            "function": {
                "name": "organforge_replay_receipt",
                "description": "Replay and verify a standalone or pipeline receipt offline.",
                "parameters": {
                    "type": "object",
                    "properties": {"receipt": {"type": "object"}},
                    "required": ["receipt"],
                },
            },
        },
    ]
    return {
        "format": CAPABILITY_CARD_FORMAT,
        "schema_version": getattr(program, "schema_version", "unreported") if program else "unreported",
        "program_id": getattr(program, "program_id", "unmanaged") if program else "unmanaged",
        "program_digest": program.program_digest() if hasattr(program, "program_digest") else "",
        "core_specs_sha256": (
            (getattr(program, "verifier", {}) or {}).get("core_specs_sha256", "")
            if program else core_specs_digest(list(CORE_SPECS))
        ),
        "version": metadata.get("version", "v10"),
        "cores": cards,
        "tools": tool_schemas,
    }


def solve(program: Any | None, prompt: str, **kwargs: Any) -> dict[str, Any]:
    return CoreRuntime(program).solve(prompt, **kwargs)


def verify_candidate(program: Any | None, candidate: Any, **kwargs: Any) -> dict[str, Any]:
    return CoreRuntime(program).verify_candidate(candidate, **kwargs)


__all__ = [
    "CAPABILITY_CARD_FORMAT", "ENVELOPE_FORMAT", "CoreRuntime",
    "describe_capabilities", "solve", "verify_candidate",
]
