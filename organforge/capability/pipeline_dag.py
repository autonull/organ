"""Replayable v3 DAG pipelines (TODO11 W18 T9_41).

Extends the v1/v2 pipeline surface with fan-out/merge nodes, bounded retry,
and replayable predicates (comparison/range/regex/field transforms). v1/v2
receipts and execution are untouched.
"""
from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation
from typing import Any

from organforge.capability.runtime import CoreRuntime
from organforge.grounding.cpr import CORE_SPECS, sha256_canonical

DAG_FORMAT = "organforge-pipeline-dag-v3"
DAG_RECEIPT_FORMAT = "organforge-pipeline-dag-receipt-v3"
MAX_NODES = 32
MAX_RETRIES = 3
MAX_STEPS = 128
_IDENT = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def _num(value: Any) -> Decimal:
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError) as exc:
        raise ValueError("predicate_non_numeric") from exc


def apply_transform(value: str, transform: dict[str, Any] | None) -> str:
    if not transform:
        return value
    out = value
    ops = transform.get("ops", [transform])
    if not isinstance(ops, list) or len(ops) > 8:
        raise ValueError("invalid_transform_ops")
    for op in ops:
        kind = op.get("kind")
        if kind == "strip_prefix":
            prefix = str(op.get("value", ""))
            if out.startswith(prefix):
                out = out[len(prefix):]
        elif kind == "strip_suffix":
            suffix = str(op.get("value", ""))
            if out.endswith(suffix):
                out = out[:-len(suffix)] if suffix else out
        elif kind == "lower":
            out = out.lower()
        elif kind == "upper":
            out = out.upper()
        elif kind == "strip":
            out = out.strip()
        elif kind == "first_token":
            out = out.split()[0] if out.split() else ""
        elif kind == "last_token":
            parts = out.split()
            out = parts[-1] if parts else ""
        elif kind == "split":
            sep = str(op.get("value", ","))
            idx = int(op.get("index", 0))
            parts = out.split(sep)
            out = parts[idx] if -len(parts) <= idx < len(parts) else ""
        else:
            raise ValueError(f"unknown_transform:{kind}")
    return out


def eval_predicate(value: Any, predicate: dict[str, Any]) -> dict[str, Any]:
    """Evaluate a deterministic predicate and return matched + record."""
    transformed = apply_transform(str(value), predicate.get("transform"))
    op = predicate.get("op")
    record: dict[str, Any] = {
        "op": op, "input": str(value), "transformed": transformed,
        "predicate": predicate,
    }
    if op == "cmp":
        comparator = predicate.get("cmp")
        rhs = predicate.get("value")
        if comparator in {"gt", "ge", "lt", "le"}:
            left, right = _num(transformed), _num(rhs)
            matched = {"gt": left > right, "ge": left >= right,
                       "lt": left < right, "le": left <= right}[comparator]
        elif comparator in {"eq", "ne"}:
            if isinstance(rhs, (int, float)):
                matched = _num(transformed) == _num(rhs)
            else:
                matched = transformed == str(rhs)
            if comparator == "ne":
                matched = not matched
        else:
            raise ValueError("invalid_cmp")
        record["matched"] = bool(matched)
        return record
    if op == "range":
        lo, hi = predicate.get("range", [None, None])
        val = _num(transformed)
        matched = (lo is None or val >= _num(lo)) and (hi is None or val <= _num(hi))
        record["matched"] = bool(matched)
        return record
    if op == "regex":
        pattern = predicate.get("pattern")
        if not isinstance(pattern, str) or len(pattern) > 256:
            raise ValueError("invalid_regex_predicate")
        try:
            matched = re.search(pattern, transformed) is not None
        except re.error as exc:
            raise ValueError("invalid_regex_predicate") from exc
        record["matched"] = bool(matched)
        return record
    if op == "all":
        checks = [eval_predicate(transformed, p) for p in predicate.get("predicates", [])]
        matched = all(c["matched"] for c in checks)
        record["children"] = checks
        record["matched"] = bool(matched)
        return record
    raise ValueError(f"unknown_predicate:{op}")


