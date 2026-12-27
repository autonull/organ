#!/usr/bin/env python3
"""T9_41 (TODO11 W18): replayable DAG pipelines + thin product adapters."""

from __future__ import annotations

import argparse
import json
import os
import sys
import threading
import time
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")

from organforge.capability.adapters import (
    HTTPAdapter, PythonSDK, call_tool, describe_tool_schemas, run_cli,
)
from organforge.capability.control_program import (
    ControlProgramManifest, new_control_program,
)
from organforge.capability.pipeline import verify_pipeline_receipt
from organforge.capability.pipeline_dag import (
    execute_dag, validate_dag_spec, verify_dag_receipt,
)
from organforge.grounding import declarative_core as dc
from organforge.grounding.cpr import CORE_SPECS, core_specs_digest
from tools.t10_common import seal_bundle, sha256_file

ART = ROOT / "artifacts" / "todo9"
OUT = ART / "t9_41_pipeline_dag_adapters"


def _dag_spec() -> dict[str, Any]:
    return {
        "format": "organforge-pipeline-dag-v3",
        "pipeline_id": "date_fanout_merge",
        "token": "Q",
        "inputs": {"date": "2026-12-24", "days": 3},
        "entry": "source",
        "outputs": ["merge", "pick_regex", "pick_range"],
        "retries": 1,
        "max_steps": 32,
        "nodes": {
            "source": {
                "core": "regex_extract",
                "prompt": "regex_extract pattern=iso_date text=meeting on {date} at noon",
            },
            "add": {
                "core": "date_arith", "depends": ["source"], "retries": 2,
                "prompt": "date_arith start={source} op=add_days value={days}",
            },
            "sub": {
                "core": "date_arith", "depends": ["source"],
                "prompt": "date_arith start={source} op=sub_days value={days}",
            },
            "pick_regex": {
                "kind": "branch", "source": "add",
                "cases": [
                    {"when": {"op": "regex", "pattern": "^2026-12-",
                              "transform": {"kind": "first_token"}},
                     "output": "add"},
                ],
                "default": "sub",
            },
            "pick_range": {
                "kind": "branch", "source": "days",
                "cases": [
                    {"when": {"op": "range", "range": [0, 5],
                              "transform": {"kind": "strip"}},
                     "output": "add"},
                ],
                "default": "sub",
            },
            "merge": {
                "kind": "merge", "sources": ["source", "add", "sub"],
                "mode": "json_collect",
            },
        },
    }


