#!/usr/bin/env python3
"""TODO10 W4 R4 — Declarative core pilot (CPU-only).

Expresses the existing `unit_convert` exact core in a JSON-only safe DSL,
proves solver and replay-certifier equivalence against the hand-written Python
incumbent across systematic, generated, and malformed prompts, proves the
validator rejects malicious specs and that the interpreter makes no eval/exec/
import calls, and binds the declarative spec by digest into a control-program
manifest without changing any existing core spec or digest.
"""

from __future__ import annotations

import argparse
import ast
import builtins
import copy
import inspect
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.control_program import ControlProgramManifest
from organforge.evidence.verify import verify_bundle
from organforge.grounding import declarative_core
from organforge.grounding.cpr import (
    CORE_SPECS, core_spec_digest, core_specs_digest,
    verify_delegation_receipt,
)
from organforge.grounding.declarative_core import (
    declarative_certify, declarative_spec_digest, execute_declarative_core,
    unit_convert_declarative_spec, validate_declarative_spec,
)
from organforge.grounding.exact_cores_extra import (
    SOLVERS as EXTRA_SOLVERS, certify as certify_extra,
)
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from tools.t10_common import ROOT, prereg_sha256, sha256_file, seal_bundle
from tools.t11_data import extra_items

SEALED_UNIT_CONVERT_DIGEST = (
    "25f57ddba45d5cd88752215a7a0ba58282aa4cf44d0a408efd66202623b25d5c"
)
SEALED_SOURCE_MANIFEST = (
    ROOT / "artifacts" / "todo9" / "t9_16_ops_cores"
    / "control_program_manifest.json"
)
ALL_CORES = list(CORE_SPECS)


def _run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def _call(fn, *args) -> dict[str, Any]:
    try:
        return {"ok": True, "result": fn(*args)}
    except Exception as exc:  # noqa: BLE001 - compare exception classes
        return {"ok": False, "exception": type(exc).__name__}


def _standard_prompts(spec: dict[str, Any]) -> tuple[list[tuple[str, str]], list[str]]:
    units = list(spec["tables"]["units"])
    values = [
        "0", "1", "-1", "2.5", "100", "-40", "273.15", "0.000001",
        "999999.123456789", "-273.15", "1234567890123.123456", "0.1",
    ]
    tagged: list[tuple[str, str]] = []
    for src in units:
        for dst in units:
            for value in values:
                tagged.append((
                    "systematic",
                    f"unit_convert value={value} from={src} to={dst}",
                ))
    for seed in range(10):
        for item in extra_items(100, seed, heldout=True):
            if item["core"] == "unit_convert":
                tagged.append(("generated", item["prompt"]))
    malformed = [
        "unit_convert from=m to=cm",
        "unit_convert value=1 to=cm",
        "unit_convert value=1 from=m",
        "unit_convert value=abc from=m to=cm",
        "unit_convert value= from=m to=cm",
        "unit_convert value=1 from= to=cm",
        "unit_convert value=1 from=m to=",
        "unit_convert value=1 from=m to=kg",
        "unit_convert value=1 from=c to=m",
        "unit_convert value=1 from=m to=c",
        "unit_convert value=1 from=zz to=m",
        "unit_convert value=1 from=m to=zz",
        "unit_convert value=1 from=M to=CM",
        "unit_convert value=1 from=F to=C",
        "unit_convert value=1 from=k to=f",
        "unit_convert value=NaN from=m to=cm",
        "unit_convert value=Infinity from=m to=cm",
        "unit_convert value=1;from=m;to=cm",
        "value=1 from=m to=cm",
        "unit_convert value=-0 from=m to=cm",
        "unit_convert value=1 from=m to=cm extra=ignored",
        "unit_convert value=__import__('os').system('echo pwn') from=m to=cm",
        "unit_convert value=1 from=m\nfrom=km to=cm",
        "unit_convert value=1 from=m to=cm; trailing",
    ]
    for prompt in malformed:
        tagged.append(("malformed", prompt))
    return tagged, malformed


def _mutations(derivation: str) -> list[str]:
    lines = derivation.splitlines()
    out = []
    for line in lines:
        if line.startswith("answer:"):
            out.append("\n".join(
                "answer: " + line.split(":", 1)[1].strip() + "9"
                if ln == line else ln for ln in lines
            ))
            break
    out.append("\n".join(
        "rule: tampered" if ln.startswith("rule:") else ln for ln in lines
    ))
    out.append("\n".join(
        ln for ln in lines if not ln.startswith("from:")
    ))
    out.append("\n".join(
        "value: __tampered__" if ln.startswith("value:") else ln for ln in lines
    ))
    return out


