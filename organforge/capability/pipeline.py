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
    CORE_SPECS, certify_core, sha256_canonical, validate_execution_metadata,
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


BRANCHING_PIPELINE_EXAMPLES: dict[str, dict[str, Any]] = {
    "branch_date_year": {
        "token": "P",
        "steps": [
            {"core": "regex_extract",
             "prompt": "regex_extract pattern=iso_date text=meeting on {date} at noon"},
            {"branch": {
                "id": "year_route",
                "on": "prev",
                "cases": [
                    {"prefix": "2026-", "steps": [
                        {"core": "date_arith",
                         "prompt": "date_arith start={prev} op=add_days value={days}"},
                    ]},
                    {"prefix": "2025-", "steps": [
                        {"core": "date_arith",
                         "prompt": "date_arith start={prev} op=sub_days value={days}"},
                    ]},
                ],
                "default": [
                    {"core": "date_arith",
                     "prompt": "date_arith start={prev} op=add_days value=1"},
                ],
            }},
        ],
    },
    "branch_metric_route": {
        "token": "R",
        "steps": [
            {"core": "json_query",
             "prompt": 'json_query path=payload.value\njson: '
                       '{"payload": {"value": {value}}}'},
            {"branch": {
                "id": "metric_route",
                "on": "mode",
                "cases": [
                    {"equals": "double", "steps": [
                        {"core": "py_ast_eval",
                         "prompt": "py_ast_eval expr=({prev}) * 2"},
                    ]},
                    {"equals": "nested", "steps": [
                        {"branch": {
                            "id": "sign_route",
                            "on": "prev",
                            "cases": [
                                {"prefix": "-", "steps": [
                                    {"core": "py_ast_eval",
                                     "prompt": "py_ast_eval expr=({prev}) * -1 + 1"},
                                ]},
                            ],
                            "default": [
                                {"core": "py_ast_eval",
                                 "prompt": "py_ast_eval expr=({prev}) + 1"},
                            ],
                        }},
                    ]},
                ],
                "default": [
                    {"core": "py_ast_eval",
                     "prompt": "py_ast_eval expr=({prev}) - 1"},
                ],
            }},
        ],
    },
}


PIPELINE_RECEIPT_V1 = "organforge-pipeline-receipt-v1"
PIPELINE_RECEIPT_V2 = "organforge-pipeline-receipt-v2"
_PIPELINE_MAX_NODES = 64
_PIPELINE_MAX_BRANCH_DEPTH = 4
_PIPELINE_MAX_CASES = 16
_BRANCH_RULE_KEYS = {"equals", "prefix", "in"}
_IDENT_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*$")


def _valid_ident(value: Any) -> bool:
    return isinstance(value, str) and len(value) <= 64 and bool(_IDENT_RE.match(value))


def _rule_value_ok(key: str, value: Any) -> bool:
    if key == "in":
        return (
            isinstance(value, list)
            and 1 <= len(value) <= 64
            and all(isinstance(v, str) and len(v) <= 512 for v in value)
        )
    return isinstance(value, str) and len(value) <= 512


def _branch_rule_matches(rule: Any, value: str) -> bool:
    if not isinstance(rule, dict) or len(rule) != 1:
        return False
    key, expected = next(iter(rule.items()))
    if key == "equals":
        return isinstance(expected, str) and value == expected
    if key == "prefix":
        return isinstance(expected, str) and value.startswith(expected)
    if key == "in":
        return (
            isinstance(expected, list)
            and all(isinstance(v, str) for v in expected)
            and value in expected
        )
    return False