def validate_dag_spec(spec: Any) -> dict[str, Any]:
    errors: list[str] = []
    if not isinstance(spec, dict):
        return {"valid": False, "errors": ["spec_must_be_dict"]}
    allowed = {"format", "pipeline_id", "token", "nodes", "entry", "outputs",
               "retries", "max_steps", "inputs"}
    if not {"format", "pipeline_id", "token", "nodes", "entry", "outputs"} <= set(spec) <= allowed:
        errors.append("invalid_top_level_keys")
    if spec.get("format") != DAG_FORMAT:
        errors.append("format_mismatch")
    if not _IDENT.match(str(spec.get("pipeline_id", ""))):
        errors.append("invalid_pipeline_id")
    token = spec.get("token")
    if not isinstance(token, str) or not token or len(token) > 32:
        errors.append("invalid_token")
    nodes = spec.get("nodes")
    if not isinstance(nodes, dict) or not (1 <= len(nodes) <= MAX_NODES):
        errors.append("invalid_nodes")
        return {"valid": False, "errors": errors}
    for nid, node in nodes.items():
        if not _IDENT.match(str(nid)) or not isinstance(node, dict):
            errors.append(f"invalid_node:{nid}")
            continue
        kind = node.get("kind", "core")
        if kind == "core":
            if node.get("core") not in CORE_SPECS or not isinstance(node.get("prompt"), str):
                errors.append(f"invalid_core_node:{nid}")
            deps = node.get("depends", [])
            if not isinstance(deps, list) or any(d not in nodes for d in deps):
                errors.append(f"invalid_depends:{nid}")
            retries = node.get("retries", spec.get("retries", 0))
            if (not isinstance(retries, int) or isinstance(retries, bool)
                    or not 0 <= retries <= MAX_RETRIES):
                errors.append(f"invalid_retries:{nid}")
        elif kind == "branch":
            source = node.get("source")
            cases = node.get("cases")
            known_inputs = set((spec.get("inputs") or {}).keys())
            if (not isinstance(source, str) or source not in nodes and source not in known_inputs
                    or not isinstance(cases, list) or not cases):
                errors.append(f"invalid_branch:{nid}")
                continue
            for case in cases:
                if (not isinstance(case, dict) or not isinstance(case.get("output"), str)
                        or case["output"] not in nodes
                        or not isinstance(case.get("when"), dict)):
                    errors.append(f"invalid_branch_case:{nid}")
                    continue
                try:
                    eval_predicate("0", case["when"])
                except Exception:
                    errors.append(f"invalid_branch_predicate:{nid}")
            if "default" in node and node["default"] not in nodes:
                errors.append(f"invalid_branch_default:{nid}")
        elif kind == "merge":
            sources = node.get("sources")
            if (not isinstance(sources, list) or not sources
                    or any(s not in nodes for s in sources)
                    or node.get("mode", "json_collect") != "json_collect"):
                errors.append(f"invalid_merge:{nid}")
        else:
            errors.append(f"unknown_node_kind:{nid}")
    entry = spec.get("entry")
    outputs = spec.get("outputs")
    if not isinstance(entry, str) or entry not in nodes:
        errors.append("invalid_entry")
    if not isinstance(outputs, list) or not outputs or any(o not in nodes for o in outputs):
        errors.append("invalid_outputs")
    max_steps = spec.get("max_steps", MAX_STEPS)
    if (not isinstance(max_steps, int) or isinstance(max_steps, bool)
            or not 1 <= max_steps <= MAX_STEPS):
        errors.append("invalid_max_steps")
    return {"valid": not errors, "errors": errors}


def _topo_order(spec: dict[str, Any]) -> list[str]:
    nodes = spec["nodes"]
    order, visiting, done = [], set(), set()

    def visit(nid: str) -> None:
        if nid in done:
            return
        if nid in visiting:
            raise ValueError("dag_cycle")
        visiting.add(nid)
        node = nodes[nid]
        deps = list(node.get("depends", [])) if node.get("kind", "core") == "core" else []
        if node.get("kind") == "branch":
            if node["source"] in nodes:
                deps.append(node["source"])
            for case in node.get("cases", []):
                deps.append(case["output"])
            if "default" in node:
                deps.append(node["default"])
        if node.get("kind") == "merge":
            deps.extend(node.get("sources", []))
        for dep in deps:
            if dep not in nodes:
                raise ValueError(f"missing_dependency:{dep}")
            visit(dep)
        visiting.remove(nid)
        done.add(nid)
        order.append(nid)

    visit(spec["entry"])
    for nid in nodes:
        visit(nid)
    return order


