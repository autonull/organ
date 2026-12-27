#!/usr/bin/env python3
"""TODO10 W13 C4/R4i — new calendar/recurrence core via declarative DSL (CPU).

Admits a new exact core `calendar_arith` (weekday, month lengths, business
days, next/nth weekday, clamped month shift, bounded recurrence) with a
hand-written oracle, an independent pure-arithmetic dual path, and a JSON-only
declarative spec. Proves solver/certifier equivalence, freezes offline receipts,
rejects malicious specs, and binds the new core spec by digest without changing
any existing core digest or sealed manifest.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import copy
import datetime
import json
import random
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
from organforge.evidence.verify import verify_standalone_receipt
from organforge.grounding import declarative_core
from organforge.grounding.cpr import (
    CORE_SPECS, core_spec_digest, core_specs_digest, sha256_canonical,
    verify_delegation_receipt,
)
from organforge.grounding.declarative_core import (
    calendar_arith_declarative_spec, declarative_certify,
    declarative_spec_digest, execute_declarative_core,
    validate_declarative_spec,
)
from organforge.grounding.dual_core import dual_answer
from organforge.grounding.exact_calendar_core import (
    certify as certify_calendar, solve as solve_calendar,
)
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from tools.t10_common import ROOT, sha256_file, seal_bundle

SEALED_SOURCE_MANIFEST = (
    ROOT / "artifacts" / "todo9" / "t9_16_ops_cores"
    / "control_program_manifest.json"
)
SEALED_CORE_DIGESTS = {
    "z8_ledger": "be6e8db48f5b7b1977fb9a357f7189d2d291fe4b2aa824210bbb7fa434b19669",
    "z4_kv_arith": "f9bac03355419e43a375c9b4fed8b1c0ec08d07444bb07fcd9758f546bf0cf08",
    "ast_boolean": "930d8d4ab747a3425df2e5f2cd71fbacecd33155d8bd8e66941891d58d162ad8",
    "bbh_boolean": "cb6e97a5101c6860d52c7f73fe829b5d457141691297f1f8f6c09be9255a3985",
    "gsm8k_arith": "293593be8a02ec4862f1194fdd079827a23dfcd91f467ef0468cfaa76ac28627",
    "unit_convert": "25f57ddba45d5cd88752215a7a0ba58282aa4cf44d0a408efd66202623b25d5c",
    "date_arith": "03e4ef343c408a6fc6c2156e27e602af8e51f10e88907158157bce7a23e3a9d4",
    "json_query": "bc7c2d77ace477691c2ace4d3456e521f8e48a247397542dccc0cfc34af56d77",
    "py_ast_eval": "3e2b793c7d996d359d096b9d63677512d31d0c705cd0c61ff5a9233fa3d85bb1",
    "regex_extract": "e409e93dfb4917f1f0ebf7aa55e0ba14e7a77ee196af51f22a7a2c54e607d708",
    "sql_query": "a840bb6633719fc2602a98e9a983ea6e9080ee32e8b76cfa31c4bf5607320d6b",
    "cidr_arith": "74f2cf7a78d368e21221c24e19765999b26946f071e9d56edbd3edbcff0f738c",
}
SEALED_CORE_SPECS_DIGEST = (
    "f6e319c6c350ec4a3d1f4ae91fc8a0b873a7ac0d02e78bd7395e8ed9d2ccef81"
)
WEEKDAYS = [
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
    "Sunday",
]


def _run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def _call(fn, *args) -> dict[str, Any]:
    try:
        return {"ok": True, "result": fn(*args)}
    except Exception as exc:  # noqa: BLE001 - compare exception classes
        return {"ok": False, "exception": type(exc).__name__}


def _write_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps(data, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )


def _standard_prompts() -> tuple[list[tuple[str, str, str]], list[str]]:
    systematic = [
        "calendar_arith op=weekday date=2026-12-26",
        "calendar_arith op=weekday date=2024-02-29",
        "calendar_arith op=weekday date=2000-01-01",
        "calendar_arith op=weekday date=1970-01-01",
        "calendar_arith op=weekday date=2026-12-20",
        "calendar_arith op=month_days year=2024 month=2",
        "calendar_arith op=month_days year=2023 month=2",
        "calendar_arith op=month_days year=1900 month=2",
        "calendar_arith op=month_days year=2000 month=2",
        "calendar_arith op=month_days year=2026 month=12",
        "calendar_arith op=month_days year=2026 month=4",
        "calendar_arith op=add_business_days start=2026-12-24 days=3",
        "calendar_arith op=add_business_days start=2026-12-26 days=1",
        "calendar_arith op=add_business_days start=2026-12-28 days=-1",
        "calendar_arith op=add_business_days start=2026-12-26 days=0",
        "calendar_arith op=add_business_days start=2026-12-31 days=5",
        "calendar_arith op=next_weekday date=2026-12-26 weekday=Monday",
        "calendar_arith op=next_weekday date=2026-12-21 weekday=Monday",
        "calendar_arith op=next_weekday date=2026-12-26 weekday=Saturday",
        "calendar_arith op=next_weekday date=2026-12-31 weekday=Friday",
        "calendar_arith op=nth_weekday year=2026 month=12 weekday=Monday n=3",
        "calendar_arith op=nth_weekday year=2026 month=12 weekday=Friday n=1",
        "calendar_arith op=nth_weekday year=2024 month=2 weekday=Thursday n=5",
        "calendar_arith op=month_shift date=2026-01-31 months=1",
        "calendar_arith op=month_shift date=2024-02-29 months=12",
        "calendar_arith op=month_shift date=2026-03-31 months=-1",
        "calendar_arith op=month_shift date=2026-12-31 months=2",
        "calendar_arith op=month_shift date=2026-01-15 months=-13",
        "calendar_arith op=recurrence start=2026-01-31 rule=monthly count=3",
        "calendar_arith op=recurrence start=2026-12-26 rule=weekly interval=2 count=3",
        "calendar_arith op=recurrence start=2026-02-28 rule=yearly count=2",
        "calendar_arith op=recurrence start=2026-12-30 rule=daily interval=2 count=4",
        "calendar_arith op=recurrence start=2026-01-31 rule=monthly interval=2 count=4",
        "calendar_arith op=weekday z=1 date=2026-12-26 a=2",
    ]
    tagged: list[tuple[str, str, str]] = [
        ("systematic", "systematic", prompt) for prompt in systematic
    ]
    rng = random.Random(1313)
    base = datetime.date(2000, 1, 1)

    def rand_date() -> str:
        return (base + datetime.timedelta(days=rng.randint(0, 12000))).isoformat()

    generated: list[str] = []
    for _ in range(150):
        generated.append(f"calendar_arith op=weekday date={rand_date()}")
        year = rng.randint(1900, 2100)
        month = rng.randint(1, 12)
        generated.append(
            f"calendar_arith op=month_days year={year} month={month}"
        )
        generated.append(
            f"calendar_arith op=add_business_days start={rand_date()} "
            f"days={rng.randint(-80, 80)}"
        )
        generated.append(
            f"calendar_arith op=next_weekday date={rand_date()} "
            f"weekday={rng.choice(WEEKDAYS)}"
        )
        generated.append(
            f"calendar_arith op=nth_weekday year={rng.randint(1900, 2100)} "
            f"month={rng.randint(1, 12)} weekday={rng.choice(WEEKDAYS)} "
            f"n={rng.randint(1, 4)}"
        )
        generated.append(
            f"calendar_arith op=month_shift date={rand_date()} "
            f"months={rng.randint(-36, 36)}"
        )
        generated.append(
            f"calendar_arith op=recurrence start={rand_date()} "
            f"rule={rng.choice(['daily', 'weekly', 'monthly', 'yearly'])} "
            f"interval={rng.randint(1, 3)} count={rng.randint(1, 6)}"
        )
    for prompt in generated:
        tagged.append(("systematic", "generated", prompt))
    malformed = [
        "",
        "   ",
        "calendar_arith",
        "calendar_arith op=",
        "calendar_arith date=2026-12-26",
        "calendar_arith op=unknown date=2026-12-26",
        "calendar_arith op=weekday",
        "calendar_arith op=weekday date=bad",
        "calendar_arith op=weekday date=2026-02-30",
        "calendar_arith op=month_days year=2026",
        "calendar_arith op=month_days year=2026 month=13",
        "calendar_arith op=month_days year=0 month=1",
        "calendar_arith op=month_days year=bad month=1",
        "calendar_arith op=add_business_days start=2026-12-26",
        "calendar_arith op=add_business_days start=bad days=1",
        "calendar_arith op=add_business_days start=2026-12-26 days=100000",
        "calendar_arith op=next_weekday date=2026-12-26 weekday=Funday",
        "calendar_arith op=next_weekday date=bad weekday=Monday",
        "calendar_arith op=nth_weekday year=2026 month=12 weekday=Monday n=0",
        "calendar_arith op=nth_weekday year=2026 month=12 weekday=Monday n=6",
        "calendar_arith op=nth_weekday year=2026 month=12 weekday=Funday n=1",
        "calendar_arith op=month_shift date=2026-01-31 months=99999999",
        "calendar_arith op=month_shift date=bad months=1",
        "calendar_arith op=recurrence start=2026-01-01 rule=hourly count=3",
        "calendar_arith op=recurrence start=2026-01-01 rule=daily count=0",
        "calendar_arith op=recurrence start=2026-01-01 rule=daily count=101",
        "calendar_arith op=recurrence start=2026-01-01 rule=daily interval=0 count=2",
        "calendar_arith op=recurrence start=2026-01-01 rule=daily interval=1001 count=2",
        "calendar_arith op=recurrence start=2026-01-01 rule=daily",
        'calendar_arith op=weekday date=__import__("os")',
    ]
    for prompt in malformed:
        tagged.append(("systematic", "malformed", prompt))
    return tagged, malformed


def _mutations(derivation: str) -> list[tuple[str, str]]:
    lines = derivation.splitlines()
    out: list[tuple[str, str]] = []

    def replace_prefix(prefix: str, value: str) -> None:
        out.append((f"{prefix}_change", "\n".join(
            f"{prefix}: {value}" if ln.startswith(prefix + ":") else ln
            for ln in lines
        )))

    replace_prefix("answer", "MUTATED_ANSWER")
    replace_prefix("result", "MUTATED_RESULT")
    out.append(("drop_answer", "\n".join(
        ln for ln in lines if not ln.startswith("answer:")
    )))
    out.append(("drop_result", "\n".join(
        ln for ln in lines if not ln.startswith("result:")
    )))
    out.append(("drop_op", "\n".join(
        ln for ln in lines if not ln.startswith("op:")
    )))
    others = [ln for ln in lines if not ln.startswith(("op:", "result:", "answer:"))]
    if others:
        out.append(("field_change", "\n".join(
            "MUTATED_FIELD" if ln == others[0] else ln for ln in lines
        )))
    return out


def _malicious_specs(spec: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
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
    case["program"][1]["body"][0]["expr"] = [
        "in_table", "__builtins__", ["literal", "x"],
    ]
    cases.append(("unknown_table_reference", case))
    case = copy.deepcopy(spec)
    case["tables"]["ops"] = [1.0]
    cases.append(("unsupported_float_data", case))
    case = copy.deepcopy(spec)
    case["program"][1]["body"][3]["derivation_template"] = "{0.__class__}"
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
    case["format"] = "wrong-format"
    cases.append(("wrong_format", case))
    case = copy.deepcopy(spec)
    case["program"][1]["body"][0]["expr"] = ["date_weekday"]
    cases.append(("invalid_date_weekday_arity", case))
    case = copy.deepcopy(spec)
    case["program"][1]["body"][0]["expr"] = ["nth_weekday", ["literal", "x"]]
    cases.append(("invalid_nth_weekday_arity", case))
    case = copy.deepcopy(spec)
    case["program"][1]["body"][0]["expr"] = ["month_shift", ["literal", "x"]]
    cases.append(("invalid_month_shift_arity", case))
    case = copy.deepcopy(spec)
    case["program"][1]["body"][0]["expr"] = ["date_recurrence"]
    cases.append(("invalid_date_recurrence_arity", case))
    case = copy.deepcopy(spec)
    case["program"][1]["body"][2]["expr"] = [
        "sorted_kv_text", ["var", "fields"],
    ]
    cases.append(("invalid_sorted_kv_text_arity", case))
    case = copy.deepcopy(spec)
    case["program"][0]["extra"] = 1
    cases.append(("unexpected_statement_key", case))
    return cases


def _scan_forbidden_source() -> dict[str, Any]:
    source = Path(declarative_core.__file__).read_text(encoding="utf-8")
    tree = ast.parse(source)
    forbidden_calls = {"eval", "exec", "compile", "__import__"}
    call_hits: list[str] = []
    import_hits: list[str] = []
    forbidden_modules = {
        "os", "sys", "subprocess", "importlib", "builtins", "ctypes",
        "socket", "pathlib", "pickle", "marshal", "ast",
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


def _standalone_receipt(item: dict[str, Any], rec: dict[str, Any]) -> dict[str, Any]:
    payload = {
        "answer": rec["answer"],
        "capability_id": rec["capability_id"],
        "certified": rec["certified"],
        "core": rec["core"],
        "core_id": rec["core_id"],
        "core_spec_sha256": rec["core_spec_sha256"],
        "derivation": item["derivation"],
        "derivation_sha256": rec["derivation_sha256"],
        "expected": rec["expected"],
        "host_fingerprint": rec["host_fingerprint"],
        "manifest_sha256": rec["manifest_sha256"],
        "program_digest": rec["program_digest"],
        "prompt": item["prompt"],
        "reason": rec["reason"],
        "selector_token": rec["selector_token"],
    }
    payload["receipt_sha256"] = sha256_canonical(payload)
    return payload


def _rehash_receipt(receipt: dict[str, Any]) -> dict[str, Any]:
    payload = {
        k: v for k, v in receipt.items()
        if k not in ("receipt_sha256", "payload_sha256", "merkle")
    }
    out = dict(payload)
    out["receipt_sha256"] = sha256_canonical(payload)
    return out


def _freeze_receipts(
    out: Path, served: list[tuple[dict[str, Any], dict[str, Any]]]
) -> dict[str, Any]:
    receipts_dir = out / "receipts"
    if receipts_dir.exists():
        shutil.rmtree(receipts_dir)
    valid_dir = receipts_dir / "valid"
    mutated_dir = receipts_dir / "mutated"
    valid_entries: list[Path] = []
    for index, (it, rec) in enumerate(served[:4]):
        path = valid_dir / f"receipt_{index:02d}_calendar_arith.json"
        _write_json(path, _standalone_receipt(it, rec))
        valid_entries.append(path)
    valid_ok = 0
    for path in valid_entries:
        try:
            if verify_standalone_receipt(path)["verified"]:
                valid_ok += 1
        except Exception:  # noqa: BLE001
            pass
    mutation_names: list[str] = []
    mutation_rejected = 0
    mutation_total = 0
    for base_index in (0, len(valid_entries) - 1):
        if base_index < 0 or base_index >= len(valid_entries):
            continue
        base = json.loads(valid_entries[base_index].read_text(encoding="utf-8"))

        def add(name: str, mutate, *, rehash: bool = False) -> None:
            nonlocal mutation_rejected, mutation_total
            bad = copy.deepcopy(base)
            mutate(bad)
            if rehash:
                bad = _rehash_receipt(bad)
            path = mutated_dir / f"receipt_{base_index:02d}__{name}.json"
            _write_json(path, bad)
            mutation_names.append(f"{base_index}:{name}")
            mutation_total += 1
            try:
                verify_standalone_receipt(path)
            except ReceiptError:
                mutation_rejected += 1

        add("expected_change", lambda d: d.update({"expected": "999999"}))
        add("answer_change", lambda d: d.update({"answer": "999999"}))
        add("derivation_hash", lambda d: d.update(
            {"derivation_sha256": "0" * 64}))
        add("core_spec_hash", lambda d: d.update(
            {"core_spec_sha256": "1" * 64}))
        add("host_fingerprint", lambda d: d.update(
            {"host_fingerprint": "tampered-host"}))
        add(
            "expected_answer_rehashed",
            lambda d: d.update({"expected": "999999", "answer": "999999"}),
            rehash=True,
        )
        add(
            "derivation_rehashed",
            lambda d: d.update({"derivation": "tampered derivation"}),
            rehash=True,
        )
    return {
        "n_valid": len(valid_entries),
        "valid_verified": valid_ok,
        "n_mutated": mutation_total,
        "mutated_rejected": mutation_rejected,
        "mutations": mutation_names,
        "ok": (
            len(valid_entries) >= 2
            and valid_ok == len(valid_entries)
            and mutation_total > 0
            and mutation_rejected == mutation_total
        ),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--output", default="artifacts/todo9/t9_35_declarative_calendar_core"
    )
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    source_program = ControlProgramManifest.from_file(SEALED_SOURCE_MANIFEST)
    source_integrity = source_program.verify_integrity(ROOT)
    existing_specs_digest = core_specs_digest(list(CORE_SPECS))
    spec = calendar_arith_declarative_spec()
    validation = validate_declarative_spec(spec)
    spec_sha = declarative_spec_digest(spec)
    new_core_digest = core_spec_digest("calendar_arith")

    tagged, malformed = _standard_prompts()
    mismatches: list[dict[str, Any]] = []
    dual_mismatches: list[dict[str, Any]] = []
    py_solved_true = py_solved_false = dual_checked = 0
    for category, subcategory, prompt in tagged:
        py = _call(solve_calendar, prompt)
        dec = _call(execute_declarative_core, spec, prompt)
        if py.get("ok") and py["result"].get("solved"):
            py_solved_true += 1
            dual_checked += 1
            dual = dual_answer("calendar_arith", prompt)
            if (not dual.get("solved")
                    or str(dual.get("answer", "")).strip()
                    != str(py["result"]["answer"]).strip()):
                dual_mismatches.append({
                    "prompt": prompt, "primary": py["result"], "dual": dual,
                })
        elif py.get("ok"):
            py_solved_false += 1
        if py != dec:
            mismatches.append({
                "category": subcategory, "prompt": prompt,
                "python": py, "declarative": dec,
            })

    valid_checked = valid_certified_both = 0
    mutation_checked = mutation_rejected_both = 0
    cert_mismatches: list[dict[str, Any]] = []
    cert_samples = 0
    for category, subcategory, prompt in tagged:
        if cert_samples >= 600:
            break
        py_res = solve_calendar(prompt)
        if not py_res.get("solved"):
            continue
        derivation = py_res["derivation"]
        expected = py_res["answer"]
        py_cert = certify_calendar(prompt, derivation, expected)
        dec_cert = declarative_certify(spec, prompt, derivation, expected)
        cert_samples += 1
        valid_checked += 1
        if py_cert["certified"] and dec_cert["certified"]:
            valid_certified_both += 1
        if bool(py_cert["certified"]) != bool(dec_cert["certified"]):
            cert_mismatches.append({
                "kind": "valid", "prompt": prompt,
                "python": py_cert, "declarative": dec_cert,
            })
        for name, mutated in _mutations(derivation):
            mutation_checked += 1
            py_m = certify_calendar(prompt, mutated, expected)
            dec_m = declarative_certify(spec, prompt, mutated, expected)
            if not py_m["certified"] and not dec_m["certified"]:
                mutation_rejected_both += 1
            if bool(py_m["certified"]) != bool(dec_m["certified"]):
                cert_mismatches.append({
                    "kind": "mutation", "name": name, "prompt": prompt,
                    "derivation": mutated, "python": py_m,
                    "declarative": dec_m,
                })

    malicious = _malicious_specs(spec)
    rejected_validation = rejected_execution = 0
    malicious_details = []
    probe_prompt = "calendar_arith op=weekday date=2026-12-26"
    for name, bad_spec in malicious:
        v = validate_declarative_spec(bad_spec)
        if not v["valid"]:
            rejected_validation += 1
        try:
            execute_declarative_core(bad_spec, probe_prompt)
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
        patched = execute_declarative_core(spec, probe_prompt)
        builtins_patched_ok = bool(
            patched.get("solved") and patched.get("answer") == "Saturday"
        )
    finally:
        builtins.eval, builtins.exec = real_eval, real_exec  # type: ignore[assignment]

    injection_prompt = 'calendar_arith op=weekday date=__import__("os")'
    injection_py = _call(solve_calendar, injection_prompt)
    injection_dec = _call(execute_declarative_core, spec, injection_prompt)
    injection_equivalent = injection_py == injection_dec
    injection_rejected = bool(
        injection_py.get("ok") and not injection_py["result"].get("solved")
    )

    good_entry = {"spec": spec, "spec_sha256": spec_sha}
    core_refs = list(source_program.core_refs)
    if "calendar_arith" not in core_refs:
        core_refs.append("calendar_arith")
    selector_tokens = dict(source_program.selector_tokens)
    selector_tokens[CORE_SPECS["calendar_arith"]["selector"]] = "calendar_arith"
    verifier = {
        **copy.deepcopy(source_program.verifier),
        "selector_tokens": selector_tokens,
        "core_specs_sha256": core_specs_digest(core_refs),
    }
    program = ControlProgramManifest.from_dict({
        **source_program.to_dict(),
        "program_id": "organforge-cpr-v10-declarative-calendar-core",
        "core_refs": core_refs,
        "selector_tokens": selector_tokens,
        "verifier": verifier,
        "declarative_cores": {"calendar_arith": good_entry},
        "authorized_pipelines": {},
        "evidence": {},
        "receipt_sha256": "0" * 64,
        "metadata": {
            "verdict": "PENDING",
            "scope": "new declarative calendar/recurrence core",
        },
        "host_fingerprints": source_program.host_fingerprints,
    })
    pre_integrity = program.verify_integrity(ROOT)
    program_digest = program.program_digest()

    tampered_entry = copy.deepcopy(good_entry)
    tampered_entry["spec"]["program"][1]["body"][0]["expr"] = [
        "literal", "weekday"
    ]
    tampered_entry["spec_sha256"] = declarative_spec_digest(
        tampered_entry["spec"]
    )
    tampered_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {"calendar_arith": tampered_entry},
    })
    tampered_digest_changed = tampered_program.program_digest() != program_digest
    tampered_integrity_ok = tampered_program.verify_integrity(ROOT)["ok"]
    tamper_probe = "calendar_arith op=month_days year=2024 month=2"
    tampered_semantic_mismatch = bool(
        execute_declarative_core(
            tampered_entry["spec"], tamper_probe
        ).get("answer") != solve_calendar(tamper_probe).get("answer")
    )
    digest_tamper_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {
            "calendar_arith": {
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
    serve_prompts = [
        "calendar_arith op=weekday date=2026-12-26",
        "calendar_arith op=month_days year=2024 month=2",
        "calendar_arith op=add_business_days start=2026-12-24 days=3",
        "calendar_arith op=recurrence start=2026-01-31 rule=monthly count=3",
        "calendar_arith op=next_weekday date=2026-12-26 weekday=Monday",
        "calendar_arith op=nth_weekday year=2026 month=12 weekday=Monday n=3",
        "calendar_arith op=month_shift date=2026-01-31 months=1",
        "calendar_arith op=weekday date=2024-02-29",
        "calendar_arith op=month_days year=2026 month=12",
        "calendar_arith op=add_business_days start=2026-12-26 days=-1",
        "calendar_arith op=recurrence start=2026-12-26 rule=weekly interval=2 count=3",
        "calendar_arith op=month_shift date=2024-02-29 months=12",
        "calendar_arith op=weekday date=2000-01-01",
        "calendar_arith op=month_days year=2023 month=2",
        "calendar_arith op=add_business_days start=2026-12-26 days=0",
        "calendar_arith op=next_weekday date=2026-12-21 weekday=Monday",
        "calendar_arith op=nth_weekday year=2024 month=2 weekday=Thursday n=5",
        "calendar_arith op=month_shift date=2026-03-31 months=-1",
        "calendar_arith op=recurrence start=2026-02-28 rule=yearly count=2",
        "calendar_arith op=add_business_days start=2026-12-31 days=5",
    ]
    serve_items = []
    for prompt in serve_prompts:
        res = solve_calendar(prompt)
        serve_items.append({
            "core": "calendar_arith", "prompt": prompt,
            "derivation": res["derivation"], "gold_answer": res["answer"],
        })
    ws_dir = out / "workspace"
    if ws_dir.exists():
        shutil.rmtree(ws_dir)
    ws_dir.mkdir(parents=True, exist_ok=True)
    served_rows = []
    served_records: list[tuple[dict[str, Any], dict[str, Any]]] = []
    with Workspace(ws_dir) as workspace:
        svc = WorkbenchService(workspace=workspace)
        for it in serve_items:
            rec = svc.serve_certified(
                program=program, core_id="calendar_arith", prompt=it["prompt"],
                derivation=it["derivation"], expected=it["gold_answer"],
                host_fingerprint=host_fp,
            )
            offline = verify_delegation_receipt(
                rec, prompt=it["prompt"], derivation=it["derivation"],
                expected=it["gold_answer"], program_digest=program_digest,
                host_fingerprint=host_fp,
            )
            served_records.append((it, rec))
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
    cli_ws_rc, _ = _run(["organforge", "verify", str(workspace_db)])
    golden = _freeze_receipts(out, served_records)
    cli_receipt_rcs = []
    for path in sorted((out / "receipts" / "valid").glob("*.json")):
        rc, _ = _run(["organforge", "verify", str(path)])
        cli_receipt_rcs.append(rc == 0)

    invariants = {
        "spec_valid_and_safe": bool(
            validation["valid"] and validation["safe"]
            and validation["no_eval_exec_import"]
        ),
        "new_core_registered_with_unique_selector": bool(
            CORE_SPECS["calendar_arith"]["selector"] == "S"
            and len({s["selector"] for s in CORE_SPECS.values()}) == len(CORE_SPECS)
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
        "golden_corpus_calendar_receipts_frozen_verified": bool(golden["ok"]),
        "golden_corpus_cli_verify": (
            len(cli_receipt_rcs) >= 4 and all(cli_receipt_rcs)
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
        "existing_all_core_spec_digests_unchanged": all(
            core_spec_digest(cid) == digest
            for cid, digest in SEALED_CORE_DIGESTS.items()
        ),
        "existing_core_specs_digest_unchanged": (
            core_specs_digest(list(SEALED_CORE_DIGESTS))
            == SEALED_CORE_SPECS_DIGEST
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
        "format": "organforge-t10-declarative-calendar-core-v1",
        "verdict": verdict,
        "core_id": "calendar_arith",
        "new_core": True,
        "selector_token": CORE_SPECS["calendar_arith"]["selector"],
        "core_spec_sha256": new_core_digest,
        "spec_format": spec["format"],
        "spec_sha256": spec_sha,
        "spec_validation": validation,
        "existing_core_specs_sha256": existing_specs_digest,
        "sealed_existing_core_specs_sha256": SEALED_CORE_SPECS_DIGEST,
        "source_manifest": str(SEALED_SOURCE_MANIFEST.relative_to(ROOT)),
        "source_manifest_integrity": source_integrity,
        "equivalence": {
            "n_prompts": len(tagged),
            "prompt_categories": {
                "systematic": sum(1 for c, s, _ in tagged
                                  if c == "systematic" and s == "systematic"),
                "generated": sum(1 for c, s, _ in tagged
                                 if c == "systematic" and s == "generated"),
                "malformed": sum(1 for c, s, _ in tagged
                                 if c == "systematic" and s == "malformed"),
            },
            "python_solved_true": py_solved_true,
            "python_solved_false": py_solved_false,
            "mismatches": len(mismatches),
            "mismatch_examples": mismatches[:5],
            "malformed_prompts_checked": len(malformed),
            "dual_path_checked": dual_checked,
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
            "core_refs": core_refs,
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
    sealed = seal_bundle(run_db, "declarative_calendar_core", report, verdict, {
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
        "scope": "new declarative calendar/recurrence core",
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
        "core_spec_sha256": new_core_digest,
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
