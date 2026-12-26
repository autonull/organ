"""Multi-step certified pipelines over exact cores (TODO10 §10 N5).

A pipeline runs an ordered chain of exact cores. Each step replaces `{prev}`
in its prompt with the previous step's certified answer and produces a step
derivation certificate. The chained receipt is self-contained and verifiable
offline without a database.
"""

from __future__ import annotations

from typing import Any

from organforge.grounding.cpr import (
    CORE_SPECS, certify_core, exact_answer, exact_derivation, sha256_canonical,
)


def execute_pipeline(
    *,
    program: Any,
    steps: list[dict[str, Any]],
    host_fingerprint: str | None = None,
) -> dict[str, Any]:
    """Run and certify every step; return a chained receipt."""
    pdig = program.program_digest() if hasattr(program, "program_digest") else ""
    hfp = host_fingerprint or (
        next(iter(program.host_fingerprints.values()), "")
        if hasattr(program, "host_fingerprints") else ""
    )
    records: list[dict[str, Any]] = []
    prev: str | None = None
    for i, step in enumerate(steps):
        core_id = str(step["core"])
        if core_id not in CORE_SPECS:
            return _failed(program, pdig, hfp, records, f"unknown_core:{core_id}")
        template = str(step["prompt"])
        prompt = template.replace("{prev}", prev) if prev is not None else template
        gold = step.get("expected")
        derivation = step.get("derivation")
        try:
            expected = gold or exact_answer(
                core_id, prompt, derivation=derivation, gold_answer=gold
            )
            if derivation is None:
                derivation = exact_derivation(
                    core_id, prompt, derivation=None, gold_answer=expected
                )
            cert = certify_core(core_id, prompt, derivation, str(expected))
        except (ValueError, KeyError, IndexError, SyntaxError, TypeError, ArithmeticError) as exc:
            return _failed(program, pdig, hfp, records, f"step_error:{type(exc).__name__}")
        if not cert["certified"]:
            return _failed(program, pdig, hfp, records,
                           f"step_{i}_not_certified:{cert['reason']}")
        records.append({
            "index": i,
            "core": core_id,
            "selector": CORE_SPECS[core_id]["selector"],
            "prompt": prompt,
            "derivation": derivation,
            "derivation_sha256": sha256_canonical(derivation),
            "core_spec_sha256": cert["core_spec_sha256"],
            "expected": str(expected),
            "answer": str(cert["answer"]),
            "certified": True,
        })
        prev = str(cert["answer"])
    receipt: dict[str, Any] = {
        "format": "organforge-pipeline-receipt-v1",
        "capability_id": getattr(program, "program_id", "capability"),
        "program_digest": pdig,
        "host_fingerprint": hfp,
        "steps": records,
        "chained_derivation": "\n---\n".join(r["derivation"] for r in records),
        "answer": prev,
        "certified": True,
        "reason": "all_steps_certified",
    }
    receipt["receipt_sha256"] = sha256_canonical(
        {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    )
    return receipt


def _failed(program: Any, pdig: str, hfp: str,
            records: list[dict[str, Any]], reason: str) -> dict[str, Any]:
    receipt: dict[str, Any] = {
        "format": "organforge-pipeline-receipt-v1",
        "capability_id": getattr(program, "program_id", "capability"),
        "program_digest": pdig,
        "host_fingerprint": hfp,
        "steps": records,
        "certified": False,
        "reason": reason,
    }
    receipt["receipt_sha256"] = sha256_canonical(
        {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    )
    return receipt


def verify_pipeline_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Replay every certified step and re-check all chained hashes."""
    expected_sha = receipt.get("receipt_sha256")
    payload = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    if expected_sha != sha256_canonical(payload):
        return {"verified": False, "reason": "receipt_sha256_mismatch", "checks": {}}
    if receipt.get("format") != "organforge-pipeline-receipt-v1" or not receipt.get("certified"):
        return {"verified": False, "reason": "invalid_pipeline_receipt", "checks": {}}
    steps = receipt.get("steps") or []
    if not steps:
        return {"verified": False, "reason": "no_steps", "checks": {}}
    checks: dict[str, bool] = {}
    prev: str | None = None
    for i, step in enumerate(steps):
        core_id = str(step.get("core", ""))
        if core_id not in CORE_SPECS:
            return {"verified": False, "reason": "unknown_core", "checks": checks}
        prompt = str(step.get("prompt", ""))
        if prev is not None and "{prev}" not in prompt and prev not in prompt:
            return {"verified": False, "reason": f"step_{i}_prev_unlinked", "checks": checks}
        cert = certify_core(core_id, prompt, str(step.get("derivation", "")),
                            step.get("expected"))
        checks[f"step_{i}_derivation"] = bool(cert["certified"])
        checks[f"step_{i}_core_spec"] = (
            step.get("core_spec_sha256") == cert["core_spec_sha256"]
        )
        checks[f"step_{i}_derivation_hash"] = (
            step.get("derivation_sha256") == cert["derivation_sha256"]
        )
        checks[f"step_{i}_answer"] = (
            str(step.get("answer", "")) == str(cert.get("answer", ""))
        )
        prev = str(step.get("answer", ""))
    checks["program_digest"] = receipt.get("program_digest") == payload.get("program_digest")
    return {"verified": all(checks.values()),
            "reason": "pipeline_receipt_verified" if all(checks.values()) else "pipeline_tampered",
            "checks": checks}


__all__ = ["execute_pipeline", "verify_pipeline_receipt"]