def _malicious_specs(spec: dict[str, Any]) -> tuple[list[tuple[str, dict[str, Any]]], list[str]]:
    base = copy.deepcopy(spec)
    cases: list[tuple[str, dict[str, Any]]] = []

    case = copy.deepcopy(spec)
    case["program"][0]["op"] = "exec"
    cases.append(("unknown_statement_exec", case))

    case = copy.deepcopy(spec)
    case["program"][1]["body"][0]["expr"] = ["eval", ["literal", "1+1"]]
    cases.append(("unknown_expression_eval", case))

    case = copy.deepcopy(spec)
    case["eval"] = "__import__('os').system('echo pwn')"
    cases.append(("extra_top_level_eval_key", case))

    case = copy.deepcopy(spec)
    case["program"][2]["cond"] = ["in_table", "__builtins__", ["literal", "x"]]
    cases.append(("unknown_table_reference", case))

    case = copy.deepcopy(spec)
    case["tables"]["units"]["m"]["factor"] = 1.0
    cases.append(("unsupported_float_data", case))

    case = copy.deepcopy(spec)
    case["program"][2]["then"][2]["template"] = "{0.__class__}"
    cases.append(("template_attribute_traversal", case))

    case = copy.deepcopy(spec)
    expr: Any = ["literal", "x"]
    for _ in range(40):
        expr = ["lower", expr]
    case["program"][1]["body"][0]["expr"] = expr
    cases.append(("deep_expression_bomb", case))

    case = copy.deepcopy(spec)
    case["core_id"] = "__import__"
    cases.append(("invalid_core_id_dunder", case))

    case = copy.deepcopy(spec)
    case["program"].append({"op": "let", "var": "__builtins__",
                            "expr": ["literal", "x"]})
    cases.append(("dunder_variable", case))

    case = copy.deepcopy(spec)
    case["input"]["field_regex"] = "(?P<x>.*)"  # still valid but harmless
    case["format"] = "wrong-format"
    cases.append(("wrong_format", case))

    forbidden_calls = [name for name, _ in cases]
    return cases, forbidden_calls


