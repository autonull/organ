#!/usr/bin/env python3
"""TODO10 W6 R4c — declarative `json_query` expansion (CPU-only).
Expresses the existing `json_query` exact core in the JSON-only safe DSL using
safe JSON parse/path/dump expressions and a prefixed-payload statement, proves
solver/certifier equivalence against the hand-written incumbent and the
independent dual path, extends golden-corpus checks for json_query receipts,
proves malicious-spec rejection, and binds the spec by digest into a manifest
without changing any existing core digest.
"""
from __future__ import annotations
import argparse
import ast
import builtins
import copy
import json
import re
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.control_program import ControlProgramManifest
from organforge.evidence.receipts import ReceiptError
from organforge.evidence.verify import verify_bundle, verify_standalone_receipt
from organforge.grounding import declarative_core
from organforge.grounding.cpr import (
    CORE_SPECS, core_spec_digest, core_specs_digest,
    verify_delegation_receipt,
)
from organforge.grounding.declarative_core import (
    declarative_certify, declarative_spec_digest, execute_declarative_core,
    json_query_declarative_spec, validate_declarative_spec,
)
from organforge.grounding.dual_core import dual_answer
from organforge.grounding.exact_cores_extra import (
    SOLVERS as EXTRA_SOLVERS, certify as certify_extra,
)
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from tools.t10_common import ROOT, sha256_file, seal_bundle
from tools.t11_data import extra_items

SEALED_UNIT_CONVERT_DIGEST = (
    "25f57ddba45d5cd88752215a7a0ba58282aa4cf44d0a408efd66202623b25d5c"
)
SEALED_DATE_ARITH_DIGEST = (
    "03e4ef343c408a6fc6c2156e27e602af8e51f10e88907158157bce7a23e3a9d4"
)
SEALED_JSON_QUERY_DIGEST = (
    "bc7c2d77ace477691c2ace4d3456e521f8e48a247397542dccc0cfc34af56d77"
)
SEALED_SOURCE_MANIFEST = (
    ROOT / "artifacts" / "todo9" / "t9_16_ops_cores"
    / "control_program_manifest.json"
)
GOLDEN_CORPUS = ROOT / "artifacts" / "todo9" / "t9_14_golden_receipts"
ALL_CORES = list(CORE_SPECS)


def _run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def _call(fn, *args) -> dict[str, Any]:
    try:
        return {"ok": True, "result": fn(*args)}
    except Exception as exc:  # noqa: BLE001 - compare exception classes
        return {"ok": False, "exception": type(exc).__name__}


def _standard_prompts() -> tuple[list[tuple[str, str]], list[str]]:
    docs = [
        {"alpha": {"beta": [1, {"gamma": 2}]}, "delta": {"epsilon": "red"}},
        {"a": 0, "b": False, "c": None, "d": "", "e": [], "f": {}},
        {"nested": {"items": [{"name": "x", "vals": [1, 2, 3]},
                              {"name": "y"}]}},
        {"x": {"0": "zero", "1": {"deep": [True, False]}}},
        {"weird key": {"k": "v"}, "num": 1.5, "neg": -3,
         "big": 123456789},
    ]
    paths = [
        "", "alpha", "alpha.beta", "alpha.beta.0", "alpha.beta.1.gamma",
        "delta.epsilon", "missing", "alpha.beta.9", "a", "b", "c", "d",
        "e", "f", "nested.items.0.name", "nested.items.1.vals", "x.0",
        "x.1.deep.1", "weird key.k", "num", "neg", "big",
    ]
    tagged: list[tuple[str, str]] = []
    for doc in docs:
        raw = json.dumps(doc, sort_keys=True)
        for path in paths:
            prompt = f"json_query path={path}\njson: {raw}" if path else (
                f"json_query\njson: {raw}"
            )
            tagged.append(("systematic", prompt))
    variations = [
        'json_query path=\njson: {"b": 1, "a": 2}',
        'json_query path=a\n\njson: {"a": 2}',
        '  json_query path=a  \n  json: {"a": 2}  ',
        'json_query path=a\njson: {"a": 1}\njson: {"a": 2}',
        'json_query path=a\njson: {"a": NaN}',
        'json_query path=a\njson: {"a": Infinity}',
    ]
    for prompt in variations:
        tagged.append(("systematic", prompt))
    for seed in range(10):
        for item in extra_items(100, seed, heldout=True):
            if item["core"] == "json_query":
                tagged.append(("generated", item["prompt"]))
    malformed = [
        "",
        "   \n\t",
        "json_query",
        "json_query path=a",
        "json_query path=a\njson:",
        "json_query path=a\njson: invalid",
        "json_query path=a\njson: {invalid}",
        'json_query path=a\njson: {"a": 1,}',
        'json_query path=a\njson: [1, 2',
        'json_query path=a\npayload: {"a": 1}',
        'json_query path=a\njson: {"a": 1} trailing',
        'json_query path=a.b\njson: {"a": 1}',
        'json_query path=a.b\njson: {"a": [1, 2]}',
        'json_query path=a.2\njson: {"a": [1, 2]}',
        'json_query path=a.-1\njson: {"a": [1, 2]}',
        'json_query path=a.x\njson: {"a": [1, 2]}',
        'json_query path=a..b\njson: {"a": {"b": 1}}',
        'json_query path=.a\njson: {"a": 1}',
        'json_query path=a.\njson: {"a": 1}',
        'json_query path=a;b\njson: {"a": 1}',
        'json_query path=a\njson: "just a string"',
        'json_query path=0\njson: [11, 22]',
        'json_query path=-1\njson: [11, 22]',
        'json_query path=__import__("os").system("echo pwn")\njson: {"a": 1}',
        'json_query path=a\njson: {"a": "__import__(\'os\')"}',
        'value=1 json_query path=a\njson: {"a": 1}',
        'JSON_QUERY path=a\njson: {"a": 1}',
        'json_query path=a\njson: {"a": {"b": 1}} extra',
    ]
    for prompt in malformed:
        tagged.append(("malformed", prompt))
    return tagged, malformed