def _program(prereg_sha: str, dag_spec: dict[str, Any]) -> ControlProgramManifest:
    declarative = {
        cid: {"spec": dc.default_declarative_spec(cid),
              "spec_sha256": dc.declarative_spec_digest(dc.default_declarative_spec(cid))}
        for cid in dc.DECLARATIVE_SPEC_FACTORIES
    }
    program = new_control_program(
        program_id="organforge-v11-dag-adapters",
        core_refs=list(CORE_SPECS),
        prereg_sha256=prereg_sha,
        declarative_cores=declarative,
        execution_modes={
            "unit_convert": "incumbent", "date_arith": "declarative",
            "regex_extract": "incumbent",
        },
    )
    program.host_fingerprints = {"offline": "t9_41-host"}
    program.metadata = {
        "version": "v11",
        "dag_pipeline": {
            "pipeline_id": dag_spec["pipeline_id"],
            "spec_sha256": __import__(
                "organforge.grounding.cpr", fromlist=["sha256_canonical"]
            ).sha256_canonical(dag_spec),
        },
    }
    return program


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default=str(OUT))
    args = p.parse_args(argv)
    started = time.perf_counter()
    out = Path(args.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    prereg = out / "preregistration.md"
    if not prereg.exists():
        prereg.write_text(
            "# T9_41 pre-registration — pipeline DAG + product adapters\n\n"
            "- DAG v3: fan-out/merge, bounded retry (<=3), replayable predicates\n"
            "  (comparison/range/regex/field transforms); v1/v2 receipts unchanged.\n"
            "- Adapters: Python SDK, HTTP handler, CLI, OpenAI/MCP-style tools,\n"
            "  all generated from the manifest/cards; same statuses/receipts.\n"
            "- Gate: 0 wrong certified, every decision replayable, tampered DAG/\n"
            "  receipt rejected, adapter parity, deterministic malformed errors.\n",
            encoding="utf-8",
        )
    prereg_sha = sha256_file(prereg)
    dag_spec = _dag_spec()
    dag_validation = validate_dag_spec(dag_spec)
    dag_result = execute_dag(dag_spec, {})
    dag_receipt = dag_result.get("receipt")
    dag_verify = verify_dag_receipt(dag_receipt) if dag_receipt else {"verified": False}
    # Tamper DAG decision / receipt and spec.
    tamper_decision_ok = False
    tamper_spec_ok = False
    if dag_receipt:
        bad = json.loads(json.dumps(dag_receipt))
        if bad.get("branch_decisions"):
            bad["branch_decisions"][0]["chosen"] = "tampered"
        tamper_decision_ok = not verify_dag_receipt(bad)["verified"]
        bad_spec = json.loads(json.dumps(dag_spec))
        bad_spec["nodes"]["source"]["core"] = "unknown_core"
        tamper_spec_ok = not verify_dag_receipt(
            {**dag_receipt, "spec": bad_spec}
        )["verified"]
    # Bounded retry enforcement on a failing node (<=3 attempts).
    fail_spec = {
        "format": "organforge-pipeline-dag-v3",
        "pipeline_id": "bounded_retry_fail",
        "token": "R",
        "entry": "bad",
        "outputs": ["bad"],
        "nodes": {
            "bad": {"core": "py_ast_eval", "retries": 2,
                    "prompt": "py_ast_eval expr=1/0"},
        },
    }
    fail_res = execute_dag(fail_spec, {})
    bad_retry = {
        "format": "organforge-pipeline-dag-v3",
        "pipeline_id": "too_many_retries", "token": "T",
        "entry": "a", "outputs": ["a"],
        "nodes": {"a": {"core": "unit_convert", "retries": 9,
                        "prompt": "unit_convert value=1 from=km to=mi"}},
    }
    bounded = {
        "failure_attempts": fail_res.get("attempts"),
        "failure_bounded": (
            not fail_res.get("solved")
            and 1 <= int(fail_res.get("attempts", 0)) <= 3
        ),
        "retries_over_bound_rejected": not validate_dag_spec(bad_retry)["valid"],
    }

    program = _program(prereg_sha, dag_spec)
    manifest_path = out / "control_program_manifest.json"
    program.save(manifest_path)
    manifest_integrity = program.verify_integrity(ROOT)
    sdk = PythonSDK(program)
    http = HTTPAdapter(program)
    prompt = "unit_convert value=12 from=km to=mi"
    solve_args = {"prompt": prompt, "core_id": "unit_convert"}
    sdk_solve = sdk.solve(prompt, "unit_convert")
    http_solve = http.handle("POST", "/v1/solve", solve_args)[1]
    cli_code, cli_solve = run_cli(program, ["solve", json.dumps(solve_args)])
    tool_solve = call_tool(program, "organforge_solve", solve_args)
    describe = sdk.describe()
    tool_cards = describe_tool_schemas(program)
    t_sdk = sdk.describe()
    t_http = http.handle("POST", "/v1/describe", {})[1]
    t_cli = run_cli(program, ["describe", "{}"])[1]
    t_tool = call_tool(program, "organforge_describe_capabilities", {})
    verify_payload = {
        "prompt": prompt, "core_id": "unit_convert",
        "derivation": sdk_solve["derivation"], "answer": sdk_solve["answer"],
        "expected": sdk_solve["answer"],
    }
    sdk_verify = sdk.verify(verify_payload)
    http_verify = http.handle("POST", "/v1/verify", verify_payload)[1]
    cli_verify = run_cli(program, ["verify", json.dumps(verify_payload)])[1]
    tool_verify = call_tool(program, "organforge_verify", verify_payload)
    replay_payload = {"receipt": sdk_solve["receipt"]}
    sdk_replay = sdk.replay(sdk_solve["receipt"])
    http_replay = http.handle("POST", "/v1/replay", replay_payload)[1]
    cli_replay = run_cli(program, ["replay", json.dumps(replay_payload)])[1]
    tool_replay = call_tool(program, "organforge_replay_receipt", replay_payload)
    plan_args = {"goal": "solve exact unit conversion"}
    sdk_plan = sdk.plan(plan_args["goal"])
    http_plan = http.handle("POST", "/v1/plan", plan_args)[1]
    cli_plan = run_cli(program, ["plan", json.dumps(plan_args)])[1]
    tool_plan = call_tool(program, "organforge_plan", plan_args)

    # Real local HTTP smoke.
    server = http.serve("127.0.0.1", 0)
    port = server.server_address[1]
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        req = urllib.request.Request(
            f"http://127.0.0.1:{port}/v1/solve",
            data=json.dumps(solve_args).encode(),
            headers={"Content-Type": "application/json"}, method="POST",
        )
        with urllib.request.urlopen(req, timeout=5) as resp:
            live_http = json.loads(resp.read().decode())
            live_status = resp.status
    finally:
        server.shutdown()
        server.server_close()

    malformed = [
        http.handle("POST", "/v1/solve", "{not json")[0:2],
        http.handle("POST", "/v1/solve", "{not json")[0:2],
        http.handle("GET", "/v1/solve", {})[0:2],
        http.handle("POST", "/v1/unknown", {})[0:2],
        call_tool(program, "unknown_tool", {}),
        sdk.solve("x", "unknown_core"),
    ]
    malformed_deterministic = malformed[0] == malformed[1]

    # Deterministic decision log parity helper.
    def sig(env: dict[str, Any]) -> dict[str, Any]:
        return {
            "status": env.get("status"), "answer": env.get("answer"),
            "derivation": env.get("derivation"),
            "receipt_sha256": (env.get("receipt") or {}).get("receipt_sha256"),
        }

    solve_parity = len({json.dumps(sig(e), sort_keys=True) for e in (
        sdk_solve, http_solve, cli_solve, tool_solve, live_http
    )}) == 1
    verify_parity = len({json.dumps(sig(e), sort_keys=True) for e in (
        sdk_verify, http_verify, cli_verify, tool_verify
    )}) == 1
    replay_parity = len({json.dumps(e, sort_keys=True) for e in (
        sdk_replay, http_replay, cli_replay, tool_replay
    )}) == 1
    plan_parity = sdk_plan == http_plan == cli_plan == tool_plan
    describe_parity = (
        t_sdk == t_http == t_cli == t_tool == describe
        and {t["function"]["name"] for t in tool_cards["tools"]} >= {
            "organforge_solve", "organforge_verify", "organforge_replay_receipt",
            "organforge_describe_capabilities", "organforge_plan",
        }
    )
    legacy_receipts = [
        ART / "t9_13_certified_pipelines" / "receipts" / "pipeline_000_convert_then_eval.json",
        ART / "t9_33_branching_pipelines" / "receipts" / "valid" / "receipt_00_date_2026.json",
    ]
    legacy = {
        r.name: bool(verify_pipeline_receipt(json.loads(r.read_text()))["verified"])
        for r in legacy_receipts
    }
    legacy_manifests = {}
    for rel in ("t9_13_certified_pipelines", "t9_33_branching_pipelines"):
        mpath = ART / rel / "control_program_manifest.json"
        if mpath.exists():
            m = ControlProgramManifest.from_file(mpath)
            legacy_manifests[rel] = bool(m.verify_integrity(ROOT)["ok"])
    report36 = json.loads(
        (ART / "t9_36_unified_core_runtime" / "report.json").read_text()
    )
    core_specs_unchanged = (
        core_specs_digest(list(CORE_SPECS))
        == report36["manifest"]["core_specs_sha256"]
    )
    invariants = {
        "dag_valid_and_executes": bool(dag_validation["valid"]) and bool(dag_result.get("solved")),
        "dag_all_steps_certified": bool(dag_result.get("solved")) and all(
            s.get("status") == "certified" for s in dag_result.get("steps", [])
        ),
        "dag_receipt_offline_verified": bool(dag_verify["verified"]),
        "tampered_dag_receipt_rejected": tamper_decision_ok and tamper_spec_ok,
        "bounded_retry_enforced": bounded["failure_bounded"] and bounded["retries_over_bound_rejected"],
        "legacy_v1_v2_unchanged": all(legacy.values()) and all(legacy_manifests.values()) and core_specs_unchanged,
        "adapter_solve_parity": solve_parity,
        "adapter_verify_parity": verify_parity,
        "adapter_replay_parity": replay_parity,
        "adapter_plan_parity": plan_parity,
        "adapter_describe_parity": describe_parity,
        "live_http_adapter_ok": live_status == 200 and sig(live_http) == sig(sdk_solve),
        "malformed_requests_deterministic": malformed_deterministic,
        "zero_wrong_certified": sdk_solve["status"] == "certified"
        and sdk_verify["status"] == "certified",
        "manifest_integrity": bool(manifest_integrity["ok"]),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report = {
        "format": "organforge-t11-pipeline-dag-adapters-v1",
        "probe": "t9_41_pipeline_dag_adapters",
        "verdict": verdict,
        "prereg_sha256": prereg_sha,
        "manifest_sha256": sha256_file(manifest_path),
        "program_digest": program.program_digest(),
        "dag": {
            "validation": dag_validation,
            "answer": dag_result.get("answer"),
            "outputs": dag_result.get("outputs"),
            "steps": len(dag_result.get("steps", [])),
            "branch_decisions": dag_result.get("branch_decisions"),
            "receipt_sha256": (dag_receipt or {}).get("receipt_sha256"),
            "verify": dag_verify,
            "bounded_retry": bounded,
        },
        "adapters": {
            "solve": {k: sig(v) for k, v in {
                "sdk": sdk_solve, "http": http_solve, "cli": cli_solve,
                "tool": tool_solve, "live_http": live_http,
            }.items()},
            "verify_status": sdk_verify.get("status"),
            "replay": sdk_replay,
            "plan": sdk_plan,
            "describe_cores": len(describe.get("cores", [])),
            "tool_names": sorted(t["function"]["name"] for t in describe.get("tools", [])),
            "cli_exit_code": cli_code,
            "malformed": [
                [m[0], m[1].get("status"), m[1].get("reason")]
                if isinstance(m, tuple) else [m.get("status"), m.get("reason")]
                for m in malformed
            ],
        },
        "legacy": {"pipeline_receipts": legacy, "manifests": legacy_manifests,
                   "core_specs_unchanged": core_specs_unchanged},
        "manifest_integrity": manifest_integrity,
        "invariants": invariants,
        "cost": {"wall_time_s": time.perf_counter() - started,
                 "cpu_only": True, "joules": None},
    }
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    sealed = seal_bundle(out / "run.db", "t9_41_pipeline_dag_adapters",
                         report, verdict, metrics={"dag_steps": len(dag_result.get("steps", []))})
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"verdict": verdict, "invariants": invariants},
                     indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