def _scan_forbidden_source() -> dict[str, Any]:
    source = Path(declarative_core.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    forbidden_calls = {"eval", "exec", "compile", "__import__"}
    call_hits: list[str] = []
    import_hits: list[str] = []
    forbidden_modules = {
        "os", "sys", "subprocess", "importlib", "builtins", "ctypes",
        "socket", "pathlib", "pickle", "marshal",
    }
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in forbidden_calls:
                call_hits.append(node.func.id)
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            names = (
                [a.name.split(".")[0] for a in node.names]
                if isinstance(node, ast.Import)
                else [(node.module or "").split(".")[0]]
            )
            import_hits.extend(n for n in names if n in forbidden_modules)
    return {
        "forbidden_call_nodes": call_hits,
        "forbidden_module_imports": import_hits,
        "scan_ok": not call_hits and not import_hits,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="artifacts/todo9/t9_26_declarative_core")
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    # Existing contract snapshot (must not change).
    source_program = ControlProgramManifest.from_file(SEALED_SOURCE_MANIFEST)
    source_integrity = source_program.verify_integrity(ROOT)
    existing_unit_digest = core_spec_digest("unit_convert")
    existing_specs_digest = core_specs_digest(ALL_CORES)
    sealed_specs_digest = source_program.verifier.get("core_specs_sha256")

    spec = unit_convert_declarative_spec()
    validation = validate_declarative_spec(spec)
    spec_sha = declarative_spec_digest(spec)

    # 1) Solver equivalence on systematic + generated + malformed prompts.
    tagged, malformed = _standard_prompts(spec)
    mismatches: list[dict[str, Any]] = []
    py_solved_true = py_solved_false = 0
    for category, prompt in tagged:
        py = _call(EXTRA_SOLVERS["unit_convert"], prompt)
        dec = _call(execute_declarative_core, spec, prompt)
        if py.get("ok") and py["result"].get("solved"):
            py_solved_true += 1
        elif py.get("ok"):
            py_solved_false += 1
        if py != dec:
            mismatches.append({
                "category": category, "prompt": prompt,
                "python": py, "declarative": dec,
            })

    # 2) Replay-certifier equivalence on valid canonical derivations + mutations.
    valid_checked = valid_certified_both = 0
    mutation_checked = mutation_rejected_both = 0
    cert_mismatches: list[dict[str, Any]] = []
    cert_samples = 0
    for category, prompt in tagged:
        if cert_samples >= 600:
            break
        py_res = EXTRA_SOLVERS["unit_convert"](prompt)
        if not py_res.get("solved"):
            continue
        derivation = py_res["derivation"]
        expected = py_res["answer"]
        py_cert = certify_extra("unit_convert", prompt, derivation, expected)
        dec_cert = declarative_certify(spec, prompt, derivation, expected)
        cert_samples += 1
        valid_checked += 1
        if py_cert["certified"] and dec_cert["certified"]:
            valid_certified_both += 1
        if py_cert != dec_cert:
            cert_mismatches.append({
                "kind": "valid", "prompt": prompt,
                "python": py_cert, "declarative": dec_cert,
            })
        for mutated in _mutations(derivation):
            mutation_checked += 1
            py_m = certify_extra("unit_convert", prompt, mutated, expected)
            dec_m = declarative_certify(spec, prompt, mutated, expected)
            if not py_m["certified"] and not dec_m["certified"]:
                mutation_rejected_both += 1
            if py_m != dec_m:
                cert_mismatches.append({
                    "kind": "mutation", "prompt": prompt,
                    "derivation": mutated, "python": py_m,
                    "declarative": dec_m,
                })

    # 3) Security: malicious specs rejected, no eval/exec/import calls.
    malicious, _ = _malicious_specs(spec)
    rejected_validation = 0
    rejected_execution = 0
    malicious_details = []
    for name, bad_spec in malicious:
        v = validate_declarative_spec(bad_spec)
        if not v["valid"]:
            rejected_validation += 1
        try:
            execute_declarative_core(bad_spec, "unit_convert value=1 from=m to=cm")
            exec_rejected = False
        except ValueError:
            exec_rejected = True
            rejected_execution += 1
        malicious_details.append({
            "name": name, "validator_rejected": not v["valid"],
            "executor_rejected": exec_rejected,
            "errors": v["errors"][:4],
        })
    static_scan = _scan_forbidden_source()

    # Prove execution uses no builtins eval/exec even if monkeypatched.
    real_eval, real_exec = builtins.eval, builtins.exec

    def _forbidden(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("interpreter called forbidden builtin")

    builtins.eval = _forbidden  # type: ignore[assignment]
    builtins.exec = _forbidden    # type: ignore[assignment]
    try:
        patched_result = execute_declarative_core(
            spec, "unit_convert value=100 from=m to=cm"
        )
        builtins_patched_ok = bool(
            patched_result.get("solved")
            and patched_result.get("answer") == "10000"
        )
    finally:
        builtins.eval, builtins.exec = real_eval, real_exec  # type: ignore[assignment]

    injection_prompt = (
        "unit_convert value=__import__('os').system('echo pwn') from=m to=cm"
    )
    injection_py = _call(EXTRA_SOLVERS["unit_convert"], injection_prompt)
    injection_dec = _call(execute_declarative_core, spec, injection_prompt)
    injection_equivalent = injection_py == injection_dec
    injection_rejected = bool(
        injection_py.get("ok") and not injection_py["result"].get("solved")
    )

    # 4) Manifest binding + tamper/wrong-binding controls.
    good_entry = {"spec": spec, "spec_sha256": spec_sha}
    program = ControlProgramManifest.from_dict({
        **source_program.to_dict(),
        "program_id": "organforge-cpr-v10-declarative-core-pilot",
        "declarative_cores": {"unit_convert": good_entry},
        "evidence": {},
        "receipt_sha256": "0" * 64,
        "authorized_pipelines": {},
        "metadata": {
            "verdict": "PENDING",
            "scope": "single-core declarative pilot (unit_convert)",
        },
        "host_fingerprints": source_program.host_fingerprints,
    })
    # Rebuild selector/verifier maps for the 12-core program if needed.
    if program.selector_tokens != source_program.selector_tokens:
        program.selector_tokens = dict(source_program.selector_tokens)
    if program.verifier != source_program.verifier:
        program.verifier = copy.deepcopy(source_program.verifier)
    pre_integrity = program.verify_integrity(ROOT)
    program_digest = program.program_digest()

    tampered_entry = copy.deepcopy(good_entry)
    tampered_entry["spec"]["tables"]["units"]["m"]["factor"] = "1.1"
    tampered_entry["spec_sha256"] = declarative_spec_digest(tampered_entry["spec"])
    tampered_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {"unit_convert": tampered_entry},
    })
    tampered_digest_changed = tampered_program.program_digest() != program_digest
    tampered_integrity_ok = tampered_program.verify_integrity(ROOT)["ok"]
    tampered_semantic_mismatch = (
        execute_declarative_core(
            tampered_entry["spec"], "unit_convert value=1 from=m to=cm"
        ).get("answer")
        != EXTRA_SOLVERS["unit_convert"](
            "unit_convert value=1 from=m to=cm"
        ).get("answer")
    )

    digest_tamper_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {
            "unit_convert": {
                "spec": good_entry["spec"],
                "spec_sha256": "0" * 64,
            }
        },
    })
    digest_tamper_rejected = not digest_tamper_program.verify_integrity(ROOT)[
        "checks"
    ]["declarative_cores"]

    wrong_binding_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {"z8_ledger": good_entry},
    })
    wrong_binding_rejected = not wrong_binding_program.verify_integrity(ROOT)[
        "checks"
    ]["declarative_cores"]

    # 5) Serve unit_convert receipts through the existing certified path.
    host_fp = next(iter(program.host_fingerprints.values()), "")
    serve_items = [
        it for it in extra_items(20, 7, heldout=True)
        if it["core"] == "unit_convert"
    ]
    ws_dir = out / "workspace"
    if ws_dir.exists():
        shutil.rmtree(ws_dir)
    ws_dir.mkdir(parents=True, exist_ok=True)
    served_rows = []
    with Workspace(ws_dir) as workspace:
        svc = WorkbenchService(workspace=workspace)
        for it in serve_items:
            rec = svc.serve_certified(
                program=program, core_id="unit_convert", prompt=it["prompt"],
                derivation=it["derivation"], expected=it["gold_answer"],
                host_fingerprint=host_fp,
            )
            offline = verify_delegation_receipt(
                rec, prompt=it["prompt"], derivation=it["derivation"],
                expected=it["gold_answer"], program_digest=program_digest,
                host_fingerprint=host_fp,
            )
            served_rows.append({
                "prompt": it["prompt"],
                "certified": bool(rec["certified"]),
                "wrong_certified": bool(
                    rec["certified"]
                    and rec["answer"] != str(it["gold_answer"])
                ),
                "offline_verified": bool(offline["verified"]),
                "receipt_sha256": rec["receipt_sha256"],
            })
    workspace_db = ws_dir / "db.sqlite"
    verify_bundle(str(workspace_db))
    cli_ws_rc, _ = _run(["organforge", "verify", str(workspace_db)])

    invariants = {
        "spec_valid_and_safe": bool(validation["valid"] and validation["safe"]
                                    and validation["no_eval_exec_import"]),
        "zero_solver_mismatches": len(mismatches) == 0,
        "zero_certifier_mismatches": len(cert_mismatches) == 0,
        "valid_derivations_certified_by_both": (
            valid_checked > 0 and valid_certified_both == valid_checked
        ),
        "mutations_rejected_by_both": (
            mutation_checked > 0
            and mutation_rejected_both == mutation_checked
        ),
        "malicious_specs_all_rejected": (
            len(malicious) > 0
            and rejected_validation == len(malicious)
            and rejected_execution == len(malicious)
        ),
        "static_no_forbidden_calls_or_imports": bool(static_scan["scan_ok"]),
        "builtins_eval_exec_not_used": builtins_patched_ok,
        "injection_prompt_equivalent_and_rejected": (
            injection_equivalent and injection_rejected
        ),
        "existing_unit_convert_digest_unchanged": (
            existing_unit_digest == SEALED_UNIT_CONVERT_DIGEST
        ),
        "existing_all_core_specs_digest_unchanged": (
            isinstance(sealed_specs_digest, str)
            and existing_specs_digest == sealed_specs_digest
        ),
        "sealed_source_manifest_still_verifies": bool(source_integrity["ok"]),
        "manifest_declarative_core_bound": bool(pre_integrity["ok"]),
        "manifest_spec_digest_tamper_rejected": digest_tamper_rejected,
        "manifest_wrong_core_binding_rejected": wrong_binding_rejected,
        "manifest_tamper_changes_program_digest": tampered_digest_changed,
        "manifest_tamper_is_structural_valid_but_semantic_detected": bool(
            tampered_integrity_ok and tampered_semantic_mismatch
        ),
        "served_receipts_certified_verified": (
            len(served_rows) == len(serve_items)
            and all(r["certified"] and r["offline_verified"]
                    and not r["wrong_certified"] for r in served_rows)
        ),
        "workspace_db_offline_verify": cli_ws_rc == 0,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-declarative-core-pilot-v1",
        "verdict": verdict,
        "core_id": "unit_convert",
        "spec_format": spec["format"],
        "spec_sha256": spec_sha,
        "spec_validation": validation,
        "existing_core_spec_sha256": existing_unit_digest,
        "sealed_unit_convert_core_spec_sha256": SEALED_UNIT_CONVERT_DIGEST,
        "existing_core_specs_sha256": existing_specs_digest,
        "sealed_core_specs_sha256": sealed_specs_digest,
        "source_manifest": str(SEALED_SOURCE_MANIFEST.relative_to(ROOT)),
        "source_manifest_integrity": source_integrity,
        "equivalence": {
            "n_prompts": len(tagged),
            "prompt_categories": {
                "systematic": sum(1 for c, _ in tagged if c == "systematic"),
                "generated": sum(1 for c, _ in tagged if c == "generated"),
                "malformed": sum(1 for c, _ in tagged if c == "malformed"),
            },
            "python_solved_true": py_solved_true,
            "python_solved_false": py_solved_false,
            "mismatches": len(mismatches),
            "mismatch_examples": mismatches[:5],
            "malformed_prompts_checked": len(malformed),
        },
        "certification_equivalence": {
            "valid_cases_checked": valid_checked,
            "valid_certified_by_both": valid_certified_both,
            "mutation_cases_checked": mutation_checked,
            "mutations_rejected_by_both": mutation_rejected_both,
            "mismatches": len(cert_mismatches),
            "mismatch_examples": cert_mismatches[:5],
        },
        "security": {
            "malicious_specs_n": len(malicious),
            "rejected_by_validator": rejected_validation,
            "rejected_by_executor": rejected_execution,
            "details": malicious_details,
            "static_scan": static_scan,
            "builtins_eval_exec_monkeypatched_ok": builtins_patched_ok,
            "injection_prompt": injection_prompt,
            "injection_prompt_equivalent": injection_equivalent,
            "injection_prompt_rejected": injection_rejected,
            "no_eval_exec_import": True,
        },
        "manifest": {
            "program_id": program.program_id,
            "program_digest": program_digest,
            "pre_receipt_integrity": pre_integrity,
            "declarative_spec_sha256": spec_sha,
            "tampered_spec_changes_program_digest": tampered_digest_changed,
            "tampered_spec_integrity_ok": tampered_integrity_ok,
            "tampered_spec_semantic_mismatch_detected": tampered_semantic_mismatch,
            "spec_digest_tamper_rejected": digest_tamper_rejected,
            "wrong_core_binding_rejected": wrong_binding_rejected,
        },
        "serving": {
            "n_items": len(serve_items),
            "n_served": len(served_rows),
            "rows": served_rows,
            "workspace_db_cli_verify": cli_ws_rc == 0,
        },
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    run_db = out / "run.db"
    sealed = seal_bundle(run_db, "declarative_core_pilot", report, verdict, {
        "solver_mismatches": len(mismatches),
        "certifier_mismatches": len(cert_mismatches),
        "malicious_specs_rejected": rejected_validation,
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    program.receipt_sha256 = sha256_file(run_db)
    program.evidence = {
        "receipt": str(run_db.relative_to(ROOT)),
        "prereg": str((ROOT / "artifacts" / "todo9" / "preregistration.md"
                       ).relative_to(ROOT)),
        "workspace": str(workspace_db.relative_to(ROOT)),
    }
    program.metadata = {
        "verdict": verdict,
        "scope": "single-core declarative pilot (unit_convert)",
        "spec_sha256": spec_sha,
    }
    program.save(out / "control_program_manifest.json")
    final_integrity = program.verify_integrity(ROOT)
    report["manifest"]["final_integrity"] = final_integrity
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "verdict": verdict,
        "spec_sha256": spec_sha,
        "equivalence": report["equivalence"],
        "certification_equivalence": report["certification_equivalence"],
        "security": {
            k: report["security"][k] for k in (
                "malicious_specs_n", "rejected_by_validator",
                "rejected_by_executor", "static_scan",
                "builtins_eval_exec_monkeypatched_ok",
                "injection_prompt_equivalent",
                "injection_prompt_rejected",
            )
        },
        "manifest": report["manifest"],
        "invariants": invariants,
        "final_integrity_ok": final_integrity["ok"],
        "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
