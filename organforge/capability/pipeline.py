"""Multi-step certified pipelines over exact cores (TODO10 §10 N5).

A pipeline runs an ordered chain of exact cores. Each step replaces `{prev}`
in its prompt with the previous step's certified answer and produces a step
derivation certificate. The chained receipt is self-contained and verifiable
offline without a database.
"""

from __future__ import annotations

import copy
import re
from typing import Any

from organforge.grounding.cpr import (
    CORE_SPECS, certify_core, exact_answer, exact_derivation, sha256_canonical,
)

DEFAULT_AUTHORIZED_PIPELINES: dict[str, dict[str, Any]] = {
    "convert_then_eval": {
        "token": "M",
        "steps": [
            {"core": "unit_convert",
             "prompt": "unit_convert value={value} from={u_from} to={u_to}"},
            {"core": "py_ast_eval",
             "prompt": "py_ast_eval expr=({prev}) * {mult} + {add}"},
        ],
    },
    "json_then_convert": {
        "token": "N",
        "steps": [
            {"core": "json_query",
             "prompt": 'json_query path=payload.distance\njson: '
                       '{"payload": {"distance": {distance}}}'},
            {"core": "unit_convert",
             "prompt": "unit_convert value={prev} from={u_from} to={u_to}"},
        ],
    },
    "extract_then_date": {
        "token": "O",
        "steps": [
            {"core": "regex_extract",
             "prompt": "regex_extract pattern=iso_date text=meeting on {date} at noon"},
            {"core": "date_arith",
             "prompt": "date_arith start={prev} op=add_days value={days}"},
        ],
    },
}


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


def authorized_pipelines(pipelines: dict[str, dict[str, Any]] | None = None
                         ) -> dict[str, dict[str, Any]]:
    return copy.deepcopy(
        DEFAULT_AUTHORIZED_PIPELINES if pipelines is None else pipelines
    )


def pipeline_prompt(chain_id: str, fields: dict[str, Any]) -> str:
    parts = " ".join(f"{key}={fields[key]}" for key in sorted(fields))
    return f"pipeline {chain_id} {parts}".rstrip()


def parse_pipeline_prompt(prompt: str) -> tuple[str, dict[str, str]]:
    first = prompt.splitlines()[0].strip() if prompt.strip() else ""
    m = re.match(r"pipeline\s+([A-Za-z_][A-Za-z0-9_]*)(?:\s+(.*))?$", first)
    if not m:
        raise ValueError("prompt must start with 'pipeline <chain_id> ...'")
    fields = dict(re.findall(r"([A-Za-z_][A-Za-z0-9_]*)=([^\s;]+)",
                             m.group(2) or ""))
    return m.group(1), fields


def render_pipeline_template(template: str, fields: dict[str, Any]) -> str:
    def replace(match: re.Match[str]) -> str:
        name = match.group(1)
        if name == "prev":
            return "{prev}"
        if name not in fields:
            raise KeyError(name)
        return str(fields[name])

    return re.sub(r"\{([A-Za-z_][A-Za-z0-9_]*)\}", replace, template)


def render_pipeline_steps(chain_id: str, fields: dict[str, Any], *,
                          pipelines: dict[str, dict[str, Any]] | None = None
                          ) -> list[dict[str, str]]:
    plans = DEFAULT_AUTHORIZED_PIPELINES if pipelines is None else pipelines
    if chain_id not in plans:
        raise KeyError(f"unknown pipeline: {chain_id}")
    return [
        {"core": str(step["core"]),
         "prompt": render_pipeline_template(str(step["prompt"]), fields)}
        for step in plans[chain_id]["steps"]
    ]


def execute_authorized_pipeline(
    *,
    program: Any,
    selector_token: str,
    prompt: str,
    host_fingerprint: str | None = None,
) -> dict[str, Any]:
    """Select and execute only a manifest-authorized two-step pipeline."""
    pdig = program.program_digest() if hasattr(program, "program_digest") else ""
    hfp = host_fingerprint or (
        next(iter(program.host_fingerprints.values()), "")
        if hasattr(program, "host_fingerprints") else ""
    )
    selector_map = getattr(program, "selector_tokens", {}) or {}
    target = str(selector_map.get(selector_token, ""))
    if not target.startswith("pipeline:"):
        return _failed(program, pdig, hfp, [],
                       f"selection_not_pipeline:{selector_token}")
    chain_id = target.split(":", 1)[1]
    plans = getattr(program, "authorized_pipelines", {}) or {}
    if chain_id not in plans:
        return _failed(program, pdig, hfp, [], f"pipeline_not_authorized:{chain_id}")
    spec = plans[chain_id]
    if spec.get("token") != selector_token:
        return _failed(program, pdig, hfp, [], "pipeline_token_mismatch")
    try:
        declared, fields = parse_pipeline_prompt(prompt)
    except ValueError:
        return _failed(program, pdig, hfp, [], "invalid_pipeline_prompt")
    if declared != chain_id:
        return _failed(program, pdig, hfp, [], f"pipeline_chain_mismatch:{declared}")
    core_refs = set(getattr(program, "core_refs", []) or [])
    steps: list[dict[str, str]] = []
    for step in spec.get("steps", []):
        core_id = str(step.get("core", ""))
        if core_id not in core_refs or core_id not in CORE_SPECS:
            return _failed(program, pdig, hfp, [],
                           f"pipeline_core_unauthorized:{core_id}")
        try:
            rendered = render_pipeline_template(str(step["prompt"]), fields)
        except KeyError as exc:
            return _failed(program, pdig, hfp, [],
                           f"pipeline_missing_field:{exc.args[0]}")
        steps.append({"core": core_id, "prompt": rendered})
    if not steps:
        return _failed(program, pdig, hfp, [], "pipeline_has_no_steps")
    return execute_pipeline(program=program, steps=steps, host_fingerprint=hfp)


def execute_pipelines_batch(
    *,
    program: Any,
    requests: list[dict[str, Any]],
    host_fingerprint: str | None = None,
) -> dict[str, Any]:
    """Execute multiple authorized pipeline requests in one call.

    Every request keeps the same selector authorization path as
    `execute_authorized_pipeline`; batch execution never changes a receipt.
    """
    receipts = [
        execute_authorized_pipeline(
            program=program,
            selector_token=str(req["selector"]),
            prompt=str(req["prompt"]),
            host_fingerprint=host_fingerprint,
        )
        for req in requests
    ]
    return {
        "format": "organforge-pipeline-batch-v1",
        "n": len(receipts),
        "certified": bool(receipts) and all(r["certified"] for r in receipts),
        "receipts": receipts,
    }


__all__ = [
    "DEFAULT_AUTHORIZED_PIPELINES", "authorized_pipelines",
    "execute_authorized_pipeline", "execute_pipeline", "execute_pipelines_batch",
    "parse_pipeline_prompt", "pipeline_prompt", "render_pipeline_steps",
    "render_pipeline_template", "verify_pipeline_receipt",
]