def _validate_pipeline_nodes(
    nodes: Any, core_refs: set[str] | None, errors: list[str],
    depth: int, ids: set[str], counter: list[int],
) -> None:
    if depth > _PIPELINE_MAX_BRANCH_DEPTH:
        errors.append("branch_depth_exceeded")
        return
    if not isinstance(nodes, list):
        errors.append("steps_must_be_list")
        return
    for node in nodes:
        counter[0] += 1
        if counter[0] > _PIPELINE_MAX_NODES:
            errors.append("pipeline_node_limit_exceeded")
            return
        if not isinstance(node, dict):
            errors.append("node_must_be_dict")
            continue
        if "branch" in node:
            if set(node) != {"branch"}:
                errors.append("branch_node_extra_keys")
            branch = node.get("branch")
            if not isinstance(branch, dict):
                errors.append("branch_must_be_dict")
                continue
            if not {"id", "on", "cases"} <= set(branch) <= {"id", "on", "cases", "default"}:
                errors.append("invalid_branch_keys")
            branch_id = branch.get("id")
            if not _valid_ident(branch_id) or branch_id in ids:
                errors.append(f"invalid_or_duplicate_branch_id:{branch_id}")
            else:
                ids.add(branch_id)
            on = branch.get("on")
            if on != "prev" and not _valid_ident(on):
                errors.append(f"invalid_branch_on:{on}")
            cases = branch.get("cases")
            if not isinstance(cases, list) or not (1 <= len(cases) <= _PIPELINE_MAX_CASES):
                errors.append("invalid_branch_cases")
            else:
                for case in cases:
                    if not isinstance(case, dict) or "steps" not in case:
                        errors.append("invalid_branch_case")
                        continue
                    rule_keys = set(case) - {"steps"}
                    if len(rule_keys) != 1 or not rule_keys <= _BRANCH_RULE_KEYS:
                        errors.append("invalid_branch_case_rule")
                    else:
                        key = next(iter(rule_keys))
                        if not _rule_value_ok(key, case[key]):
                            errors.append(f"invalid_branch_case_value:{key}")
                    _validate_pipeline_nodes(
                        case.get("steps"), core_refs, errors, depth + 1, ids, counter
                    )
            if "default" in branch:
                _validate_pipeline_nodes(
                    branch["default"], core_refs, errors, depth + 1, ids, counter
                )
        else:
            core_id = node.get("core")
            if (
                not isinstance(core_id, str)
                or core_id not in CORE_SPECS
                or (core_refs is not None and core_id not in core_refs)
            ):
                errors.append(f"pipeline_core_unauthorized:{core_id}")
            if not isinstance(node.get("prompt"), str):
                errors.append("pipeline_prompt_must_be_string")


def validate_pipeline_spec(
    spec: Any, core_refs: list[str] | set[str] | None = None
) -> dict[str, Any]:
    """Validate linear or branching pipeline structure and core authorization."""
    errors: list[str] = []
    if not isinstance(spec, dict):
        return {"valid": False, "errors": ["spec_must_be_dict"], "has_branches": False}
    if "steps" not in spec:
        errors.append("missing_steps")
    refs = set(core_refs) if core_refs is not None else None
    ids: set[str] = set()
    counter = [0]
    _validate_pipeline_nodes(
        spec.get("steps"), refs, errors, 0, ids, counter
    )
    return {
        "valid": not errors,
        "errors": errors,
        "n_nodes": counter[0],
        "n_branches": len(ids),
        "has_branches": len(ids) > 0,
    }


def _nodes_have_branch(nodes: list[dict[str, Any]]) -> bool:
    for node in nodes:
        if "branch" in node:
            return True
        if "steps" in node and isinstance(node["steps"], list):
            if _nodes_have_branch(node["steps"]):
                return True
    return False


