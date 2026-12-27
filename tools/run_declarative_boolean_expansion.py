#!/usr/bin/env python3
"""TODO10 W12 R4h — declarative boolean curriculum expansion (CPU-only).

Expresses existing `ast_boolean` and `bbh_boolean` exact cores in the JSON-only
safe DSL with a safe boolean tokenizer plus two independent evaluators
(recursive descent and shunting-yard), generic line selection, and no Python
`ast` import or eval/exec/compile. Proves solver/certifier equivalence against
the hand-written incumbents and dual path, freezes offline receipts for both
cores, rejects malicious specs, and binds both specs by digest into a manifest
without changing any existing core digest or sealed manifest.
"""
from __future__ import annotations

import argparse
import ast
import builtins
import copy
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
    CORE_SPECS, certify_core, core_spec_digest, core_specs_digest,
    sha256_canonical, verify_delegation_receipt,
)
from organforge.grounding.declarative_core import (
    ast_boolean_declarative_spec, bbh_boolean_declarative_spec,
    declarative_certify, declarative_spec_digest, execute_declarative_core,
    validate_declarative_spec,
)
from organforge.grounding.dual_core import dual_answer
from organforge.grounding.exact_core_solver import solve_boolean_expression
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from tools.t10_common import ROOT, sha256_file, seal_bundle

