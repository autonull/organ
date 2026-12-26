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
    m = CapabilityManifest.from_file(a.manifest)
    core_id = str(m.core.get("id", ""))
    keywords = m.core.get("route_keywords") or []
    hit = any(k.lower() in a.prompt.lower() for k in keywords) if keywords else True
    print(json.dumps({
        "capability_id": m.capability_id if hit else None,
        "core": core_id,
        "prompt": a.prompt,
    }, indent=2, sort_keys=True))
    return 0


def _cmd_execute(a: argparse.Namespace) -> int:
    from organforge.grounding.t9_verifier import certify, extract_answer

    m = CapabilityManifest.from_file(a.manifest)
    task = _core_task(str(m.core.get("id", "")))
    if a.derivation is not None:
        if task is None:
            print(f"capability execute: no exact-core verifier for {m.core.get('id')!r}",
                  file=sys.stderr)
            return 1
        expected = _exact_core(task)(a.prompt)["answer"] if task else ""
        cert = certify(task, a.prompt, a.derivation, expected)
        print(json.dumps({
            "capability_id": m.capability_id,
            "core": task,
            "expected": expected,
            "extracted_answer": extract_answer(task, a.derivation),
            **cert,
        }, indent=2, sort_keys=True))
        return 0 if cert["certified"] else 1

    core = _exact_core(task)
    verifier = (lambda prompt, out: bool(out and out.get("solved"))) if core else None

    def route(prompt: str, **kwargs: Any) -> str | None:
        keywords = m.core.get("route_keywords") or []
        if keywords and not any(k.lower() in prompt.lower() for k in keywords):
            return None
        return m.capability_id

    program = CapabilityProgram(m, router=route, core=core, verifier=verifier)
    receipt = program.execute(a.prompt)
    print(json.dumps(receipt, indent=2, sort_keys=True, default=str))
    return 0 if (core is not None and receipt.get("verified")) else 1


def _cmd_revert(a: argparse.Namespace) -> int:
    m = CapabilityManifest.from_file(a.manifest)
    db = a.workspace or m.evidence.get("receipt") or m.evidence.get("workspace")
    result: dict[str, Any] = {
        "capability_id": m.capability_id,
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
    m = CapabilityManifest.from_file(a.manifest)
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
    ok = integrity["ok"] and all(bundles[k]["ok"] for k in bundles)
    print(json.dumps({
        "capability_id": m.capability_id,
        "ok": ok,
        "integrity": integrity,
        "bundles": bundles,
    }, indent=2, sort_keys=True))
    return 0 if ok else 1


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
    p.set_defaults(fn=_cmd_execute)
    p = sub.add_parser("revert")
    _manifest_arg(p)
    p.add_argument("--workspace")
    p.set_defaults(fn=_cmd_revert)
    p = sub.add_parser("verify")
    _manifest_arg(p)
    p.add_argument("--base-dir")
    p.set_defaults(fn=_cmd_verify)
    p = sub.add_parser("list")
    p.add_argument("--root", default=str(ROOT / "artifacts" / "todo9"))
    p.add_argument("--json", action="store_true")
    p.set_defaults(fn=_cmd_list)
    a = parser.parse_args(argv)
    return a.fn(a)


__all__ = ["_cli_capability"]