def execute_dag(spec: dict[str, Any], inputs: dict[str, Any],
                *, runtime: CoreRuntime | None = None) -> dict[str, Any]:
    validation = validate_dag_spec(spec)
    if not validation["valid"]:
        return {"solved": False, "reason": "invalid_dag_spec",
                "errors": validation["errors"]}
    runtime = runtime or CoreRuntime(None)
    pdig = runtime.program.program_digest() if runtime.program else ""
    hfp = ""
    if runtime.program is not None:
        hfp = next(iter(getattr(runtime.program, "host_fingerprints", {}).values()), "")
    order = _topo_order(spec)
    if len(order) > int(spec.get("max_steps", MAX_STEPS)):
        return {"solved": False, "reason": "dag_step_budget_exceeded"}
    values: dict[str, Any] = {}
    steps: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    all_inputs = {**spec.get("inputs", {}), **inputs}
    for nid in order:
        node = spec["nodes"][nid]
        kind = node.get("kind", "core")
        if kind == "core":
            prompt = str(node["prompt"])
            for key, val in {**all_inputs, **values}.items():
                prompt = prompt.replace("{" + key + "}", str(val))
            max_attempts = 1 + int(node.get("retries", spec.get("retries", 0)))
            max_attempts = min(max_attempts, 1 + MAX_RETRIES)
            env: dict[str, Any] | None = None
            attempts = 0
            for attempt in range(1, max_attempts + 1):
                attempts = attempt
                env = runtime.solve(prompt, core_id=str(node["core"]),
                                    mode=node.get("mode"))
                if env.get("status") == "certified":
                    break
            if env is None or env.get("status") != "certified":
                reason = str((env or {}).get("reason", "not_certified"))
                return {"solved": False, "reason": f"node_failed:{nid}:{reason}",
                        "attempts": attempts, "steps": steps}
            values[nid] = env["answer"]
            steps.append({
                "node": nid, "kind": "core", "core": node["core"],
                "depends": list(node.get("depends", [])),
                "prompt": prompt, "answer": env["answer"],
                "derivation": env["derivation"], "status": env["status"],
                "evidence_level": env.get("evidence_level"),
                "certification_scope": env.get("certification_scope"),
                "core_spec_sha256": env.get("core_spec_sha256"),
                "spec_sha256": env.get("spec_sha256"),
                "receipt": env.get("receipt"),
                "attempts": attempts,
            })
        elif kind == "branch":
            source = node["source"]
            value = values.get(source, all_inputs.get(source, ""))
            chosen = None
            matched_case = None
            pred_log = []
            for case in node["cases"]:
                log = eval_predicate(value, case["when"])
                pred_log.append({"case_output": case["output"], **log})
                if log["matched"] and chosen is None:
                    chosen = case["output"]
                    matched_case = case["output"]
            if chosen is None:
                chosen = node.get("default")
            decisions.append({
                "node": nid, "source": source, "value": str(value),
                "chosen": chosen, "matched_case": matched_case,
                "predicates": pred_log,
            })
            if chosen is None:
                return {"solved": False, "reason": f"branch_no_match:{nid}"}
            values[nid] = values[chosen]
            steps.append({
                "node": nid, "kind": "branch", "source": source,
                "chosen": chosen, "answer": values[nid],
                "attempts": 1, "status": "certified",
            })
        elif kind == "merge":
            merged = {src: values[src] for src in node["sources"]}
            values[nid] = json.dumps(merged, sort_keys=True, separators=(",", ":"))
            steps.append({
                "node": nid, "kind": "merge", "sources": list(node["sources"]),
                "answer": values[nid], "attempts": 1, "status": "certified",
            })
    outputs = {oid: values[oid] for oid in spec["outputs"]}
    answer = json.dumps(outputs, sort_keys=True, separators=(",", ":"))
    receipt: dict[str, Any] = {
        "format": DAG_RECEIPT_FORMAT,
        "pipeline_id": spec["pipeline_id"],
        "spec": spec,
        "inputs": all_inputs,
        "program_digest": pdig,
        "host_fingerprint": hfp,
        "steps": steps,
        "branch_decisions": decisions,
        "answer": answer,
        "outputs": outputs,
        "certified": True,
    }
    receipt["receipt_sha256"] = sha256_canonical(receipt)
    return {"solved": True, "answer": answer, "outputs": outputs,
            "steps": steps, "branch_decisions": decisions, "receipt": receipt}


def verify_dag_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    checks["format"] = receipt.get("format") == DAG_RECEIPT_FORMAT
    if "receipt_sha256" in receipt:
        payload = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
        checks["receipt_sha256"] = (
            receipt["receipt_sha256"] == sha256_canonical(payload)
        )
    spec = receipt.get("spec")
    validation = validate_dag_spec(spec)
    checks["spec_valid"] = bool(validation["valid"])
    if not validation["valid"]:
        return {"verified": False, "checks": checks, "reason": "invalid_spec"}
    replay = execute_dag(spec, receipt.get("inputs") or {})
    checks["replay_solved"] = bool(replay.get("solved"))
    checks["answer_matches"] = replay.get("answer") == receipt.get("answer")
    def _norm(steps: list[dict[str, Any]]) -> list[dict[str, Any]]:
        keys = ("node", "kind", "core", "depends", "prompt", "answer",
                "derivation", "status", "attempts", "chosen", "source",
                "sources")
        return [{k: s.get(k) for k in keys if k in s} for s in steps]
    checks["steps_match"] = (
        _norm(replay.get("steps", [])) == _norm(receipt.get("steps", []))
    )
    checks["decisions_match"] = (
        replay.get("branch_decisions") == receipt.get("branch_decisions")
    )
    from organforge.capability.runtime import CoreRuntime
    offline = CoreRuntime(None)
    step_receipts_ok = True
    for step in receipt.get("steps", []):
        if step.get("kind", "core") != "core":
            continue
        core_receipt = step.get("receipt")
        if not isinstance(core_receipt, dict):
            step_receipts_ok = False
            break
        replay_core = offline.replay_receipt(core_receipt)
        if not replay_core.get("verified"):
            step_receipts_ok = False
            break
        if str(core_receipt.get("answer")) != str(step.get("answer")):
            step_receipts_ok = False
            break
    checks["step_receipts_verified_offline"] = step_receipts_ok
    return {
        "verified": all(checks.values()),
        "checks": checks,
        "reason": "dag_replay_verified" if all(checks.values()) else "dag_replay_mismatch",
    }


__all__ = [
    "DAG_FORMAT", "DAG_RECEIPT_FORMAT", "apply_transform", "eval_predicate",
    "execute_dag", "validate_dag_spec", "verify_dag_receipt",
]