SEALED_SOURCE_MANIFEST = (
    ROOT / "artifacts" / "todo9" / "t9_16_ops_cores"
    / "control_program_manifest.json"
)
SEALED_AST_BOOLEAN_DIGEST = (
    "930d8d4ab747a3425df2e5f2cd71fbacecd33155d8bd8e66941891d58d162ad8"
)
SEALED_BBH_BOOLEAN_DIGEST = (
    "cb6e97a5101c6860d52c7f73fe829b5d457141691297f1f8f6c09be9255a3985"
)
SEALED_CORE_DIGESTS = {
    "z8_ledger": "be6e8db48f5b7b1977fb9a357f7189d2d291fe4b2aa824210bbb7fa434b19669",
    "z4_kv_arith": "f9bac03355419e43a375c9b4fed8b1c0ec08d07444bb07fcd9758f546bf0cf08",
    "ast_boolean": SEALED_AST_BOOLEAN_DIGEST,
    "bbh_boolean": SEALED_BBH_BOOLEAN_DIGEST,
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


def _extract_ast_line(prompt: str) -> str:
    return next(
        (ln.strip() for ln in prompt.splitlines()
         if re.search(r"\b(True|False)\b", ln)
         and re.search(r"\b(and|or|not)\b", ln)
         and not ln.strip().lower().startswith("end with")),
        "",
    )


def _py_solve(core_id: str, prompt: str) -> dict[str, Any]:
    if core_id == "ast_boolean":
        res = solve_boolean_expression(f"Evaluate:\n{_extract_ast_line(prompt)}")
    else:
        res = solve_boolean_expression(prompt)
    if res["solved"]:
        return {
            "solved": True,
            "answer": res["answer"],
            "derivation": res["derivation"],
        }
    return {"solved": False, "reason": res["reason"]}


def _gen_expr(rng: random.Random, depth: int) -> str:
    if depth <= 1:
        left = rng.choice(["True", "False"])
        right = rng.choice(["True", "False"])
        op = rng.choice(["and", "or"])
        return f"({left} {op} {right})"
    kind = rng.randrange(3)
    if kind == 0:
        return f"not ({ _gen_expr(rng, depth - 1)})"
    if kind == 1:
        return f"({_gen_expr(rng, depth - 1)} and {_gen_expr(rng, depth - 1)})"
    return f"({_gen_expr(rng, depth - 1)} or {_gen_expr(rng, depth - 1)})"


def _standard_prompts() -> tuple[list[tuple[str, str, str]], dict[str, list[str]]]:
    curriculum = json.loads(
        (ROOT / "artifacts/todo9/t9_1_curriculum/ast_boolean.json").read_text(
            encoding="utf-8"
        )
    )
    systematic_ast = [
        "Evaluate the boolean expression step by step.\nTrue and False\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\nTrue or False\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\nnot True\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\nnot not False\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\n"
        "True or False and False\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\n"
        "(True or False) and False\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\n"
        "not (True and False) or False\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\n"
        "False and not (True or False)\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\n"
        "not not not False or True\n"
        "End with 'answer: True' or 'answer: False'.",
        "Evaluate the boolean expression step by step.\n"
        "(((True or False) and True) or not False)\n"
        "End with 'answer: True' or 'answer: False'.",
    ]
    systematic_ast.extend(item["prompt"] for item in curriculum["dev"])
    systematic_bbh = [f"{_extract_ast_line(p)} is" for p in systematic_ast[:34]]
    systematic_bbh.extend([
        "True and False or True is",
        "not True or True is",
        "not (True or False) and True is",
        "False and False or not True is",
        "not not not False or True is",
        "(True and False) or (True or False) is",
        "True or False and False is",
        "not (True and False) or False is",
        "False or not False or not not True is",
        "True and (False or not False) is",
    ])
    tagged: list[tuple[str, str, str]] = []
    for prompt in systematic_ast:
        tagged.append(("ast_boolean", "systematic", prompt))
    for prompt in systematic_bbh:
        tagged.append(("bbh_boolean", "systematic", prompt))
    rng = random.Random(1012)
    for _ in range(500):
        expr = _gen_expr(rng, rng.randint(2, 4))
        tagged.append((
            "ast_boolean", "generated",
            "Evaluate the boolean expression step by step.\n"
            f"{expr}\nEnd with 'answer: True' or 'answer: False'.",
        ))
        tagged.append(("bbh_boolean", "generated", f"{expr} is"))
    malformed = {
        "ast_boolean": [
            "",
            "   ",
            "Evaluate the boolean expression step by step.\n"
            "End with 'answer: True' or 'answer: False'.",
            "Evaluate the boolean expression step by step.\nTrue\n"
            "End with 'answer: True' or 'answer: False'.",
            "Evaluate the boolean expression step by step.\nTrue and\n"
            "End with 'answer: True' or 'answer: False'.",
            "Evaluate the boolean expression step by step.\nnot\n"
            "End with 'answer: True' or 'answer: False'.",
            "Evaluate the boolean expression step by step.\nTrue xor False\n"
            "End with 'answer: True' or 'answer: False'.",
            "Evaluate the boolean expression step by step.\nanswer: True and False\n"
            "End with 'answer: True' or 'answer: False'.",
            "Evaluate the boolean expression step by step.\nTrueandFalse\n"
            "End with 'answer: True' or 'answer: False'.",
            "Evaluate the boolean expression step by step.\n(True and False\n"
            "End with 'answer: True' or 'answer: False'.",
            "Evaluate the boolean expression step by step.\nTrue and False)\n"
            "End with 'answer: True' or 'answer: False'.",
            "Evaluate the boolean expression step by step.\n"
            "__import__('os').system('echo pwn') and True\n"
            "End with 'answer: True' or 'answer: False'.",
            "End with 'answer: True' or 'answer: False'.",
            "False or not False is",
        ],
        "bbh_boolean": [
            "",
            "   ",
            "True and is",
            "not is",
            "False or not False is",
            "answer: True and False",
            "__import__('os') and True is",
            "True and",
            "not",
            "False or is",
            "True and False or",
            "((True and False) is",
            "True and False ) is",
            "End with 'answer: True' or 'answer: False'.",
            "True or maybe is",
            "True AND False is",
            "TrueandFalse is",
            "True or False is\nanswer: True",
        ],
    }
    for core_id, prompts in malformed.items():
        for prompt in prompts:
            tagged.append((core_id, "malformed", prompt))
    return tagged, malformed


def _mutations(core_id: str, derivation: str, expected: str) -> list[tuple[str, str]]:
    lines = derivation.splitlines()

    def replace_line(prefix: str, replacement: str) -> str:
        return "\n".join(
            replacement if ln.startswith(prefix + ":") else ln for ln in lines
        )

    def drop_line(prefix: str) -> str:
        return "\n".join(ln for ln in lines if not ln.startswith(prefix + ":"))

    flipped = "False" if expected == "True" else "True"
    out = [
        ("answer_flip", replace_line("answer", f"answer: {flipped}")),
        ("answer_lowercase", replace_line(
            "answer", f"answer: {expected.lower()}"
        )),
        ("expr_invalid", replace_line("expr", "expr: True and")),
        ("missing_answer", drop_line("answer")),
        ("missing_expr", drop_line("expr")),
    ]
    if core_id == "ast_boolean":
        expr = next(
            (ln.split("expr:", 1)[1].strip() for ln in lines
             if ln.startswith("expr:")), "True"
        )
        out.append(("expr_negated", replace_line(
            "expr", f"expr: not ({expr})"
        )))
    else:
        out.append(("expr_changed", replace_line("expr", "expr: not (False)")))
        out.append(("missing_ast_eval", drop_line("ast_eval")))
        out.append(("missing_independent_eval", drop_line("independent_eval")))
    return out


def _malicious_specs(spec: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    cases: list[tuple[str, dict[str, Any]]] = []
    case = copy.deepcopy(spec)
    case["program"][0]["op"] = "exec"
    cases.append(("unknown_statement_exec", case))
    case = copy.deepcopy(spec)
    case["program"][4]["expr"] = ["eval", ["literal", "1+1"]]
    cases.append(("unknown_expression_eval", case))
    case = copy.deepcopy(spec)
    case["eval"] = "__import__('os').system('echo pwn')"
    cases.append(("extra_top_level_eval_key", case))
    case = copy.deepcopy(spec)
    case["program"][4]["expr"] = [
        "in_table", "__builtins__", ["literal", "x"],
    ]
    cases.append(("unknown_table_reference", case))
    case = copy.deepcopy(spec)
    case["tables"]["constants"] = {"evaluate_prefix": 1.5}
    cases.append(("unsupported_float_data", case))
    case = copy.deepcopy(spec)
    case["program"][7]["derivation_template"] = "{0.__class__}"
    cases.append(("template_attribute_traversal", case))
    case = copy.deepcopy(spec)
    expr: Any = ["literal", "x"]
    for _ in range(40):
        expr = ["lower", expr]
    case["program"][4]["expr"] = expr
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
    case["program"][4]["expr"] = ["safe_bool"]
    cases.append(("invalid_safe_bool_arity", case))
    case = copy.deepcopy(spec)
    case["program"][1]["patterns"] = ["("]
    cases.append(("invalid_find_line_pattern", case))
    case = copy.deepcopy(spec)
    case["program"][1]["direction"] = "middle"
    cases.append(("invalid_find_line_direction", case))
    case = copy.deepcopy(spec)
    case["program"][1]["exclude_prefixes"] = "answer"
    cases.append(("invalid_find_line_excludes", case))
    case = copy.deepcopy(spec)
    case["program"][1]["var"] = "__bad"
    cases.append(("invalid_find_line_var", case))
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
    valid_entries: list[tuple[str, Path]] = []
    per_core = {"ast_boolean": 0, "bbh_boolean": 0}
    for it, rec in served:
        core_id = rec["core_id"]
        if per_core.get(core_id, 0) >= 2:
            continue
        index = len(valid_entries)
        path = valid_dir / f"receipt_{index:02d}_{core_id}.json"
        _write_json(path, _standalone_receipt(it, rec))
        valid_entries.append((core_id, path))
        per_core[core_id] += 1
    valid_ok = 0
    for _, path in valid_entries:
        try:
            if verify_standalone_receipt(path)["verified"]:
                valid_ok += 1
        except Exception:  # noqa: BLE001 - counted as failure
            pass
    mutation_names: list[str] = []
    mutation_rejected = 0
    mutation_total = 0
    bases = {}
    for core_id, path in valid_entries:
        bases.setdefault(core_id, path)
    for core_id, base_path in bases.items():
        base = json.loads(base_path.read_text(encoding="utf-8"))

        def add(name: str, mutate, *, rehash: bool = False) -> None:
            nonlocal mutation_rejected, mutation_total
            bad = copy.deepcopy(base)
            mutate(bad)
            if rehash:
                bad = _rehash_receipt(bad)
            path = mutated_dir / f"receipt_00_{core_id}__{name}.json"
            _write_json(path, bad)
            mutation_names.append(f"{core_id}:{name}")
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
            len(valid_entries) >= 4
            and valid_ok == len(valid_entries)
            and mutation_total > 0
            and mutation_rejected == mutation_total
        ),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--output", default="artifacts/todo9/t9_34_declarative_boolean_expansion"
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
    sealed_specs_digest = source_program.verifier.get("core_specs_sha256")
    specs = {
        "ast_boolean": ast_boolean_declarative_spec(),
        "bbh_boolean": bbh_boolean_declarative_spec(),
    }
    validations = {
        cid: validate_declarative_spec(spec) for cid, spec in specs.items()
    }
    spec_shas = {
        cid: declarative_spec_digest(spec) for cid, spec in specs.items()
    }

    tagged, malformed = _standard_prompts()
    mismatches: list[dict[str, Any]] = []
    dual_mismatches: list[dict[str, Any]] = []
    per_core: dict[str, dict[str, Any]] = {}
    dual_checked = 0
    for core_id in specs:
        core_tagged = [p for c, cat, p in tagged if c == core_id]
        solved_true = solved_false = 0
        for category, prompt, _ in [
            (cat, p, c) for c, cat, p in tagged if c == core_id
        ]:
            py = _call(_py_solve, core_id, prompt)
            dec = _call(execute_declarative_core, specs[core_id], prompt)
            if py.get("ok") and py["result"].get("solved"):
                solved_true += 1
                dual_checked += 1
                dual = dual_answer(core_id, prompt)
                if (not dual.get("solved")
                        or str(dual.get("answer", "")).strip()
                        != str(py["result"]["answer"]).strip()):
                    dual_mismatches.append({
                        "core_id": core_id, "prompt": prompt,
                        "primary": py["result"], "dual": dual,
                    })
            elif py.get("ok"):
                solved_false += 1
            if py != dec:
                mismatches.append({
                    "core_id": core_id, "category": category,
                    "prompt": prompt, "python": py, "declarative": dec,
                })
        per_core[core_id] = {
            "n_prompts": len(core_tagged),
            "prompt_categories": {
                cat: sum(1 for c, k, _ in tagged if c == core_id and k == cat)
                for cat in ("systematic", "generated", "malformed")
            },
            "python_solved_true": solved_true,
            "python_solved_false": solved_false,
            "mismatches": sum(1 for m in mismatches if m["core_id"] == core_id),
            "dual_path_checked": solved_true,
        }

    valid_checked = valid_certified_both = 0
    mutation_checked = mutation_rejected_both = 0
    cert_mismatches: list[dict[str, Any]] = []
    cert_samples = 0
    samples_by_core = {cid: 0 for cid in specs}
    for core_id, category, prompt in tagged:
        if cert_samples >= 600:
            break
        if samples_by_core[core_id] >= 300:
            continue
        py_res = _py_solve(core_id, prompt)
        if not py_res.get("solved"):
            continue
        samples_by_core[core_id] += 1
        derivation = py_res["derivation"]
        expected = py_res["answer"]
        py_cert = certify_core(core_id, prompt, derivation, expected)
        dec_cert = declarative_certify(
            specs[core_id], prompt, derivation, expected
        )
        cert_samples += 1
        valid_checked += 1
        if py_cert["certified"] and dec_cert["certified"]:
            valid_certified_both += 1
        if bool(py_cert["certified"]) != bool(dec_cert["certified"]):
            cert_mismatches.append({
                "kind": "valid", "core_id": core_id, "prompt": prompt,
                "python": py_cert, "declarative": dec_cert,
            })
        for name, mutated in _mutations(core_id, derivation, expected):
            mutation_checked += 1
            py_m = certify_core(core_id, prompt, mutated, expected)
            dec_m = declarative_certify(specs[core_id], prompt, mutated, expected)
            if not py_m["certified"] and not dec_m["certified"]:
                mutation_rejected_both += 1
            if bool(py_m["certified"]) != bool(dec_m["certified"]):
                cert_mismatches.append({
                    "kind": "mutation", "name": name, "core_id": core_id,
                    "prompt": prompt, "derivation": mutated,
                    "python": py_m, "declarative": dec_m,
                })

    golden_valid = sorted(
        (ROOT / "artifacts/todo9/t9_14_golden_receipts/corpus/valid").glob(
            "*ast_boolean*.json"
        )
    ) + sorted(
        (ROOT / "artifacts/todo9/t9_14_golden_receipts/corpus/valid").glob(
            "*bbh_boolean*.json"
        )
    )
    golden_mutated = sorted(
        (ROOT / "artifacts/todo9/t9_14_golden_receipts/corpus/mutated").glob(
            "*ast_boolean*.json"
        )
    ) + sorted(
        (ROOT / "artifacts/todo9/t9_14_golden_receipts/corpus/mutated").glob(
            "*bbh_boolean*.json"
        )
    )
    golden_valid_ok = 0
    for path in golden_valid:
        try:
            if verify_standalone_receipt(path)["verified"]:
                golden_valid_ok += 1
        except Exception:  # noqa: BLE001
            pass
    golden_mutated_rejected = 0
    for path in golden_mutated:
        try:
            verify_standalone_receipt(path)
        except Exception:  # noqa: BLE001
            golden_mutated_rejected += 1

    malicious: list[tuple[str, str, dict[str, Any]]] = []
    for core_id, spec in specs.items():
        for name, bad_spec in _malicious_specs(spec):
            malicious.append((core_id, name, bad_spec))
    rejected_validation = rejected_execution = 0
    malicious_details = []
    probe_prompts = {
        "ast_boolean": (
            "Evaluate the boolean expression step by step.\nTrue and False\n"
            "End with 'answer: True' or 'answer: False'."
        ),
        "bbh_boolean": "True and False is",
    }
    for core_id, name, bad_spec in malicious:
        v = validate_declarative_spec(bad_spec)
        if not v["valid"]:
            rejected_validation += 1
        try:
            execute_declarative_core(bad_spec, probe_prompts[core_id])
            exec_rejected = False
        except ValueError:
            exec_rejected = True
            rejected_execution += 1
        malicious_details.append({
            "core_id": core_id, "name": name,
            "validator_rejected": not v["valid"],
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
        patched_answers = {
            core_id: execute_declarative_core(spec, probe_prompts[core_id])
            for core_id, spec in specs.items()
        }
        builtins_patched_ok = bool(
            patched_answers["ast_boolean"].get("solved")
            and patched_answers["ast_boolean"].get("answer") == "False"
            and patched_answers["bbh_boolean"].get("solved")
            and patched_answers["bbh_boolean"].get("answer") == "False"
        )
    finally:
        builtins.eval, builtins.exec = real_eval, real_exec  # type: ignore[assignment]

    injection_prompts = {
        "ast_boolean": (
            "Evaluate the boolean expression step by step.\n"
            "__import__('os').system('echo pwn') and True\n"
            "End with 'answer: True' or 'answer: False'."
        ),
        "bbh_boolean": "__import__('os').system('echo pwn') and True is",
    }
    injection_equivalent = True
    injection_rejected = True
    for core_id, prompt in injection_prompts.items():
        py = _call(_py_solve, core_id, prompt)
        dec = _call(execute_declarative_core, specs[core_id], prompt)
        injection_equivalent = injection_equivalent and py == dec
        injection_rejected = injection_rejected and bool(
            py.get("ok") and not py["result"].get("solved")
        )

    good_entries = {
        cid: {"spec": spec, "spec_sha256": spec_shas[cid]}
        for cid, spec in specs.items()
    }
    program = ControlProgramManifest.from_dict({
        **source_program.to_dict(),
        "program_id": "organforge-cpr-v10-declarative-boolean-expansion",
        "declarative_cores": good_entries,
        "evidence": {},
        "receipt_sha256": "0" * 64,
        "authorized_pipelines": {},
        "metadata": {
            "verdict": "PENDING",
            "scope": "declarative expansion (ast_boolean, bbh_boolean)",
        },
        "host_fingerprints": source_program.host_fingerprints,
    })
    if program.selector_tokens != source_program.selector_tokens:
        program.selector_tokens = dict(source_program.selector_tokens)
    if program.verifier != source_program.verifier:
        program.verifier = copy.deepcopy(source_program.verifier)
    pre_integrity = program.verify_integrity(ROOT)
    program_digest = program.program_digest()

    tampered_entry = copy.deepcopy(good_entries["ast_boolean"])
    tampered_entry["spec"]["program"][6]["expr"] = ["literal", "False"]
    tampered_entry["spec_sha256"] = declarative_spec_digest(
        tampered_entry["spec"]
    )
    tampered_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {"ast_boolean": tampered_entry},
    })
    tampered_digest_changed = tampered_program.program_digest() != program_digest
    tampered_integrity_ok = tampered_program.verify_integrity(ROOT)["ok"]
    tamper_probe = (
        "Evaluate the boolean expression step by step.\nTrue or False\n"
        "End with 'answer: True' or 'answer: False'."
    )
    tampered_semantic_mismatch = bool(
        execute_declarative_core(
            tampered_entry["spec"], tamper_probe
        ).get("answer") != _py_solve("ast_boolean", tamper_probe).get("answer")
    )
    digest_tamper_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {
            "ast_boolean": {
                "spec": good_entries["ast_boolean"]["spec"],
                "spec_sha256": "0" * 64,
            },
            "bbh_boolean": good_entries["bbh_boolean"],
        },
    })
    digest_tamper_rejected = not digest_tamper_program.verify_integrity(ROOT)[
        "checks"
    ]["declarative_cores"]
    wrong_binding_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {
            "z8_ledger": good_entries["ast_boolean"],
            "bbh_boolean": good_entries["bbh_boolean"],
        },
    })
    wrong_binding_rejected = not wrong_binding_program.verify_integrity(ROOT)[
        "checks"
    ]["declarative_cores"]
    cross_binding_program = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "declarative_cores": {
            "ast_boolean": good_entries["bbh_boolean"],
            "bbh_boolean": good_entries["bbh_boolean"],
        },
    })
    cross_binding_rejected = not cross_binding_program.verify_integrity(ROOT)[
        "checks"
    ]["declarative_cores"]

    host_fp = next(iter(program.host_fingerprints.values()), "")
    serve_items = []
    for core_id in specs:
        for category, prompt in [
            (cat, p) for c, cat, p in tagged if c == core_id and cat == "systematic"
        ][:10]:
            py = _py_solve(core_id, prompt)
            if py.get("solved"):
                serve_items.append({
                    "core": core_id, "prompt": prompt,
                    "derivation": py["derivation"],
                    "gold_answer": py["answer"],
                })
            if sum(1 for it in serve_items if it["core"] == core_id) >= 10:
                break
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
                program=program, core_id=it["core"], prompt=it["prompt"],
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
                "core_id": it["core"],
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
        "specs_valid_and_safe": all(
            v["valid"] and v["safe"] and v["no_eval_exec_import"]
            for v in validations.values()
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
        "golden_corpus_boolean_valid_verified": (
            len(golden_valid) >= 4 and golden_valid_ok == len(golden_valid)
        ),
        "golden_corpus_boolean_mutations_rejected": (
            len(golden_mutated) >= 32
            and golden_mutated_rejected == len(golden_mutated)
        ),
        "frozen_boolean_receipts_verified": bool(golden["ok"]),
        "frozen_boolean_cli_verify": (
            len(cli_receipt_rcs) >= 4 and all(cli_receipt_rcs)
        ),
        "malicious_specs_all_rejected": (
            len(malicious) > 0
            and rejected_validation == len(malicious)
            and rejected_execution == len(malicious)
        ),
        "static_no_forbidden_calls_or_imports": bool(static_scan["scan_ok"]),
        "builtins_eval_exec_not_used": builtins_patched_ok,
        "injection_prompts_equivalent_and_rejected": (
            injection_equivalent and injection_rejected
        ),
        "existing_ast_boolean_digest_unchanged": (
            core_spec_digest("ast_boolean") == SEALED_AST_BOOLEAN_DIGEST
        ),
        "existing_bbh_boolean_digest_unchanged": (
            core_spec_digest("bbh_boolean") == SEALED_BBH_BOOLEAN_DIGEST
        ),
        "existing_all_core_spec_digests_unchanged": all(
            core_spec_digest(cid) == digest
            for cid, digest in SEALED_CORE_DIGESTS.items()
        ),
        "existing_all_core_specs_digest_unchanged": (
            existing_specs_digest == SEALED_CORE_SPECS_DIGEST
            and sealed_specs_digest == existing_specs_digest
        ),
        "sealed_source_manifest_still_verifies": bool(source_integrity["ok"]),
        "manifest_declarative_cores_bound": bool(pre_integrity["ok"]),
        "manifest_spec_digest_tamper_rejected": digest_tamper_rejected,
        "manifest_wrong_core_binding_rejected": wrong_binding_rejected,
        "manifest_cross_core_binding_rejected": cross_binding_rejected,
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
        "format": "organforge-t10-declarative-boolean-expansion-v1",
        "verdict": verdict,
        "core_ids": list(specs),
        "spec_sha256": spec_shas,
        "spec_validation": validations,
        "specs": {
            cid: {
                "spec_format": specs[cid]["format"],
                "spec_sha256": spec_shas[cid],
                "validation": validations[cid],
            }
            for cid in specs
        },
        "existing_core_spec_sha256": {
            cid: core_spec_digest(cid) for cid in specs
        },
        "sealed_ast_boolean_core_spec_sha256": SEALED_AST_BOOLEAN_DIGEST,
        "sealed_bbh_boolean_core_spec_sha256": SEALED_BBH_BOOLEAN_DIGEST,
        "existing_core_specs_sha256": existing_specs_digest,
        "sealed_core_specs_sha256": sealed_specs_digest,
        "source_manifest": str(SEALED_SOURCE_MANIFEST.relative_to(ROOT)),
        "source_manifest_integrity": source_integrity,
        "equivalence": {
            "n_prompts": len(tagged),
            "per_core": per_core,
            "mismatches": len(mismatches),
            "mismatch_examples": mismatches[:5],
            "malformed_prompts_checked": sum(len(v) for v in malformed.values()),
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
            "note": (
                "semantic/structural mutation corpus rejected by both; the "
                "declarative certifier is stricter than the incumbent on "
                "cosmetic intermediate-line edits"
            ),
        },
        "golden_corpus_boolean": {
            "n_valid": len(golden_valid),
            "valid_verified": golden_valid_ok,
            "n_mutated": len(golden_mutated),
            "mutated_rejected": golden_mutated_rejected,
            "ok": bool(
                len(golden_valid) >= 4 and golden_valid_ok == len(golden_valid)
                and len(golden_mutated) >= 32
                and golden_mutated_rejected == len(golden_mutated)
            ),
        },
        "golden_corpus": golden,
        "security": {
            "malicious_specs_n": len(malicious),
            "rejected_by_validator": rejected_validation,
            "rejected_by_executor": rejected_execution,
            "details": malicious_details,
            "static_scan": static_scan,
            "builtins_eval_exec_monkeypatched_ok": builtins_patched_ok,
            "injection_prompts": injection_prompts,
            "injection_prompts_equivalent": injection_equivalent,
            "injection_prompts_rejected": injection_rejected,
            "no_eval_exec_import": True,
        },
        "manifest": {
            "program_id": program.program_id,
            "program_digest": program_digest,
            "pre_receipt_integrity": pre_integrity,
            "declarative_spec_sha256": spec_shas,
            "tampered_spec_changes_program_digest": tampered_digest_changed,
            "tampered_spec_integrity_ok": tampered_integrity_ok,
            "tampered_spec_semantic_mismatch_detected": tampered_semantic_mismatch,
            "spec_digest_tamper_rejected": digest_tamper_rejected,
            "wrong_core_binding_rejected": wrong_binding_rejected,
            "cross_core_binding_rejected": cross_binding_rejected,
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
    sealed = seal_bundle(run_db, "declarative_boolean_expansion", report, verdict, {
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
        "scope": "declarative expansion (ast_boolean, bbh_boolean)",
        "spec_sha256": spec_shas,
    }
    program.save(out / "control_program_manifest.json")
    final_integrity = program.verify_integrity(ROOT)
    report["manifest"]["final_integrity"] = final_integrity
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "verdict": verdict,
        "spec_sha256": spec_shas,
        "equivalence": report["equivalence"],
        "certification_equivalence": report["certification_equivalence"],
        "golden_corpus_boolean": report["golden_corpus_boolean"],
        "golden_corpus": golden,
        "invariants": invariants,
        "final_integrity_ok": final_integrity["ok"],
        "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
