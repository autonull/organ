"""`organforge capability` — unified capability-program CLI (TODO9 §3).

Delegates all training and evaluation to the existing sealed runners
(`tools/run_experiment.py`, `tools/run_service_impact.py`,
`tools/run_multi_organ_service.py`, `tools/run_exact_core_eval.py`,
`tools/run_transfer_probe.py`). This module adds no training/eval loop.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

from organforge.capability.control_program import ControlProgramManifest
from organforge.capability.program import CapabilityManifest, CapabilityProgram
from organforge.evidence.verify import verify_bundle

ROOT = Path(__file__).resolve().parents[2]


def _tool(name: str, args: list[str]) -> tuple[int, str]:
    cmd = [sys.executable, str(ROOT / "tools" / name), *args]
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    return proc.returncode, proc.stdout or proc.stderr


def _manifest_arg(parser: argparse.ArgumentParser) -> None:
    parser.add_argument("--manifest", required=True, help="Path to capability manifest JSON")


def _controller_args(m: CapabilityManifest, output: Path) -> tuple[list[str], dict[str, Any]]:
    c = m.controller
    spec = c.get("train_spec", {})
    gate = m.gate
    args = [
        "--model-id", str(m.host_fingerprint.get("model_id", "")),
        "--skill-id", str(c.get("skill_id", "")),
        "--bus-layer", str(m.bus_layer),
        "--trainer", str(c.get("trainer", "ce_e2e")),
        "--rank", str(c.get("rank", 8)),
        "--lr", str(spec.get("lr", 0.02)),
        "--train-steps", str(spec.get("train_steps", 300)),
        "--max-train-items", str(spec.get("max_train_items", 512)),
        "--inference-delta-scale", str(c.get("scale", 10.0)),
        "--train-delta-scale", str(c.get("scale", 10.0)),
        "--max-new", str(spec.get("max_new", 2)),
        "--b-init", str(c.get("b_init", "fixed")),
        "--injection-rule", str(c.get("injection_rule", "prefill_only")),
        "--target-mode", str(c.get("target_mode", "prefill")),
        "--device", str(spec.get("device", "auto")),
        "--seed", str(spec.get("seed", 0)),
        "--conditions", *(gate.get("conditions") or ["full"]),
        "--purpose", str(gate.get("purpose", "confirmation")),
        "--effect-floor", str(gate.get("effect_floor", 0.10)),
        "--mcnemar-alpha", str(gate.get("mcnemar_alpha", 0.01)),
        "--use-chat-template",
        "--parse-completion-only",
        "--output", str(output),
    ]
    if spec.get("eval_split"):
        args += ["--eval-split", str(spec["eval_split"])]
    if spec.get("prereg_path"):
        args += ["--prereg-path", str(spec["prereg_path"])]
    return args, spec


def _cmd_train(a: argparse.Namespace) -> int:
    m = CapabilityManifest.from_file(a.manifest)
    out = Path(a.output or (ROOT / "artifacts" / "todo9" / "capability" / m.capability_id))
    args, spec = _controller_args(m, out)
    if a.replicate_from:
        args += ["--replicate-from", a.replicate_from]
    if a.seed is not None:
        args[args.index("--seed") + 1] = str(a.seed)
    rc, text = _tool("run_experiment.py", args)
    try:
        summary = json.loads(text)
    except json.JSONDecodeError:
        print(text, file=sys.stderr)
        return rc or 1
    receipt = out / "run.db"
    bound = CapabilityManifest.from_dict(m.to_dict())
    if receipt.exists():
        bound.bind_receipt(receipt)
    bound.save(out / "capability_manifest.json")
    print(json.dumps({
        "capability_id": m.capability_id,
        "returncode": rc,
        "verdict": summary.get("verdict"),
        "receipt": str(receipt),
        "manifest": str(out / "capability_manifest.json"),
    }, indent=2, sort_keys=True))
    return rc


def _cmd_mount(a: argparse.Namespace) -> int:
    m = CapabilityManifest.from_file(a.manifest)
    out = Path(a.output or (ROOT / "artifacts" / "todo9" / "capability" / m.capability_id / "mount"))
    c = m.controller
    spec = c.get("train_spec", {})
    args = [
        "--host", str(m.host_fingerprint.get("model_id", "")),
        "--skill-id", str(c.get("skill_id", "")),
        "--bus-layer", str(m.bus_layer),
        "--trainer", str(c.get("trainer", "ce_e2e")),
        "--rank", str(c.get("rank", 8)),
        "--lr", str(spec.get("lr", 0.02)),
        "--train-steps", str(spec.get("train_steps", 300)),
        "--max-train-items", str(spec.get("max_train_items", 512)),
        "--scale", str(c.get("scale", 10.0)),
        "--max-new", str(spec.get("max_new", 2)),
        "--seed", str(spec.get("seed", 0)),
        "--device", str(spec.get("device", "auto")),
        "--eval-split", str(spec.get("eval_split", "confirmation")),
        "--output", str(out),
    ]
    rc, text = _tool("run_service_impact.py", args)
    try:
        summary = json.loads(text)
    except json.JSONDecodeError:
        print(text, file=sys.stderr)
        return rc or 1
    bound = CapabilityManifest.from_dict(m.to_dict())
    db = out / "workspace" / "db.sqlite"
    if db.exists():
        bound.bind_receipt(db)
    bound.save(out / "capability_manifest.json")
    print(json.dumps({
        "capability_id": m.capability_id,
        "verdict": summary.get("verdict"),
        "workspace_db": str(db),
        "manifest": str(out / "capability_manifest.json"),
    }, indent=2, sort_keys=True))
    return rc


_TASK_ALIASES = {
    "z8_ledger": "z8_ledger",
    "ledger": "z8_ledger",
    "z4_kv_arith": "z4_kv_arith",
    "kv_arith": "z4_kv_arith",
    "ast_boolean": "ast_boolean",
    "boolean": "ast_boolean",
    "bbh_boolean": "ast_boolean",
}


def _core_task(core_id: str) -> str | None:
    return _TASK_ALIASES.get(core_id) or next(
        (v for k, v in _TASK_ALIASES.items() if k in core_id.lower()), None
    )


def _exact_core(task: str | None):
    if task is None:
        return None
    from organforge.grounding.t9_verifier import certified_answer

    return lambda prompt: {
        "solved": True,
        "answer": certified_answer(task, prompt),
        "core": task,
    }


def _cmd_route(a: argparse.Namespace) -> int:
    m = _load_manifest(a.manifest)
    if isinstance(m, ControlProgramManifest):
        core_id = ", ".join(m.core_refs)
        hit = True
    else:
        core_id = str(m.core.get("id", ""))
        keywords = m.core.get("route_keywords") or []
        hit = any(k.lower() in a.prompt.lower() for k in keywords) if keywords else True
    print(json.dumps({
        "capability_id": m.program_id if isinstance(m, ControlProgramManifest)
        else (m.capability_id if hit else None),
        "core": core_id,
        "selector_tokens": m.selector_tokens if isinstance(m, ControlProgramManifest) else None,
        "prompt": a.prompt,
    }, indent=2, sort_keys=True))
    return 0


def _load_manifest(path: str) -> CapabilityManifest | ControlProgramManifest:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if str(raw.get("schema_version", "")) == ControlProgramManifest.__dataclass_fields__["schema_version"].default:
        return ControlProgramManifest.from_dict(raw)
    return CapabilityManifest.from_dict(raw)


def _seal_receipt_bundle(path: Path, receipt: dict[str, Any], verified: bool) -> None:
    from organforge.evidence.event_log import EventLog
    from organforge.evidence.receipts import Receipt, store_receipt, verify_receipts_table
    from organforge.evidence.verify import verify_bundle
    from organforge.grounding.cpr import sha256_canonical

    path.parent.mkdir(parents=True, exist_ok=True)
    with EventLog.open(str(path)) as log:
        seq = log.append("capability_derivation_receipt", receipt)
        sealed = Receipt(
            manifest_hash=receipt["receipt_sha256"],
            verdict="PASS" if verified else "FAIL",
            holm_adjusted_p=None,
            i0_report={},
            void=False,
            metrics={"derivation_sha256": receipt["derivation_sha256"],
                     "core_spec_sha256": receipt["core_spec_sha256"]},
            cost={},
        ).seal()
        store_receipt(log._conn, f"capability_derivation_receipt-{seq}", sealed)
        verify_receipts_table(log._conn)
    verify_bundle(str(path))


def _cmd_execute(a: argparse.Namespace) -> int:
    from organforge.grounding.cpr import (
        CORE_SPECS, certify_core, core_spec_digest, sha256_canonical,
    )
    from organforge.grounding.t9_verifier import certify, extract_answer

    m = _load_manifest(a.manifest)
    if isinstance(m, ControlProgramManifest):
        program_digest = m.program_digest()
        host_fp = next(iter(m.host_fingerprints.values()), "")
        manifest_id = m.program_id
        core_id = a.core or m.selector_tokens.get(a.selector)
    else:
        program_digest = ""
        host_fp = m.host_fingerprint.get("fingerprint", m.host_fingerprint.get("model_id", ""))
        manifest_id = m.capability_id
        core_id = a.core or _core_task(str(m.core.get("id", "")))
    if a.derivation is not None:
        if core_id not in CORE_SPECS:
            print(f"capability execute: no exact-core verifier for {core_id!r}",
                  file=sys.stderr)
            return 1
        if isinstance(m, ControlProgramManifest):
            from organforge.capability.runtime import CoreRuntime

            runtime = CoreRuntime(m)
            env = runtime.solve(
                a.prompt, core_id=core_id, derivation=a.derivation,
                expected=a.expected, mode=getattr(a, "mode", None),
            )
            verified = env["status"] == "certified"
            if env.get("receipt") is not None:
                receipt = dict(env["receipt"])
            else:
                receipt = {
                    "capability_id": manifest_id,
                    "core": core_id,
                    "core_id": core_id,
                    "selector_token": CORE_SPECS[core_id]["selector"],
                    "core_spec_sha256": core_spec_digest(core_id),
                    "derivation_sha256": sha256_canonical(a.derivation),
                    "host_fingerprint": host_fp,
                    "manifest_sha256": program_digest,
                    "program_digest": program_digest,
                    "expected": a.expected,
                    "answer": "",
                    "certified": False,
                    "reason": env.get("reason", "not_certified"),
                    "execution_path": env.get("execution_path", "incumbent"),
                    "extracted_answer": "",
                }
                if env.get("spec_sha256"):
                    receipt["spec_sha256"] = env["spec_sha256"]
                if env.get("dual_check") is not None:
                    receipt["dual_check"] = env["dual_check"]
                receipt["receipt_sha256"] = sha256_canonical(receipt)
            receipt["program_core_specs_sha256"] = m.verifier.get("core_specs_sha256", "")
            receipt["extracted_answer"] = (
                extract_answer(core_id, a.derivation)
                if verified and core_id in ("z8_ledger", "z4_kv_arith", "ast_boolean")
                else (env["answer"] if verified else "")
            )
            if a.receipt_out:
                _seal_receipt_bundle(Path(a.receipt_out), receipt, verified)
                receipt["receipt_bundle"] = str(a.receipt_out)
            print(json.dumps(receipt, indent=2, sort_keys=True))
            return 0 if verified else 1
        expected = (
            a.expected if a.expected is not None
            else _exact_core(core_id)(a.prompt)["answer"]
            if not CORE_SPECS[core_id]["requires_gold_answer"] else None
        )
        if expected is None:
            print("capability execute: --expected is required for gold-derivation cores",
                  file=sys.stderr)
            return 1
        if core_id in ("z8_ledger", "z4_kv_arith", "ast_boolean"):
            cert = certify(core_id, a.prompt, a.derivation, expected)
            verified = bool(cert["certified"])
            cert_out = {"answer": expected, "certified": verified,
                        "reason": "exact_core_derivation" if verified else "derivation_rejected"}
        else:
            cert_out = certify_core(core_id, a.prompt, a.derivation, expected)
            verified = bool(cert_out["certified"])
        receipt: dict[str, Any] = {
            "capability_id": manifest_id,
            "core": core_id,
            "core_spec_sha256": core_spec_digest(core_id),
            "program_core_specs_sha256": m.verifier.get("core_specs_sha256", "")
            if isinstance(m, ControlProgramManifest) else core_spec_digest(core_id),
            "derivation_sha256": sha256_canonical(a.derivation),
            "host_fingerprint": host_fp,
            "manifest_sha256": m.digest() if isinstance(m, CapabilityManifest) else program_digest,
            "program_digest": program_digest,
            "expected": expected,
            "extracted_answer": extract_answer(core_id, a.derivation)
            if core_id in ("z8_ledger", "z4_kv_arith", "ast_boolean")
            else cert_out.get("answer", ""),
            **cert_out,
        }
        receipt["receipt_sha256"] = sha256_canonical(
            {k: v for k, v in receipt.items() if k != "receipt_sha256"}
        )
        if a.receipt_out:
            _seal_receipt_bundle(Path(a.receipt_out), receipt, verified)
            receipt["receipt_bundle"] = str(a.receipt_out)
        print(json.dumps(receipt, indent=2, sort_keys=True))
        return 0 if verified else 1

    core = _exact_core(core_id) if not isinstance(m, ControlProgramManifest) else None
    verifier = (lambda prompt, out: bool(out and out.get("solved"))) if core else None

    def route(prompt: str, **kwargs: Any) -> str | None:
        if isinstance(m, ControlProgramManifest):
            return None
        keywords = m.core.get("route_keywords") or []
        if keywords and not any(k.lower() in prompt.lower() for k in keywords):
            return None
        return m.capability_id

    program = CapabilityProgram(m, router=route, core=core, verifier=verifier)
    receipt = program.execute(a.prompt)
    print(json.dumps(receipt, indent=2, sort_keys=True, default=str))
    return 0 if (core is not None and receipt.get("verified")) else 1


def _cmd_solve(a: argparse.Namespace) -> int:
    from organforge.capability.runtime import CoreRuntime

    m = _load_manifest(a.manifest)
    if not isinstance(m, ControlProgramManifest):
        print("capability solve: requires a v10 control-program manifest", file=sys.stderr)
        return 1
    core_id = a.core or m.selector_tokens.get(a.selector)
    if not core_id:
        print("capability solve: --core or --selector is required", file=sys.stderr)
        return 1
    env = CoreRuntime(m).solve(
        a.prompt, core_id=core_id, derivation=a.derivation,
        expected=a.expected, mode=a.mode,
    )
    print(json.dumps(env, indent=2, sort_keys=True))
    return 0 if env["status"] == "certified" else 1


def _cmd_describe(a: argparse.Namespace) -> int:
    from organforge.capability.runtime import describe_capabilities

    m = _load_manifest(a.manifest)
    print(json.dumps(describe_capabilities(m), indent=2, sort_keys=True))
    return 0


def _cmd_serve(a: argparse.Namespace) -> int:
    from organforge.capability.signing import (
        load_public_key, load_signature, verify_manifest_signature,
    )
    from organforge.runtime.service import WorkbenchService
    from organforge.runtime.workspace import Workspace

    m = _load_manifest(a.manifest)
    if not isinstance(m, ControlProgramManifest):
        print("capability serve: requires a v10 control-program manifest", file=sys.stderr)
        return 1
    core_id = a.core or m.selector_tokens.get(a.selector)
    if not core_id:
        print("capability serve: --core or --selector is required", file=sys.stderr)
        return 1
    signature_doc = load_signature(a.signature) if a.signature else None
    public_key = load_public_key(a.public_key) if a.public_key else None
    if a.require_signature and signature_doc is None:
        print("capability serve: manifest signature required by policy", file=sys.stderr)
        return 1
    if signature_doc is not None:
        sig_res = verify_manifest_signature(m, signature_doc, public_key)
        if not sig_res["verified"]:
            print(f"capability serve: manifest signature verification failed: "
                  f"{sig_res['reason']} checks={sig_res['checks']}", file=sys.stderr)
            return 1
    ws_dir = Path(a.workspace or (Path(a.manifest).parent / "workspace"))
    ws_dir.mkdir(parents=True, exist_ok=True)
    merkle_proof = None
    with Workspace(ws_dir) as workspace:
        svc = WorkbenchService(workspace=workspace)
        try:
            receipt = svc.serve_certified(
                program=m, core_id=core_id, prompt=a.prompt,
                derivation=a.derivation, expected=a.expected,
                host_fingerprint=next(iter(m.host_fingerprints.values()), ""),
                signature=signature_doc, public_key=public_key,
                require_signature=a.require_signature,
                execution_mode=getattr(a, "mode", None),
            )
        except PermissionError as exc:
            print(f"capability serve: {exc}", file=sys.stderr)
            return 1
        if a.receipt_json:
            proof = svc.log.merkle_proof(int(receipt["event_id"]))
            merkle_proof = {
                **proof,
                "format": "organforge-event-merkle-receipt-v1",
                "payload_sha256": receipt["payload_sha256"],
            }
    if a.receipt_json:
        from organforge.grounding.cpr import sha256_canonical

        standalone = {
            "prompt": a.prompt, "derivation": a.derivation, "expected": a.expected,
            **{k: v for k, v in receipt.items()
               if k not in ("event_id", "receipt_sha256", "payload_sha256")},
        }
        if merkle_proof is not None:
            standalone["merkle"] = merkle_proof
        standalone["receipt_sha256"] = sha256_canonical(
            {k: v for k, v in standalone.items()
             if k not in ("receipt_sha256", "merkle")}
        )
        out = Path(a.receipt_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(standalone, indent=2, sort_keys=True) + "\n",
                       encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if receipt["certified"] else 1


def _cmd_pipeline(a: argparse.Namespace) -> int:
    from organforge.capability.pipeline import execute_pipeline

    m = _load_manifest(a.manifest)
    if not isinstance(m, ControlProgramManifest):
        print("capability pipeline: requires a v10 control-program manifest", file=sys.stderr)
        return 1
    steps = []
    for raw in a.step:
        core, _, template = raw.partition("|")
        if not template:
            print("capability pipeline: each --step must be 'core|prompt'", file=sys.stderr)
            return 1
        steps.append({"core": core.strip(), "prompt": template})
    receipt = execute_pipeline(
        program=m, steps=steps,
        host_fingerprint=next(iter(m.host_fingerprints.values()), ""),
    )
    if a.receipt_json:
        out = Path(a.receipt_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if receipt["certified"] else 1


def _cmd_plan(a: argparse.Namespace) -> int:
    from organforge.capability.pipeline import execute_authorized_pipeline
    m = _load_manifest(a.manifest)
    if not isinstance(m, ControlProgramManifest):
        print("capability plan: requires a v10 control-program manifest", file=sys.stderr)
        return 1
    receipt = execute_authorized_pipeline(
        program=m, selector_token=a.selector, prompt=a.prompt,
        host_fingerprint=next(iter(m.host_fingerprints.values()), ""),
    )
    if a.receipt_json:
        out = Path(a.receipt_json)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                       encoding="utf-8")
    print(json.dumps(receipt, indent=2, sort_keys=True))
    return 0 if receipt["certified"] else 1


def _cmd_revert(a: argparse.Namespace) -> int:
    m = _load_manifest(a.manifest)
    db = a.workspace or m.evidence.get("receipt") or m.evidence.get("workspace")
    result: dict[str, Any] = {
        "capability_id": m.program_id if isinstance(m, ControlProgramManifest)
        else m.capability_id,
        "workspace_db": db,
    }
    if db and Path(db).exists():
        from organforge.evidence.event_log import EventLog

        with EventLog.open(db) as log:
            chain = log.verify_chain()
            rows = log._conn.execute(
                "SELECT payload_json FROM events WHERE type LIKE '%revert%'"
            ).fetchall()
        result["chain_verified"] = bool(chain.valid)
        try:
            verify_bundle(db)
            result["receipts_verified"] = True
        except Exception as exc:  # noqa: BLE001
            result["receipts_verified"] = False
            result["receipt_error"] = str(exc)
        result["revert_events"] = len(rows)
        result["base_mut"] = 0
        result["ok"] = result["chain_verified"] and result["receipts_verified"]
    else:
        result["ok"] = False
        result["error"] = "no verified workspace DB found"
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0 if result["ok"] else 1


def _cmd_verify(a: argparse.Namespace) -> int:
    from organforge.capability.signing import (
        load_public_key, load_signature, verify_manifest_signature,
    )

    m = _load_manifest(a.manifest)
    integrity = m.verify_integrity(a.base_dir)
    bundles: dict[str, Any] = {}
    base = Path(a.base_dir) if a.base_dir else None
    for key, rel in m.evidence.items():
        p = Path(rel)
        if base and not p.is_absolute():
            p = base / rel
        if p.is_file() and p.suffix in (".db", ".sqlite"):
            try:
                verify_bundle(p)
                bundles[key] = {"ok": True}
            except Exception as exc:  # noqa: BLE001 - report tampered/corrupt DBs
                bundles[key] = {"ok": False, "error": str(exc)}
    signature_result: dict[str, Any] | None = None
    if a.require_signature and not a.signature:
        signature_result = {
            "verified": False, "reason": "signature_required_by_policy",
            "checks": {}, "key_id": None,
        }
    elif a.signature:
        doc = load_signature(a.signature)
        pub = load_public_key(a.public_key) if a.public_key else None
        signature_result = verify_manifest_signature(m, doc, pub)
    ok = (
        integrity["ok"]
        and all(bundles[k]["ok"] for k in bundles)
        and (signature_result is None or bool(signature_result["verified"]))
    )
    out = {
        "capability_id": m.program_id if isinstance(m, ControlProgramManifest)
        else m.capability_id,
        "ok": ok,
        "integrity": integrity,
        "bundles": bundles,
    }
    if signature_result is not None:
        out["signature"] = signature_result
    print(json.dumps(out, indent=2, sort_keys=True))
    return 0 if ok else 1


def _cmd_sign(a: argparse.Namespace) -> int:
    from organforge.capability.signing import (
        load_private_key, save_signature, sign_manifest,
    )

    m = _load_manifest(a.manifest)
    if not isinstance(m, ControlProgramManifest):
        print("capability sign: requires a v10 control-program manifest", file=sys.stderr)
        return 1
    key = load_private_key(a.key_file)
    doc = sign_manifest(m, key)
    out = Path(a.signature_out or (Path(a.manifest).parent / "manifest_signature.json"))
    save_signature(doc, out)
    print(json.dumps({
        "manifest": str(Path(a.manifest)),
        "signature": str(out),
        "program_digest": doc["program_digest"],
        "algorithm": doc["algorithm"],
        "key_id": doc["key_id"],
    }, indent=2, sort_keys=True))
    return 0


def _cmd_list(a: argparse.Namespace) -> int:
    root = Path(a.root)
    manifests = sorted(root.rglob("capability_manifest.json")) if root.exists() else []
    rows = []
    for p in manifests:
        try:
            m = CapabilityManifest.from_file(p)
            rows.append({
                "capability_id": m.capability_id,
                "host": m.host_fingerprint.get("model_id"),
                "bus_layer": m.bus_layer,
                "rank": m.controller.get("rank"),
                "core": m.core.get("id"),
                "manifest": str(p),
            })
        except (ValueError, json.JSONDecodeError):
            continue
    if a.json:
        print(json.dumps(rows, indent=2, sort_keys=True))
    else:
        for row in rows:
            print(f"{row['capability_id']}\t{row['host']}\tL{row['bus_layer']}\t"
                  f"r{row['rank']}\t{row['core']}")
    return 0


def _cli_capability(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(prog="organforge capability")
    sub = parser.add_subparsers(dest="action", required=True)
    p = sub.add_parser("train")
    _manifest_arg(p)
    p.add_argument("--output")
    p.add_argument("--seed", type=int)
    p.add_argument("--replicate-from")
    p.set_defaults(fn=_cmd_train)
    p = sub.add_parser("mount")
    _manifest_arg(p)
    p.add_argument("--output")
    p.set_defaults(fn=_cmd_mount)
    p = sub.add_parser("route")
    _manifest_arg(p)
    p.add_argument("--prompt", required=True)
    p.set_defaults(fn=_cmd_route)
    p = sub.add_parser("execute")
    _manifest_arg(p)
    p.add_argument("--prompt", required=True)
    p.add_argument("--derivation", help="verify a proposed derivation against the exact core")
    p.add_argument("--core", help="exact core id for v10 control-program manifests")
    p.add_argument("--selector", help="one-token selector for v10 control-program manifests")
    p.add_argument("--expected", help="trusted expected answer for gold-derivation cores")
    p.add_argument("--mode", choices=["incumbent", "declarative", "dual"],
                   help="override manifest execution mode")
    p.add_argument("--receipt-out", help="seal an offline-verifiable run.db receipt")
    p.set_defaults(fn=_cmd_execute)
    p = sub.add_parser("solve")
    _manifest_arg(p)
    p.add_argument("--prompt", required=True)
    p.add_argument("--core")
    p.add_argument("--selector")
    p.add_argument("--derivation")
    p.add_argument("--expected")
    p.add_argument("--mode", choices=["incumbent", "declarative", "dual"])
    p.set_defaults(fn=_cmd_solve)
    p = sub.add_parser("describe")
    _manifest_arg(p)
    p.set_defaults(fn=_cmd_describe)
    p = sub.add_parser("serve")
    _manifest_arg(p)
    p.add_argument("--prompt", required=True)
    p.add_argument("--derivation", required=True)
    p.add_argument("--core")
    p.add_argument("--selector")
    p.add_argument("--expected")
    p.add_argument("--workspace", help="workspace directory holding db.sqlite")
    p.add_argument("--receipt-json", help="export a standalone third-party-verifiable receipt")
    p.add_argument("--signature", help="detached manifest signature JSON to verify before serving")
    p.add_argument("--public-key", help="pinned Ed25519 public key PEM for signature verification")
    p.add_argument("--require-signature", action="store_true",
                   help="refuse unsigned manifests when serving")
    p.add_argument("--mode", choices=["incumbent", "declarative", "dual"],
                   help="override manifest execution mode")
    p.set_defaults(fn=_cmd_serve)
    p = sub.add_parser("pipeline")
    _manifest_arg(p)
    p.add_argument("--step", action="append", required=True,
                   help="ordered 'core|prompt' step ({prev} inserts prior answer)")
    p.add_argument("--receipt-json", help="export a standalone chained receipt")
    p.set_defaults(fn=_cmd_pipeline)
    p = sub.add_parser("plan")
    _manifest_arg(p)
    p.add_argument("--selector", required=True,
                   help="pipeline selector token from the manifest")
    p.add_argument("--prompt", required=True,
                   help="'pipeline <chain_id> field=value ...' prompt")
    p.add_argument("--receipt-json", help="export a standalone chained receipt")
    p.set_defaults(fn=_cmd_plan)
    p = sub.add_parser("revert")
    _manifest_arg(p)
    p.add_argument("--workspace")
    p.set_defaults(fn=_cmd_revert)
    p = sub.add_parser("verify")
    _manifest_arg(p)
    p.add_argument("--base-dir")
    p.add_argument("--signature", help="detached manifest signature JSON to verify")
    p.add_argument("--public-key", help="pinned Ed25519 public key PEM")
    p.add_argument("--require-signature", action="store_true",
                   help="fail when no manifest signature is supplied")
    p.set_defaults(fn=_cmd_verify)
    p = sub.add_parser("sign")
    _manifest_arg(p)
    p.add_argument("--key-file", required=True, help="Ed25519 private key PEM")
    p.add_argument("--signature-out", help="detached signature JSON output path")
    p.set_defaults(fn=_cmd_sign)
    p = sub.add_parser("list")
    p.add_argument("--root", default=str(ROOT / "artifacts" / "todo9"))
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=_cmd_list)
    a = parser.parse_args(argv)
    return a.fn(a)


__all__ = ["_cli_capability"]