def pipeline_has_branches(spec_or_nodes: dict[str, Any] | list[dict[str, Any]]) -> bool:
    """Return whether a pipeline spec or rendered node list contains branches."""
    nodes = spec_or_nodes.get("steps") if isinstance(spec_or_nodes, dict) else spec_or_nodes
    return isinstance(nodes, list) and _nodes_have_branch(nodes)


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
        record, reason = _execute_step(program, step, prev, i)
        if reason is not None:
            return _failed(program, pdig, hfp, records, reason)
        records.append(record)
        prev = str(record["answer"])
    receipt: dict[str, Any] = {
        "format": PIPELINE_RECEIPT_V1,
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


def _execute_step(
    program: Any, step: dict[str, Any], prev: str | None, index: int
) -> tuple[dict[str, Any] | None, str | None]:
    from organforge.capability.runtime import CoreRuntime

    core_id = str(step["core"])
    if core_id not in CORE_SPECS:
        return None, f"unknown_core:{core_id}"
    template = str(step["prompt"])
    prompt = template.replace("{prev}", prev) if prev is not None else template
    gold = step.get("expected")
    derivation = step.get("derivation")
    runtime = CoreRuntime(program)
    mode = runtime.mode_for(core_id)
    env = runtime.solve(
        prompt, core_id=core_id,
        derivation=derivation if isinstance(derivation, str) else None,
        expected=str(gold) if gold is not None else None,
        mode=mode,
    )
    if env["status"] != "certified":
        reason = str(env.get("reason", "not_certified"))
        if (env["status"] == "error" or reason.startswith("exact_core_error")
                or reason.startswith("declarative_error")
                or reason in {"missing_gold_answer", "unknown_core"}):
            return None, f"step_error:{reason}"
        return None, f"step_{index}_not_certified:{reason}"
    cert = env
    final_derivation = str(env["derivation"])
    record: dict[str, Any] = {
        "index": index,
        "core": core_id,
        "selector": CORE_SPECS[core_id]["selector"],
        "prompt": prompt,
        "derivation": final_derivation,
        "derivation_sha256": sha256_canonical(final_derivation),
        "core_spec_sha256": cert["core_spec_sha256"],
        "expected": str(env.get("receipt", {}).get("expected") or env["answer"]),
        "answer": str(cert["answer"]),
        "certified": True,
    }
    include_meta = bool(getattr(program, "execution_modes", None))
    if include_meta or mode != "incumbent":
        record["execution_path"] = env.get("execution_path", mode)
    if env.get("spec_sha256"):
        record["spec_sha256"] = env["spec_sha256"]
    if env.get("dual_check") is not None:
        record["dual_check"] = env["dual_check"]
    return record, None


def _failed(program: Any, pdig: str, hfp: str,
            records: list[dict[str, Any]], reason: str, *,
            branches: list[dict[str, Any]] | None = None) -> dict[str, Any]:
    receipt: dict[str, Any] = {
        "format": (
            PIPELINE_RECEIPT_V2 if branches is not None else PIPELINE_RECEIPT_V1
        ),
        "capability_id": getattr(program, "program_id", "capability"),
        "program_digest": pdig,
        "host_fingerprint": hfp,
        "steps": records,
        "certified": False,
        "reason": reason,
    }
    if branches is not None:
        receipt["branches"] = branches
    receipt["receipt_sha256"] = sha256_canonical(
        {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    )
    return receipt


def _verify_branch_decision(
    decision: Any, steps: list[dict[str, Any]], seen_nodes: set[str]
) -> dict[str, bool]:
    if not isinstance(decision, dict):
        return {"decision_is_dict": False}
    checks: dict[str, bool] = {"decision_is_dict": True}
    node = decision.get("node")
    parent = decision.get("parent")
    on = decision.get("on")
    value = decision.get("value")
    after = decision.get("after_step")
    rule = decision.get("rule")
    matched = decision.get("matched")
    checks["node_valid"] = _valid_ident(node)
    checks["node_unique"] = bool(_valid_ident(node) and node not in seen_nodes)
    checks["parent_link"] = bool(
        parent is None
        or (_valid_ident(parent) and parent in seen_nodes)
    )
    checks["value_type"] = isinstance(value, str)
    checks["after_step"] = (
        isinstance(after, int) and not isinstance(after, bool)
        and -1 <= after < len(steps)
    )
    if on == "prev":
        checks["on_prev_or_field"] = True
        checks["prev_link"] = bool(
            checks["after_step"] and after >= 0
            and value == str(steps[after].get("answer", ""))
        )
    else:
        checks["on_prev_or_field"] = _valid_ident(on)
    if matched == "default":
        checks["matched_index"] = True
        checks["rule_matches_value"] = rule == {"default": True}
    else:
        checks["matched_index"] = bool(
            isinstance(matched, int) and not isinstance(matched, bool)
            and 0 <= matched < _PIPELINE_MAX_CASES
        )
        checks["rule_matches_value"] = _branch_rule_matches(
            rule, value if isinstance(value, str) else ""
        )
    return checks


def verify_pipeline_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    """Replay every certified step and re-check all chained hashes/branches."""
    expected_sha = receipt.get("receipt_sha256")
    payload = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    if expected_sha != sha256_canonical(payload):
        return {"verified": False, "reason": "receipt_sha256_mismatch", "checks": {}}
    fmt = receipt.get("format")
    if fmt not in {PIPELINE_RECEIPT_V1, PIPELINE_RECEIPT_V2} or not receipt.get("certified"):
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
        for meta_key, meta_ok in validate_execution_metadata(step).items():
            checks[f"step_{i}_{meta_key}"] = meta_ok
        prev = str(step.get("answer", ""))
    if fmt == PIPELINE_RECEIPT_V2 or "chained_derivation" in receipt:
        checks["chained_derivation"] = (
            receipt.get("chained_derivation")
            == "\n---\n".join(str(s.get("derivation", "")) for s in steps)
        )
        checks["final_answer"] = (
            str(receipt.get("answer", "")) == str(steps[-1].get("answer", ""))
        )
    if fmt == PIPELINE_RECEIPT_V2:
        branches = receipt.get("branches")
        if not isinstance(branches, list) or not branches:
            return {"verified": False, "reason": "missing_or_invalid_branch_log",
                    "checks": checks}
        last_after = -1
        seen_nodes: set[str] = set()
        for j, decision in enumerate(branches):
            dchecks = _verify_branch_decision(decision, steps, seen_nodes)
            for key, value in dchecks.items():
                checks[f"branch_{j}_{key}"] = value
            if isinstance(decision, dict) and _valid_ident(decision.get("node")):
                seen_nodes.add(str(decision["node"]))
            if isinstance(decision, dict) and isinstance(decision.get("after_step"), int):
                after = decision["after_step"]
                checks[f"branch_{j}_order"] = after >= last_after
                last_after = max(last_after, after)
            else:
                checks[f"branch_{j}_order"] = False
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


class _BranchFailure(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason


def _render_authorized_nodes(
    nodes: list[dict[str, Any]], fields: dict[str, Any], core_refs: set[str]
) -> tuple[list[dict[str, Any]], str | None]:
    rendered: list[dict[str, Any]] = []
    for node in nodes:
        if "branch" in node:
            branch = copy.deepcopy(node["branch"])
            for case in branch.get("cases", []):
                steps, error = _render_authorized_nodes(
                    case.get("steps", []), fields, core_refs
                )
                if error is not None:
                    return [], error
                case["steps"] = steps
            if "default" in branch:
                steps, error = _render_authorized_nodes(
                    branch["default"], fields, core_refs
                )
                if error is not None:
                    return [], error
                branch["default"] = steps
            rendered.append({"branch": branch})
            continue
        core_id = str(node.get("core", ""))
        if core_id not in core_refs or core_id not in CORE_SPECS:
            return [], f"pipeline_core_unauthorized:{core_id}"
        try:
            prompt = render_pipeline_template(str(node["prompt"]), fields)
        except KeyError as exc:
            return [], f"pipeline_missing_field:{exc.args[0]}"
        rendered.append({"core": core_id, "prompt": prompt})
    return rendered, None


def _execute_branch_nodes(
    *, program: Any, pdig: str, hfp: str,
    nodes: list[dict[str, Any]], fields: dict[str, Any],
) -> dict[str, Any]:
    records: list[dict[str, Any]] = []
    decisions: list[dict[str, Any]] = []
    prev: str | None = None
    branch_stack: list[str] = []

    def run(current_nodes: list[dict[str, Any]]) -> None:
        nonlocal prev
        for node in current_nodes:
            if "branch" in node:
                branch = node["branch"]
                on = branch["on"]
                if on == "prev":
                    if prev is None:
                        raise _BranchFailure(f"branch_no_prev:{branch['id']}")
                    value = prev
                else:
                    if on not in fields:
                        raise _BranchFailure(f"branch_missing_field:{on}")
                    value = str(fields[on])
                matched: int | str | None = None
                chosen: list[dict[str, Any]] = []
                rule: dict[str, Any] = {}
                for index, case in enumerate(branch["cases"]):
                    candidate_rule = {
                        key: copy.deepcopy(val)
                        for key, val in case.items() if key != "steps"
                    }
                    if _branch_rule_matches(candidate_rule, value):
                        matched = index
                        rule = candidate_rule
                        chosen = case["steps"]
                        break
                if matched is None:
                    if "default" in branch:
                        matched = "default"
                        rule = {"default": True}
                        chosen = branch["default"]
                    else:
                        raise _BranchFailure(f"branch_no_match:{branch['id']}")
                decisions.append({
                    "node": branch["id"],
                    "parent": branch_stack[-1] if branch_stack else None,
                    "on": on,
                    "value": value,
                    "matched": matched,
                    "rule": rule,
                    "after_step": len(records) - 1,
                })
                branch_stack.append(branch["id"])
                try:
                    run(chosen)
                finally:
                    branch_stack.pop()
            else:
                record, reason = _execute_step(program, node, prev, len(records))
                if reason is not None:
                    raise _BranchFailure(reason)
                records.append(record)
                prev = str(record["answer"])

    try:
        run(nodes)
    except _BranchFailure as exc:
        return _failed(
            program, pdig, hfp, records, exc.reason, branches=decisions
        )
    receipt: dict[str, Any] = {
        "format": PIPELINE_RECEIPT_V2,
        "capability_id": getattr(program, "program_id", "capability"),
        "program_digest": pdig,
        "host_fingerprint": hfp,
        "steps": records,
        "branches": decisions,
        "chained_derivation": "\n---\n".join(r["derivation"] for r in records),
        "answer": prev,
        "certified": True,
        "reason": "all_steps_certified",
    }
    receipt["receipt_sha256"] = sha256_canonical(
        {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    )
    return receipt


def execute_authorized_pipeline(
    *,
    program: Any,
    selector_token: str,
    prompt: str,
    host_fingerprint: str | None = None,
) -> dict[str, Any]:
    """Select and execute only a manifest-authorized linear or branching pipeline."""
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
    core_refs = list(getattr(program, "core_refs", []) or [])
    validation = validate_pipeline_spec(spec, core_refs)
    if not validation["valid"]:
        return _failed(program, pdig, hfp, [], "pipeline_spec_invalid")
    rendered, render_error = _render_authorized_nodes(
        spec.get("steps", []), fields, set(core_refs)
    )
    if render_error is not None:
        return _failed(program, pdig, hfp, [], render_error)
    if not rendered:
        return _failed(program, pdig, hfp, [], "pipeline_has_no_steps")
    if pipeline_has_branches(rendered):
        return _execute_branch_nodes(
            program=program, pdig=pdig, hfp=hfp,
            nodes=rendered, fields=fields,
        )
    return execute_pipeline(program=program, steps=rendered, host_fingerprint=hfp)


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
    "BRANCHING_PIPELINE_EXAMPLES", "DEFAULT_AUTHORIZED_PIPELINES",
    "PIPELINE_RECEIPT_V1", "PIPELINE_RECEIPT_V2", "authorized_pipelines",
    "execute_authorized_pipeline", "execute_pipeline", "execute_pipelines_batch",
    "parse_pipeline_prompt", "pipeline_has_branches", "pipeline_prompt",
    "render_pipeline_steps", "render_pipeline_template",
    "validate_pipeline_spec", "verify_pipeline_receipt",
]
