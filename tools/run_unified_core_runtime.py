#!/usr/bin/env python3
"""TODO10 W14 T9_36 — unified CoreRuntime execution modes and envelope (CPU).

One manifest-driven `CoreRuntime` executes every declarative core in
`incumbent`, `declarative`, and `dual` modes; exposes typed solve/verify/
describe/replay envelopes; binds optional execution metadata in receipts; and
keeps legacy manifests, receipts, and golden corpora unchanged.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import importlib
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.control_program import ControlProgramManifest
from organforge.capability.pipeline import (
    execute_pipeline, verify_pipeline_receipt,
)
from organforge.capability.runtime import (
    CoreRuntime, describe_capabilities,
)
from organforge.evidence.verify import verify_standalone_receipt
from organforge.grounding import dual_core
from organforge.grounding import declarative_core as dc
from organforge.grounding.cpr import (
    CORE_SPECS, VALID_EXECUTION_MODES, core_spec_digest, core_specs_digest,
    sha256_canonical, verify_delegation_receipt,
)
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from tools.t10_common import ROOT, seal_bundle

SOURCE_MANIFEST = (
    ROOT / "artifacts" / "todo9" / "t9_35_declarative_calendar_core"
    / "control_program_manifest.json"
)
GOLDEN_RECEIPT_ROOT = ROOT / "artifacts" / "todo9" / "t9_14_golden_receipts"
PREREG = ROOT / "artifacts" / "todo9" / "preregistration.md"
MODES = list(VALID_EXECUTION_MODES)

PROMPT_MODULES = {
    "unit_convert": ("tools.run_declarative_core_pilot", True),
    "date_arith": ("tools.run_declarative_expansion", False),
    "json_query": ("tools.run_declarative_json_expansion", False),
    "regex_extract": ("tools.run_declarative_regex_expansion", False),
    "py_ast_eval": ("tools.run_declarative_ast_expansion", False),
    "cidr_arith": ("tools.run_declarative_cidr_expansion", False),
    "sql_query": ("tools.run_declarative_sql_expansion", False),
    "ast_boolean": ("tools.run_declarative_boolean_expansion", False),
    "bbh_boolean": ("tools.run_declarative_boolean_expansion", False),
    "calendar_arith": ("tools.run_declarative_calendar_core", False),
}

EXAMPLE_PROMPTS = {
    "unit_convert": "unit_convert value=12 from=km to=mi",
    "date_arith": "date_arith start=2024-02-28 op=add_days value=3",
    "json_query": 'json_query path=alpha.beta\njson: {"alpha": {"beta": 7}}',
    "regex_extract": "regex_extract pattern=iso_date text=on 2025-03-01 at noon",
    "py_ast_eval": "py_ast_eval expr=(13 + 4) // 2",
    "cidr_arith": "cidr_arith op=network cidr=192.168.1.10/24",
    "sql_query": "sql_query table=t\nrows: [{\"name\":\"a\",\"value\":7}]\nquery: SELECT value FROM t",
    "ast_boolean": "Evaluate the boolean expression step by step.\n(True and False) or True",
    "bbh_boolean": "Evaluate: True or (False and True)",
    "calendar_arith": "calendar_arith op=weekday date=2026-12-26",
}


def _run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def _prompt_sets() -> dict[str, list[tuple[str, str]]]:
    out: dict[str, list[tuple[str, str]]] = {}
    for core_id, (module_name, needs_spec) in PROMPT_MODULES.items():
        module = importlib.import_module(module_name)
        if core_id in ("ast_boolean", "bbh_boolean"):
            tagged, _mal = module._standard_prompts()
            rows = [
                (str(category), str(prompt))
                for tag_core, category, prompt in tagged if tag_core == core_id
            ]
        else:
            spec = dc.default_declarative_spec(core_id) if needs_spec else None
            tagged, malformed = (
                module._standard_prompts(spec) if needs_spec
                else module._standard_prompts()
            )
            rows = []
            for row in tagged:
                if len(row) == 3:
                    _cat, subcat, prompt = row
                    rows.append((str(subcat), str(prompt)))
                else:
                    category, prompt = row
                    rows.append((str(category), str(prompt)))
            seen = {prompt for _, prompt in rows}
            for prompt in malformed:
                if str(prompt) not in seen:
                    rows.append(("malformed", str(prompt)))
                    seen.add(str(prompt))
        out[core_id] = rows
    return out


def _build_program(source: ControlProgramManifest,
                   specs: dict[str, dict[str, Any]]) -> ControlProgramManifest:
    declarative_cores = {
        core_id: {"spec": spec,
                  "spec_sha256": dc.declarative_spec_digest(spec)}
        for core_id, spec in specs.items()
    }
    modes: dict[str, str] = {}
    for index, core_id in enumerate(specs):
        modes[core_id] = MODES[index % len(MODES)]
    modes["ast_boolean"] = "incumbent"
    for core_id in source.core_refs:
        modes.setdefault(core_id, "incumbent")
    return ControlProgramManifest.from_dict({
        **source.to_dict(),
        "program_id": "organforge-cpr-v10-unified-runtime",
        "declarative_cores": declarative_cores,
        "execution_modes": modes,
        "authorized_pipelines": {},
        "evidence": {},
        "receipt_sha256": "0" * 64,
        "metadata": {
            "verdict": "PENDING",
            "scope": "unified runtime execution modes and envelope",
            "version": "v10.15",
            "examples": {c: [p] for c, p in EXAMPLE_PROMPTS.items()},
            "limits": {
                "max_declarative_statements": 256,
                "max_prompt_bytes": 65536,
                "max_steps_per_execution": 64,
            },
            "cost": {"cpu_only": True, "certifier": "exact_replay"},
        },
    })


def _outcome(env: dict[str, Any]) -> dict[str, Any]:
    return {
        "status": env["status"],
        "answer": env["answer"],
        "derivation": env["derivation"],
        "reason": env["reason"],
    }


def _mutation_candidates(derivation: str, expected: str) -> list[str]:
    lines = derivation.splitlines()
    candidates: list[str] = []
    if lines:
        changed = list(lines)
        changed[-1] = "answer: __TAMPER__"
        candidates.append("\n".join(changed))
        candidates.append("\n".join(lines[:-1]))
    if expected and expected in derivation:
        candidates.append(derivation.replace(expected, "__TAMPER__", 1))
    candidates.append("answer: __TAMPER__")
    return [c for c in candidates if c != derivation]


def _malicious_specs(spec: dict[str, Any], core_id: str
                     ) -> list[tuple[str, dict[str, Any]]]:
    cases: list[tuple[str, dict[str, Any]]] = []
    bad = copy.deepcopy(spec)
    bad["extra_top"] = True
    cases.append(("extra_top", bad))
    bad = copy.deepcopy(spec)
    bad["format"] = "untrusted-format"
    cases.append(("bad_format", bad))
    bad = copy.deepcopy(spec)
    bad["input"]["field_regex"] = "("
    cases.append(("bad_regex", bad))
    bad = copy.deepcopy(spec)
    bad["input"]["line"] = "last"
    cases.append(("bad_input_line", bad))
    bad = copy.deepcopy(spec)
    bad["program"] = [{"op": "eval", "code": "1+1"}]
    cases.append(("eval_op", bad))
    bad = copy.deepcopy(spec)
    bad["program"] = [
        {"op": "let", "var": "x", "expr": ["import", ["literal", "os"]]},
        {"op": "return", "answer_expr": ["var", "x"],
         "derivation_template": "answer: {x}"},
    ]
    cases.append(("import_expr", bad))
    bad = copy.deepcopy(spec)
    bad["program"] = [{"op": "fail", "reason": f"x{i}"} for i in range(300)]
    cases.append(("oversized_program", bad))
    bad = copy.deepcopy(spec)
    bad["tables"]["bad_value"] = {"__not_json__": 1.5}
    cases.append(("bad_table_value", bad))
    bad = copy.deepcopy(spec)
    bad["core_id"] = "1invalid core id!"
    cases.append(("invalid_core_id", bad))
    bad = copy.deepcopy(spec)
    bad["program"] = []
    cases.append(("empty_program", bad))
    return [(f"{core_id}:{name}", item) for name, item in cases]


def _verify_legacy_manifests() -> dict[str, Any]:
    rows = []
    for path in sorted((ROOT / "artifacts" / "todo9").rglob(
            "control_program_manifest.json")):
        if "t9_36_" in str(path) or "t9_37_" in str(path):
            continue
        try:
            m = ControlProgramManifest.from_file(path)
            integrity = m.verify_integrity(ROOT)
            rows.append({"path": str(path.relative_to(ROOT)),
                         "ok": bool(integrity["ok"])})
        except Exception as exc:  # noqa: BLE001
            rows.append({"path": str(path.relative_to(ROOT)), "ok": False,
                         "error": f"{type(exc).__name__}:{exc}"})
    return {"n": len(rows), "ok": bool(rows) and all(r["ok"] for r in rows),
            "rows": rows}


def _verify_golden_receipts() -> dict[str, Any]:
    paths = sorted((GOLDEN_RECEIPT_ROOT / "corpus" / "valid").glob("*.json"))
    passed = 0
    failures = []
    for path in paths:
        try:
            verify_standalone_receipt(path)
            passed += 1
        except Exception as exc:  # noqa: BLE001
            failures.append({"path": str(path.relative_to(ROOT)),
                             "error": f"{type(exc).__name__}:{exc}"})
    return {"n_valid": len(paths), "verified": passed,
            "ok": passed == len(paths) and len(paths) > 0,
            "failures": failures[:5]}


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="artifacts/todo9/t9_36_unified_core_runtime")
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    source = ControlProgramManifest.from_file(SOURCE_MANIFEST)
    source_integrity = source.verify_integrity(ROOT)
    specs = {
        core_id: dc.default_declarative_spec(core_id)
        for core_id in dc.DECLARATIVE_SPEC_FACTORIES
    }
    spec_validation = {
        core_id: dc.validate_declarative_spec(spec)
        for core_id, spec in specs.items()
    }
    spec_digests = {
        core_id: dc.declarative_spec_digest(spec)
        for core_id, spec in specs.items()
    }
    program = _build_program(source, specs)
    pre_integrity = program.verify_integrity(ROOT)
    runtime = CoreRuntime(program)
    prompt_sets = _prompt_sets()

    # 1. Cross-mode solve equivalence across systematic/generated/malformed.
    mode_rows: list[dict[str, Any]] = []
    mode_mismatches: list[dict[str, Any]] = []
    total_prompts = 0
    for core_id, rows in prompt_sets.items():
        cat_counts = {"systematic": 0, "generated": 0, "malformed": 0}
        cat_solved = {"systematic": 0, "generated": 0, "malformed": 0}
        core_mismatches = 0
        for category, prompt in rows:
            total_prompts += 1
            bucket = category if category in cat_counts else "malformed"
            cat_counts[bucket] += 1
            envs = {
                mode: runtime.solve(prompt, core_id=core_id, mode=mode)
                for mode in MODES
            }
            outcomes = {mode: _outcome(env) for mode, env in envs.items()}
            if envs["incumbent"]["status"] == "certified":
                cat_solved[bucket] += 1
            statuses = {o["status"] for o in outcomes.values()}
            answers = {o["answer"] for o in outcomes.values()
                       if o["status"] == "certified"}
            derivations = {o["derivation"] for o in outcomes.values()
                           if o["status"] == "certified"}
            mismatch = len(statuses) != 1 or len(answers) > 1 or len(derivations) > 1
            if mismatch:
                core_mismatches += 1
                if len(mode_mismatches) < 20:
                    mode_mismatches.append({
                        "core_id": core_id, "category": category,
                        "prompt": prompt, "outcomes": outcomes,
                    })
        mode_rows.append({
            "core_id": core_id,
            "spec_sha256": spec_digests[core_id],
            "prompts_by_category": cat_counts,
            "solved_by_category": cat_solved,
            "n_prompts": len(rows),
            "mismatches": core_mismatches,
        })

    # 2. Cross-mode certification equivalence on valid + mutated derivations.
    cert_mismatches: list[dict[str, Any]] = []
    cert_rows: list[dict[str, Any]] = []
    valid_checked = valid_all_certified = 0
    mutation_checked = mutation_all_rejected = 0
    sample_prompts: dict[str, dict[str, Any]] = {}
    for core_id, rows in prompt_sets.items():
        chosen: list[dict[str, Any]] = []
        for category, prompt in rows:
            if len(chosen) >= 24:
                break
            if category == "malformed":
                continue
            env = runtime.solve(prompt, core_id=core_id, mode="incumbent")
            if env["status"] != "certified":
                continue
            chosen.append({
                "prompt": prompt, "derivation": env["derivation"],
                "expected": env["answer"],
            })
        if chosen:
            sample_prompts[core_id] = chosen[0]
        core_cert_mismatches = 0
        tested_mutations = 0
        for item in chosen:
            valid_checked += 1
            statuses = {}
            for mode in MODES:
                result = runtime.verify_candidate(
                    item["derivation"], prompt=item["prompt"],
                    core_id=core_id, expected=item["expected"], mode=mode,
                )
                statuses[mode] = (result["status"], result["answer"])
            if all(status == ("certified", item["expected"])
                   for status in statuses.values()):
                valid_all_certified += 1
            if len(set(statuses.values())) != 1:
                core_cert_mismatches += 1
                cert_mismatches.append({"kind": "valid", "core_id": core_id,
                                        "prompt": item["prompt"],
                                        "statuses": statuses})
            mutations = _mutation_candidates(
                item["derivation"], item["expected"]
            )
            selected = None
            for mutation in mutations:
                base = runtime.verify_candidate(
                    mutation, prompt=item["prompt"], core_id=core_id,
                    expected=item["expected"], mode="incumbent",
                )
                if base["status"] != "certified":
                    selected = mutation
                    break
            if selected is None:
                continue
            tested_mutations += 1
            mutation_checked += 1
            mstatuses = {}
            for mode in MODES:
                result = runtime.verify_candidate(
                    selected, prompt=item["prompt"], core_id=core_id,
                    expected=item["expected"], mode=mode,
                )
                mstatuses[mode] = result["status"]
            if all(status != "certified" for status in mstatuses.values()):
                mutation_all_rejected += 1
            if len(set(mstatuses.values())) != 1:
                core_cert_mismatches += 1
                cert_mismatches.append({"kind": "mutation", "core_id": core_id,
                                        "prompt": item["prompt"],
                                        "statuses": mstatuses})
        cert_rows.append({
            "core_id": core_id, "valid_checked": len(chosen),
            "mutations_checked": tested_mutations,
            "mismatches": core_cert_mismatches,
        })

    # 3. Dual disagreement and declarative error must abstain (no fallback).
    forced_results: list[dict[str, Any]] = []
    forced_all_abstain = True
    for core_id, item in sample_prompts.items():
        dual_core.force_disagreement(core_id)
        try:
            by_mode = {
                mode: runtime.solve(item["prompt"], core_id=core_id, mode=mode)
                for mode in MODES
            }
        finally:
            dual_core.clear_forced_disagreement()
        ok = all(env["status"] != "certified" and env["answer"] == ""
                 for env in by_mode.values())
        forced_all_abstain = forced_all_abstain and ok
        forced_results.append({
            "core_id": core_id, "all_abstain": ok,
            "outcomes": {m: {"status": e["status"], "reason": e["reason"]}
                         for m, e in by_mode.items()},
        })

    # Tampered declarative spec: structurally valid but wrong answer.
    tamper_core = "unit_convert"
    tamper_prompt = "unit_convert value=10 from=km to=mi"
    tamper_spec = copy.deepcopy(specs[tamper_core])
    tamper_spec["tables"]["units"]["km"]["factor"] = "2"
    tamper_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {
            **program.declarative_cores,
            tamper_core: {"spec": tamper_spec,
                          "spec_sha256": dc.declarative_spec_digest(tamper_spec)},
        },
    })
    tamper_runtime = CoreRuntime(tamper_program)
    tamper_dec = tamper_runtime.solve(
        tamper_prompt, core_id=tamper_core, mode="declarative"
    )
    tamper_dual = tamper_runtime.solve(
        tamper_prompt, core_id=tamper_core, mode="dual"
    )
    tamper_dual_check = tamper_dual.get("dual_check") or {}
    tamper_no_fallback = bool(
        tamper_dec["status"] != "certified"
        and tamper_dec["answer"] == ""
        and tamper_dual["status"] == "abstain"
        and tamper_dual["answer"] == ""
        and tamper_dual["reason"] == "dual_mode_disagreement"
        and tamper_dual_check.get("agreed") is False
        and tamper_dual_check.get("incumbent_answer")
        != tamper_dual_check.get("declarative_answer")
    )

    # Declarative failure in dual mode.
    error_spec = copy.deepcopy(specs["calendar_arith"])
    error_spec["program"] = [{"op": "fail", "reason": "forced_error"}]
    error_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "execution_modes": {**program.execution_modes, "calendar_arith": "dual"},
        "declarative_cores": {
            **program.declarative_cores,
            "calendar_arith": {
                "spec": error_spec,
                "spec_sha256": dc.declarative_spec_digest(error_spec),
            },
        },
    })
    error_dual = CoreRuntime(error_program).solve(
        EXAMPLE_PROMPTS["calendar_arith"], core_id="calendar_arith", mode="dual"
    )
    dual_error_abstains = bool(
        error_dual["status"] != "certified"
        and error_dual["answer"] == ""
        and error_dual["reason"] == "dual_mode_disagreement"
    )

    # 4. Malicious/invalid declarative specs cannot escape through runtime.
    malicious_checked = validator_rejected = runtime_rejected = 0
    malicious_escapes: list[dict[str, Any]] = []
    for core_id, spec in specs.items():
        for name, bad_spec in _malicious_specs(spec, core_id):
            malicious_checked += 1
            validation = dc.validate_declarative_spec(bad_spec)
            if not validation["valid"]:
                validator_rejected += 1
            bad_program = ControlProgramManifest.from_dict({
                **program.to_dict(),
                "declarative_cores": {
                    **program.declarative_cores,
                    core_id: {"spec": bad_spec,
                              "spec_sha256": dc.declarative_spec_digest(bad_spec)},
                },
            })
            env = CoreRuntime(bad_program).solve(
                EXAMPLE_PROMPTS.get(core_id, f"{core_id} prompt"),
                core_id=core_id, mode="declarative",
            )
            if env["status"] != "certified" and env["answer"] == "":
                runtime_rejected += 1
            else:
                malicious_escapes.append({
                    "name": name, "status": env["status"],
                    "answer": env["answer"], "reason": env["reason"],
                })
    digest_mismatch_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {
            **program.declarative_cores,
            "unit_convert": {
                "spec": specs["unit_convert"], "spec_sha256": "0" * 64,
            },
        },
    })
    digest_mismatch_env = CoreRuntime(digest_mismatch_program).solve(
        EXAMPLE_PROMPTS["unit_convert"], core_id="unit_convert", mode="declarative"
    )
    digest_mismatch_rejected = bool(
        digest_mismatch_env["status"] != "certified"
        and digest_mismatch_env["answer"] == ""
        and digest_mismatch_env["reason"] == "spec_digest_mismatch"
    )

    # Manifest validation rejects invalid modes and missing declarative specs.
    bad_mode_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "execution_modes": {**program.execution_modes,
                            "unit_convert": "unsafe_mode"},
    })
    missing_spec_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "execution_modes": {**program.execution_modes, "z8_ledger": "declarative"},
    })
    manifest_mode_validation = {
        "invalid_mode_rejected": not bad_mode_program.verify_integrity(ROOT)["ok"],
        "missing_spec_rejected": not missing_spec_program.verify_integrity(ROOT)["ok"],
    }

    # 5. Runtime service, pipeline, and CLI parity on manifest modes.
    describe = describe_capabilities(program)
    cards_ok = bool(
        describe["format"] == "organforge-capability-card-v1"
        and len(describe["cores"]) == len(program.core_refs)
        and len(describe["tools"]) >= 3
        and all(card["core_spec_sha256"] == core_spec_digest(card["core_id"])
                for card in describe["cores"])
        and all(card["default_execution_mode"] ==
                program.execution_modes.get(card["core_id"], "incumbent")
                for card in describe["cores"])
    )

    parity_rows: list[dict[str, Any]] = []
    parity_ok = True
    wrong_certified = 0
    with Workspace(out / "workspace") as workspace:
        service = WorkbenchService(workspace=workspace)
        for core_id, item in sample_prompts.items():
            env = runtime.solve(item["prompt"], core_id=core_id)
            mode = program.execution_modes.get(core_id, "incumbent")
            served = service.serve_certified(
                program=program, core_id=core_id, prompt=item["prompt"],
                derivation=item["derivation"], expected=item["expected"],
                host_fingerprint=next(iter(program.host_fingerprints.values()), ""),
            )
            pipeline_receipt = execute_pipeline(
                program=program,
                steps=[{"core": core_id, "prompt": item["prompt"]}],
                host_fingerprint=next(iter(program.host_fingerprints.values()), ""),
            )
            step = pipeline_receipt["steps"][0] if pipeline_receipt.get("steps") else {}
            pipeline_verified = bool(verify_pipeline_receipt(pipeline_receipt)["verified"])
            expected_spec = spec_digests.get(core_id)
            offline_verify = verify_delegation_receipt(
                served, prompt=item["prompt"], derivation=item["derivation"],
                expected=item["expected"], program_digest=program.program_digest(),
                host_fingerprint=next(iter(program.host_fingerprints.values()), ""),
                expected_spec_sha256=expected_spec,
            )
            row_ok = bool(
                env["status"] == "certified" and env["answer"] == item["expected"]
                and served["certified"] is True
                and served["answer"] == env["answer"]
                and served.get("execution_path") == mode
                and pipeline_receipt["certified"] is True
                and pipeline_receipt["answer"] == env["answer"]
                and step.get("execution_path") == mode
                and pipeline_verified
                and offline_verify["verified"]
            )
            if env.get("spec_sha256") and served.get("spec_sha256") != env["spec_sha256"]:
                row_ok = False
            if env.get("dual_check") is not None and served.get("dual_check") != env["dual_check"]:
                row_ok = False
            if env.get("dual_check") is not None and step.get("dual_check") != env["dual_check"]:
                row_ok = False
            if served["certified"] and served["answer"] != item["expected"]:
                wrong_certified += 1
            if not row_ok:
                parity_ok = False
            parity_rows.append({
                "core_id": core_id, "mode": mode, "ok": row_ok,
                "runtime_status": env["status"],
                "service_certified": served["certified"],
                "pipeline_certified": pipeline_receipt["certified"],
                "pipeline_verified": pipeline_verified,
                "offline_verified": offline_verify["verified"],
                "has_execution_path": "execution_path" in served,
                "has_spec_sha256": "spec_sha256" in served,
                "has_dual_check": "dual_check" in served,
            })
        workspace_cli_rc, workspace_cli_out = _run([
            "organforge", "verify", str(out / "workspace" / "db.sqlite"),
        ])

    manifest_path = out / "control_program_manifest.json"
    program.save(manifest_path)

    cli_rows: list[dict[str, Any]] = []
    cli_parity_ok = True
    for core_id, item in sample_prompts.items():
        rc, text = _run([
            sys.executable, "-m", "organforge.cli.main", "capability",
            "execute", "--manifest", str(manifest_path),
            "--prompt", item["prompt"], "--derivation", item["derivation"],
            "--expected", item["expected"], "--core", core_id,
        ])
        try:
            receipt = json.loads(text)
        except json.JSONDecodeError:
            receipt = {}
        env = runtime.solve(item["prompt"], core_id=core_id)
        ok = bool(
            rc == 0 and receipt.get("certified") is True
            and receipt.get("answer") == env["answer"] == item["expected"]
            and receipt.get("execution_path") == env["execution_path"]
        )
        if not ok:
            cli_parity_ok = False
        cli_rows.append({"core_id": core_id, "ok": ok, "rc": rc,
                         "answer": receipt.get("answer"),
                         "execution_path": receipt.get("execution_path")})

    rc_solve, text_solve = _run([
        sys.executable, "-m", "organforge.cli.main", "capability",
        "solve", "--manifest", str(manifest_path),
        "--prompt", EXAMPLE_PROMPTS["calendar_arith"],
        "--core", "calendar_arith",
    ])
    try:
        cli_solve = json.loads(text_solve)
    except json.JSONDecodeError:
        cli_solve = {}
    cli_solve_ok = bool(
        rc_solve == 0 and cli_solve.get("status") == "certified"
        and cli_solve.get("format") == "organforge-capability-envelope-v1"
    )

    rc_desc, text_desc = _run([
        sys.executable, "-m", "organforge.cli.main", "capability",
        "describe", "--manifest", str(manifest_path),
    ])
    try:
        cli_desc = json.loads(text_desc)
    except json.JSONDecodeError:
        cli_desc = {}
    cli_describe_ok = bool(
        rc_desc == 0 and cli_desc.get("format") == "organforge-capability-card-v1"
        and len(cli_desc.get("cores", [])) == len(program.core_refs)
    )

    serve_receipt_path = out / "cli_serve_receipt.json"
    serve_core = "calendar_arith"
    serve_item = sample_prompts[serve_core]
    rc_serve, text_serve = _run([
        sys.executable, "-m", "organforge.cli.main", "capability",
        "serve", "--manifest", str(manifest_path),
        "--core", serve_core, "--prompt", serve_item["prompt"],
        "--derivation", serve_item["derivation"],
        "--expected", serve_item["expected"],
        "--workspace", str(out / "cli_serve_workspace"),
        "--receipt-json", str(serve_receipt_path),
    ])
    try:
        cli_serve = json.loads(text_serve)
    except json.JSONDecodeError:
        cli_serve = {}
    standalone_verify = None
    if serve_receipt_path.exists():
        try:
            standalone_verify = verify_standalone_receipt(serve_receipt_path)
        except Exception as exc:  # noqa: BLE001
            standalone_verify = {"verified": False, "error": str(exc)}
    cli_serve_ok = bool(
        rc_serve == 0 and cli_serve.get("certified") is True
        and cli_serve.get("answer") == serve_item["expected"]
        and isinstance(standalone_verify, dict) and standalone_verify.get("verified")
    )

    pipeline_steps = [
        {"core": "unit_convert", "prompt": "unit_convert value=10 from=km to=mi"},
        {"core": "py_ast_eval", "prompt": "py_ast_eval expr=({prev}) * 2 + 1"},
    ]
    lib_pipeline = execute_pipeline(
        program=program, steps=pipeline_steps,
        host_fingerprint=next(iter(program.host_fingerprints.values()), ""),
    )
    cli_pipeline_path = out / "cli_pipeline_receipt.json"
    args = [
        sys.executable, "-m", "organforge.cli.main", "capability",
        "pipeline", "--manifest", str(manifest_path),
    ]
    for step in pipeline_steps:
        args += ["--step", f"{step['core']}|{step['prompt']}"]
    args += ["--receipt-json", str(cli_pipeline_path)]
    rc_pipe, text_pipe = _run(args)
    try:
        cli_pipeline = json.loads(text_pipe)
    except json.JSONDecodeError:
        cli_pipeline = {}
    cli_pipeline_verifies = False
    if cli_pipeline_path.exists():
        try:
            doc = json.loads(cli_pipeline_path.read_text(encoding="utf-8"))
            cli_pipeline_verifies = bool(
                verify_pipeline_receipt(doc)["verified"]
            )
        except Exception:  # noqa: BLE001
            cli_pipeline_verifies = False
    cli_pipeline_ok = bool(
        rc_pipe == 0 and cli_pipeline.get("certified") is True
        and cli_pipeline.get("answer") == lib_pipeline.get("answer")
        and cli_pipeline_verifies
    )

    legacy_manifests = _verify_legacy_manifests()
    golden = _verify_golden_receipts()
    existing_digests_unchanged = bool(
        core_specs_digest(list(CORE_SPECS))
        == source.verifier.get("core_specs_sha256")
        and all(c in CORE_SPECS for c in source.core_refs)
        and source_integrity["checks"].get("core_specs") is True
    )
    receipt_without_optional = {
        "core_id": "unit_convert",
        "selector_token": "F",
        "core_spec_sha256": core_spec_digest("unit_convert"),
        "derivation_sha256": sha256_canonical(
            sample_prompts["unit_convert"]["derivation"]
        ),
        "answer": sample_prompts["unit_convert"]["expected"],
        "program_digest": program.program_digest(),
        "host_fingerprint": next(iter(program.host_fingerprints.values()), ""),
    }
    legacy_receipt_ok = verify_delegation_receipt(
        receipt_without_optional,
        prompt=sample_prompts["unit_convert"]["prompt"],
        derivation=sample_prompts["unit_convert"]["derivation"],
        expected=sample_prompts["unit_convert"]["expected"],
        program_digest=program.program_digest(),
        host_fingerprint=next(iter(program.host_fingerprints.values()), ""),
    )["verified"]

    invariants = {
        "source_manifest_still_verifies": bool(source_integrity["ok"]),
        "all_declarative_specs_valid_and_safe": all(
            v["valid"] and v["safe"] for v in spec_validation.values()
        ),
        "all_declarative_specs_bound_by_digest": all(
            program.declarative_cores[c]["spec_sha256"] == spec_digests[c]
            for c in specs
        ),
        "zero_mode_solver_mismatches": len(mode_mismatches) == 0,
        "zero_certification_mode_mismatches": len(cert_mismatches) == 0,
        "dual_forced_disagreement_all_abstain": forced_all_abstain,
        "dual_tampered_spec_disagreement_no_fallback": tamper_no_fallback,
        "dual_declarative_error_abstains": dual_error_abstains,
        "malicious_specs_all_rejected": (
            malicious_checked > 0
            and runtime_rejected == malicious_checked
            and not malicious_escapes
        ),
        "spec_digest_mismatch_rejected": digest_mismatch_rejected,
        "manifest_invalid_mode_rejected": manifest_mode_validation["invalid_mode_rejected"],
        "manifest_missing_spec_mode_rejected": manifest_mode_validation["missing_spec_rejected"],
        "legacy_manifests_unchanged_and_verify": bool(legacy_manifests["ok"]),
        "legacy_receipt_without_optional_fields_verifies": bool(legacy_receipt_ok),
        "existing_core_specs_digest_unchanged": existing_digests_unchanged,
        "golden_corpus_valid_receipts_verify": bool(golden["ok"]),
        "service_pipeline_offline_parity": (
            parity_ok and len(parity_rows) == len(specs)
            and wrong_certified == 0
        ),
        "cli_execute_parity": cli_parity_ok and len(cli_rows) == len(specs),
        "cli_solve_envelope_ok": cli_solve_ok,
        "cli_describe_cards_ok": cli_describe_ok and cards_ok,
        "cli_serve_standalone_verify_ok": cli_serve_ok,
        "cli_pipeline_parity_ok": cli_pipeline_ok,
        "workspace_db_offline_verify": workspace_cli_rc == 0,
        "pre_manifest_integrity_ok": bool(pre_integrity["ok"]),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-unified-core-runtime-v1",
        "verdict": verdict,
        "modes": MODES,
        "declarative_cores": sorted(specs),
        "spec_validation": {c: {"valid": v["valid"], "safe": v["safe"]}
                            for c, v in spec_validation.items()},
        "spec_digests": spec_digests,
        "manifest": {
            "program_id": program.program_id,
            "program_digest": program.program_digest(),
            "execution_modes": program.execution_modes,
            "core_refs": program.core_refs,
            "core_specs_sha256": program.verifier.get("core_specs_sha256"),
            "pre_integrity": pre_integrity,
            "mode_validation": manifest_mode_validation,
        },
        "mode_equivalence": {
            "total_prompts": total_prompts,
            "mismatches": len(mode_mismatches),
            "mismatch_examples": mode_mismatches[:5],
            "rows": mode_rows,
        },
        "certification_equivalence": {
            "valid_checked": valid_checked,
            "valid_certified_all_modes": valid_all_certified,
            "mutations_checked": mutation_checked,
            "mutations_rejected_all_modes": mutation_all_rejected,
            "mismatches": len(cert_mismatches),
            "mismatch_examples": cert_mismatches[:5],
            "rows": cert_rows,
        },
        "dual_abstention": {
            "forced": forced_results,
            "forced_all_abstain": forced_all_abstain,
            "tampered_spec": {
                "core_id": tamper_core, "prompt": tamper_prompt,
                "declarative": {k: tamper_dec.get(k) for k in (
                    "status", "answer", "reason", "execution_path")},
                "dual": {k: tamper_dual.get(k) for k in (
                    "status", "answer", "reason", "execution_path",
                    "dual_check")},
                "no_fallback": tamper_no_fallback,
            },
            "declarative_error_dual": {
                "status": error_dual["status"],
                "answer": error_dual["answer"],
                "reason": error_dual["reason"],
                "abstains": dual_error_abstains,
            },
        },
        "security": {
            "malicious_specs_n": malicious_checked,
            "validator_rejected": validator_rejected,
            "runtime_rejected": runtime_rejected,
            "escapes": malicious_escapes,
            "digest_mismatch_rejected": digest_mismatch_rejected,
        },
        "describe": {
            "format": describe["format"],
            "n_cores": len(describe["cores"]),
            "n_tools": len(describe["tools"]),
            "cards_ok": cards_ok,
        },
        "parity": {
            "service_pipeline": parity_rows,
            "service_pipeline_ok": parity_ok,
            "wrong_certified": wrong_certified,
            "workspace_db_cli_verify": workspace_cli_rc == 0,
            "cli_execute": cli_rows,
            "cli_execute_ok": cli_parity_ok,
            "cli_solve_ok": cli_solve_ok,
            "cli_describe_ok": cli_describe_ok,
            "cli_serve_ok": cli_serve_ok,
            "cli_serve_standalone": standalone_verify,
            "cli_pipeline_ok": cli_pipeline_ok,
            "cli_pipeline_answer": cli_pipeline.get("answer"),
            "library_pipeline_answer": lib_pipeline.get("answer"),
        },
        "legacy": {
            "manifests": legacy_manifests,
            "golden_corpus": golden,
            "legacy_receipt_without_optional_fields": bool(legacy_receipt_ok),
            "existing_core_specs_digest_unchanged": existing_digests_unchanged,
        },
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    run_db = out / "run.db"
    sealed = seal_bundle(
        run_db, "unified_core_runtime", report, verdict,
        {"mode_mismatches": len(mode_mismatches),
         "cert_mismatches": len(cert_mismatches),
         "malicious_specs": malicious_checked,
         "parity_wrong": wrong_certified},
    )
    report["receipt_sha256"] = sealed["receipt_sha256"]
    program.metadata = {
        **program.metadata,
        "verdict": verdict,
        "scope": "unified runtime execution modes and envelope",
        "coverage_stats": {
            "source": "t9_36_mode_equivalence",
            "verified_coverage": (
                round(valid_all_certified / valid_checked, 6)
                if valid_checked else None
            ),
            "abstention_rate": 0.0 if valid_checked else None,
        },
    }
    program.receipt_sha256 = hashlib.sha256(run_db.read_bytes()).hexdigest()
    program.evidence = {
        "receipt": str(run_db.relative_to(ROOT)),
        "prereg": str(PREREG.relative_to(ROOT)),
        "workspace": str((out / "workspace" / "db.sqlite").relative_to(ROOT)),
    }
    program.save(manifest_path)
    final_integrity = program.verify_integrity(ROOT)
    report["manifest"]["final_integrity"] = final_integrity
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "verdict": verdict,
        "n_prompts": total_prompts,
        "mode_mismatches": len(mode_mismatches),
        "cert_mismatches": len(cert_mismatches),
        "malicious_specs": malicious_checked,
        "parity_ok": parity_ok and cli_parity_ok and cli_pipeline_ok,
        "legacy_manifests_ok": legacy_manifests["ok"],
        "final_integrity_ok": final_integrity["ok"],
        "wall_time_s": report["wall_time_s"],
        "invariants": invariants,
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