def _prompt_path(prompt: str) -> str | None:
    lines = [ln.strip() for ln in prompt.splitlines() if ln.strip()]
    first = lines[0] if lines else ""
    match = re.search(r"(?:^|\s)path=([^\s;]+)", first)
    return match.group(1) if match else None


def _mutations(derivation: str) -> list[str]:
    lines = derivation.splitlines()
    out: list[str] = []
    for line in lines:
        if line.startswith("answer:"):
            out.append("\n".join(
                "answer: " + line.split(":", 1)[1].strip() + "9"
                if ln == line else ln for ln in lines
            ))
            break
    out.append("\n".join(
        "value: MUTATED" if ln.startswith("value:") else ln for ln in lines
    ))
    out.append("\n".join(
        "path: MUTATED" if ln.startswith("path:") else ln for ln in lines
    ))
    out.append("\n".join(
        ln for ln in lines if not ln.startswith("path:")
    ))
    out.append("\n".join(
        ln for ln in lines if not ln.startswith("value:")
    ))
    return out


def _malicious_specs(spec: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    cases: list[tuple[str, dict[str, Any]]] = []
    case = copy.deepcopy(spec)
    case["program"][0]["op"] = "exec"
    cases.append(("unknown_statement_exec", case))
    case = copy.deepcopy(spec)
    case["program"][2]["expr"] = ["eval", ["literal", "1+1"]]
    cases.append(("unknown_expression_eval", case))
    case = copy.deepcopy(spec)
    case["eval"] = "__import__('os').system('echo pwn')"
    cases.append(("extra_top_level_eval_key", case))
    case = copy.deepcopy(spec)
    case["program"][2]["expr"] = [
        "in_table", "__builtins__", ["literal", "x"],
    ]
    cases.append(("unknown_table_reference", case))
    case = copy.deepcopy(spec)
    case["tables"]["payload_prefixes"] = [1.0]
    cases.append(("unsupported_float_data", case))
    case = copy.deepcopy(spec)
    case["program"][6]["derivation_template"] = "{0.__class__}"
    cases.append(("template_attribute_traversal", case))
    case = copy.deepcopy(spec)
    expr: Any = ["literal", "x"]
    for _ in range(40):
        expr = ["lower", expr]
    case["program"][2]["expr"] = expr
    cases.append(("deep_expression_bomb", case))
    case = copy.deepcopy(spec)
    case["core_id"] = "__import__"
    cases.append(("invalid_core_id_dunder", case))
    case = copy.deepcopy(spec)
    case["program"].append({"op": "let", "var": "__builtins__",
                            "expr": ["literal", "x"]})
    cases.append(("dunder_variable", case))
    case = copy.deepcopy(spec)
    case["format"] = "wrong-format"
    cases.append(("wrong_format", case))
    case = copy.deepcopy(spec)
    case["program"][1]["prefix"] = ""
    cases.append(("empty_payload_prefix", case))
    case = copy.deepcopy(spec)
    case["program"][3]["body"][0]["expr"] = ["parse_json"]
    cases.append(("invalid_parse_json_arity", case))
    return cases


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


def _golden_corpus_check(core_id: str) -> dict[str, Any]:
    manifest = json.loads(
        (GOLDEN_CORPUS / "corpus_manifest.json").read_text(encoding="utf-8")
    )
    entries = [e for e in manifest["entries"] if e.get("core") == core_id]
    valid = valid_ok = mutated = mutated_rejected = 0
    for entry in entries:
        path = GOLDEN_CORPUS / entry["path"]
        if entry["valid"]:
            valid += 1
            try:
                if verify_standalone_receipt(path)["verified"]:
                    valid_ok += 1
            except Exception:  # noqa: BLE001 - counted as failure
                pass
        else:
            mutated += 1
            try:
                verify_standalone_receipt(path)
            except ReceiptError:
                mutated_rejected += 1
    return {
        "core_id": core_id,
        "n_valid": valid,
        "valid_verified": valid_ok,
        "n_mutated": mutated,
        "mutated_rejected": mutated_rejected,
        "ok": valid > 0 and valid_ok == valid and mutated > 0
              and mutated_rejected == mutated,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--output", default="artifacts/todo9/t9_28_declarative_json_expansion"
    )
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    source_program = ControlProgramManifest.from_file(SEALED_SOURCE_MANIFEST)
    source_integrity = source_program.verify_integrity(ROOT)
    existing_json_digest = core_spec_digest("json_query")
    existing_date_digest = core_spec_digest("date_arith")
    existing_unit_digest = core_spec_digest("unit_convert")
    existing_specs_digest = core_specs_digest(ALL_CORES)
    sealed_specs_digest = source_program.verifier.get("core_specs_sha256")
    spec = json_query_declarative_spec()
    validation = validate_declarative_spec(spec)
    spec_sha = declarative_spec_digest(spec)

    tagged, malformed = _standard_prompts()
    mismatches: list[dict[str, Any]] = []
    dual_mismatches: list[dict[str, Any]] = []
    py_solved_true = py_solved_false = dual_checked = 0
    for category, prompt in tagged:
        py = _call(EXTRA_SOLVERS["json_query"], prompt)
        dec = _call(execute_declarative_core, spec, prompt)
        if py.get("ok") and py["result"].get("solved"):
            py_solved_true += 1
            if _prompt_path(prompt) is not None:
                dual_checked += 1
                dual = dual_answer("json_query", prompt)
                if (not dual.get("solved")
                        or str(dual.get("answer", "")).strip()
                        != str(py["result"]["answer"]).strip()):
                    dual_mismatches.append({
                        "prompt": prompt, "primary": py["result"],
                        "dual": dual,
                    })
        elif py.get("ok"):
            py_solved_false += 1
        if py != dec:
            mismatches.append({
                "category": category, "prompt": prompt,
                "python": py, "declarative": dec,
            })

    valid_checked = valid_certified_both = 0
    mutation_checked = mutation_rejected_both = 0
    cert_mismatches: list[dict[str, Any]] = []
    cert_samples = 0
    for category, prompt in tagged:
        if cert_samples >= 600:
            break
        py_res = EXTRA_SOLVERS["json_query"](prompt)
        if not py_res.get("solved"):
            continue
        derivation = py_res["derivation"]
        expected = py_res["answer"]
        py_cert = certify_extra("json_query", prompt, derivation, expected)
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
            py_m = certify_extra("json_query", prompt, mutated, expected)
            dec_m = declarative_certify(spec, prompt, mutated, expected)
            if not py_m["certified"] and not dec_m["certified"]:
                mutation_rejected_both += 1
            if py_m != dec_m:
                cert_mismatches.append({
                    "kind": "mutation", "prompt": prompt,
                    "derivation": mutated, "python": py_m,
                    "declarative": dec_m,
                })

    golden = _golden_corpus_check("json_query")

    malicious = _malicious_specs(spec)
    rejected_validation = rejected_execution = 0
    malicious_details = []
    for name, bad_spec in malicious:
        v = validate_declarative_spec(bad_spec)
        if not v["valid"]:
            rejected_validation += 1
        try:
            execute_declarative_core(
                bad_spec, 'json_query path=a\njson: {"a": 1}'
            )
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

    real_eval, real_exec = builtins.eval, builtins.exec

    def _forbidden(*_args: Any, **_kwargs: Any) -> Any:
        raise AssertionError("interpreter called forbidden builtin")

    builtins.eval = _forbidden  # type: ignore[assignment]
    builtins.exec = _forbidden    # type: ignore[assignment]
    try:
        patched_result = execute_declarative_core(
            spec, 'json_query path=a\njson: {"a": 42}'
        )
        builtins_patched_ok = bool(
            patched_result.get("solved")
            and patched_result.get("answer") == "42"
        )
    finally:
        builtins.eval, builtins.exec = real_eval, real_exec  # type: ignore[assignment]

    injection_prompt = (
        'json_query path=__import__("os").system("echo pwn")\n'
        'json: {"a": 1}'
    )
    injection_py = _call(EXTRA_SOLVERS["json_query"], injection_prompt)
    injection_dec = _call(execute_declarative_core, spec, injection_prompt)
    injection_equivalent = injection_py == injection_dec
    injection_rejected = bool(
        injection_py.get("ok") and not injection_py["result"].get("solved")
    )

    good_entry = {"spec": spec, "spec_sha256": spec_sha}
    program = ControlProgramManifest.from_dict({
        **source_program.to_dict(),
        "program_id": "organforge-cpr-v10-declarative-json-expansion",
        "declarative_cores": {"json_query": good_entry},
        "evidence": {},
        "receipt_sha256": "0" * 64,
        "authorized_pipelines": {},
        "metadata": {
            "verdict": "PENDING",
            "scope": "declarative expansion (json_query)",
        },
        "host_fingerprints": source_program.host_fingerprints,
    })
    if program.selector_tokens != source_program.selector_tokens:
        program.selector_tokens = dict(source_program.selector_tokens)
    if program.verifier != source_program.verifier:
        program.verifier = copy.deepcopy(source_program.verifier)
    pre_integrity = program.verify_integrity(ROOT)
    program_digest = program.program_digest()

    tampered_entry = copy.deepcopy(good_entry)
    tampered_entry["spec"]["program"][1]["prefix"] = "payload:"
    tampered_entry["spec_sha256"] = declarative_spec_digest(
        tampered_entry["spec"]
    )
    tampered_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {"json_query": tampered_entry},
    })
    tampered_digest_changed = tampered_program.program_digest() != program_digest
    tampered_integrity_ok = tampered_program.verify_integrity(ROOT)["ok"]
    tamper_probe = 'json_query path=a\njson: {"a": 1}'
    tampered_semantic_mismatch = bool(
        execute_declarative_core(
            tampered_entry["spec"], tamper_probe
        ).get("answer")
        != EXTRA_SOLVERS["json_query"](tamper_probe).get("answer")
    )
    digest_tamper_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {
            "json_query": {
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

    host_fp = next(iter(program.host_fingerprints.values()), "")
    serve_items = [
        it for it in extra_items(20, 7, heldout=True)
        if it["core"] == "json_query"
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
                program=program, core_id="json_query", prompt=it["prompt"],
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
        "spec_valid_and_safe": bool(
            validation["valid"] and validation["safe"]
            and validation["no_eval_exec_import"]
        ),
        "zero_solver_mismatches": len(mismatches) == 0,
        "zero_dual_path_mismatches": (
            dual_checked > 0 and len(dual_mismatches) == 0
        ),
        "zero_certifier_mismatches": len(cert_mismatches) == 0,
        "valid_derivations_certified_by_both": (
            valid_checked > 0 and valid_certified_both == valid_checked
        ),
        "mutations_rejected_by_both": (
            mutation_checked > 0
            and mutation_rejected_both == mutation_checked
        ),
        "golden_corpus_json_receipts_verified": bool(golden["ok"]),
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
        "existing_json_query_digest_unchanged": (
            existing_json_digest == SEALED_JSON_QUERY_DIGEST
        ),
        "existing_date_arith_digest_unchanged": (
            existing_date_digest == SEALED_DATE_ARITH_DIGEST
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
            and len(serve_items) > 0
            and all(r["certified"] and r["offline_verified"]
                    and not r["wrong_certified"] for r in served_rows)
        ),
        "workspace_db_offline_verify": cli_ws_rc == 0,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-declarative-json-expansion-v1",
        "verdict": verdict,
        "core_id": "json_query",
        "spec_format": spec["format"],
        "spec_sha256": spec_sha,
        "spec_validation": validation,
        "existing_core_spec_sha256": existing_json_digest,
        "sealed_json_query_core_spec_sha256": SEALED_JSON_QUERY_DIGEST,
        "sealed_date_arith_core_spec_sha256": SEALED_DATE_ARITH_DIGEST,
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
            "dual_path_checked": dual_checked,
            "dual_path_skipped_missing_or_empty_path": (
                py_solved_true - dual_checked
            ),
            "dual_path_mismatches": len(dual_mismatches),
            "dual_path_mismatch_examples": dual_mismatches[:5],
        },
        "certification_equivalence": {
            "valid_cases_checked": valid_checked,
            "valid_certified_by_both": valid_certified_both,
            "mutation_cases_checked": mutation_checked,
            "mutations_rejected_by_both": mutation_rejected_both,
            "mismatches": len(cert_mismatches),
            "mismatch_examples": cert_mismatches[:5],
        },
        "golden_corpus": golden,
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
    sealed = seal_bundle(run_db, "declarative_json_expansion", report, verdict, {
        "solver_mismatches": len(mismatches),
        "dual_path_mismatches": len(dual_mismatches),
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
        "scope": "declarative expansion (json_query)",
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
        "golden_corpus": golden,
        "invariants": invariants,
        "final_integrity_ok": final_integrity["ok"],
        "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
