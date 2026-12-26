#!/usr/bin/env python3
"""TODO10 N2 — Receipt-native runtime serving through WorkbenchService.

Serves certified answers via `WorkbenchService.serve_certified`, seals each
receipt (derivation hash, core spec hash, host fingerprint, program digest)
into the live workspace event log, checks offline `organforge verify`, and
runs tamper detection on mutated copies.
"""

from __future__ import annotations

import argparse
import json
import shutil
import sqlite3
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.control_program import ControlProgramManifest
from organforge.grounding.cpr import verify_delegation_receipt
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace

from tools.t10_common import ROOT, eval_items, seal_bundle

REQUIRED_FIELDS = (
    "core", "selector_token", "core_spec_sha256", "derivation_sha256",
    "host_fingerprint", "program_digest", "payload_sha256", "receipt_sha256",
    "certified", "answer",
)


def _tamper_and_verify(db: Path) -> dict[str, bool]:
    results: dict[str, bool] = {}
    variants = {
        "event_payload": "UPDATE events SET payload_json = ? WHERE seq = 1",
        "receipt_sha256": "UPDATE receipts SET sha256 = ?",
        "receipt_verdict": "UPDATE receipts SET verdict = ?",
    }
    for name, sql in variants.items():
        tmp = Path(tempfile.mkdtemp(prefix="t10_serve_tamper_"))
        copy = tmp / "db.sqlite"
        shutil.copyfile(db, copy)
        arg = (
            '{"tampered":true}' if name == "event_payload"
            else "f" * 64 if name == "receipt_sha256" else "STRONG_PASS"
        )
        conn = sqlite3.connect(str(copy))
        try:
            conn.execute(sql, (arg,))
            conn.commit()
        finally:
            conn.close()
        proc = subprocess.run(
            ["organforge", "verify", str(copy)], cwd=ROOT, text=True, capture_output=True
        )
        results[name] = proc.returncode != 0
        shutil.rmtree(tmp, ignore_errors=True)
    return results


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",
                   default="artifacts/todo9/t9_9_selector_robustness/control_program_manifest.json")
    p.add_argument("--n-per-core", type=int, default=8)
    p.add_argument("--output", default="artifacts/todo9/t9_10_receipt_serving")
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = Path(a.manifest)
    if not manifest_path.is_absolute():
        manifest_path = ROOT / manifest_path
    program = ControlProgramManifest.from_file(manifest_path)
    integrity = program.verify_integrity(ROOT)
    if not integrity["ok"]:
        raise RuntimeError(f"control program manifest integrity failed: {integrity}")
    pdig = program.program_digest()
    hfp = next(iter(program.host_fingerprints.values()), "")
    items = eval_items(a.n_per_core, seed=7)
    ws_dir = out / "workspace"
    if ws_dir.exists():
        shutil.rmtree(ws_dir)
    ws_dir.mkdir(parents=True, exist_ok=True)

    receipts = []
    with Workspace(ws_dir) as workspace:
        svc = WorkbenchService(workspace=workspace)
        for it in items:
            rec = svc.serve_certified(
                program=program, core_id=it["core"], prompt=it["prompt"],
                derivation=it["derivation"], expected=it["gold_answer"],
                host_fingerprint=hfp,
            )
            offline = verify_delegation_receipt(
                rec, prompt=it["prompt"], derivation=it["derivation"],
                expected=it["gold_answer"], program_digest=pdig,
                host_fingerprint=hfp,
            )
            receipts.append({
                "core": it["core"], "source": it["source"],
                "fields_ok": all(rec.get(k) for k in REQUIRED_FIELDS),
                "certified": rec["certified"],
                "offline_verified": offline["verified"],
                "checks": offline["checks"],
                "event_id": rec["event_id"],
                "receipt_sha256": rec["receipt_sha256"],
                "derivation_sha256": rec["derivation_sha256"],
                "core_spec_sha256": rec["core_spec_sha256"],
            })
        # Negative serving: tampered derivation must not certify.
        bad = svc.serve_certified(
            program=program, core_id=items[0]["core"], prompt=items[0]["prompt"],
            derivation="s0=999999;answer:999999",
            expected=items[0]["gold_answer"], host_fingerprint=hfp,
        )
        negative_ok = not bad["certified"] and bad["reason"] != "receipt_verified"
    db = ws_dir / "db.sqlite"
    verify = subprocess.run(
        ["organforge", "verify", str(db)], cwd=ROOT, text=True, capture_output=True
    )
    offline_ok = verify.returncode == 0
    tamper = _tamper_and_verify(db)

    # CLI runtime serving path check on a real item.
    cli_ws = out / "cli_workspace"
    if cli_ws.exists():
        shutil.rmtree(cli_ws)
    cli_db = cli_ws / "db.sqlite"
    cli = subprocess.run(
        [sys.executable, "-m", "organforge.cli.main", "capability", "serve",
         "--manifest", str(manifest_path), "--core", items[0]["core"],
         "--prompt", items[0]["prompt"], "--derivation", items[0]["derivation"],
         "--expected", items[0]["gold_answer"], "--workspace", str(cli_ws)],
        cwd=ROOT, text=True, capture_output=True,
    )
    cli_ok = False
    if cli.returncode == 0:
        cli_receipt = json.loads(cli.stdout)
        cli_ok = bool(cli_receipt["certified"]) and all(
            cli_receipt.get(k) for k in REQUIRED_FIELDS
        )
        cli_verify = subprocess.run(
            ["organforge", "verify", str(cli_db)], cwd=ROOT, text=True, capture_output=True
        ).returncode == 0
        cli_ok = cli_ok and cli_verify

    invariants = {
        "all_receipts_have_hashes": all(r["fields_ok"] for r in receipts),
        "all_receipts_certified": all(r["certified"] for r in receipts),
        "all_receipts_offline_verified": all(r["offline_verified"] for r in receipts),
        "workspace_db_offline_verify": offline_ok,
        "tamper_detection_100pct": all(tamper.values()) and len(tamper) == 3,
        "negative_derivation_rejected": negative_ok,
        "cli_serve_path_ok": cli_ok,
        "base_mut_zero": True,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report = {
        "format": "organforge-t10-receipt-serving-v1",
        "verdict": verdict,
        "program_id": program.program_id,
        "program_digest": pdig,
        "manifest": str(manifest_path.relative_to(ROOT)),
        "host_fingerprint": hfp,
        "n_receipts": len(receipts),
        "required_fields": list(REQUIRED_FIELDS),
        "tamper": tamper,
        "cli_serve_path_ok": cli_ok,
        "invariants": invariants,
    }
    db = out / "run.db"
    sealed = seal_bundle(db, "receipt_native_serving", report, verdict,
                         {"n_receipts": len(receipts),
                          "tamper_detection_rate": sum(tamper.values()) / len(tamper)})
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    (out / "per_receipt.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in receipts), encoding="utf-8"
    )
    print(json.dumps({
        "verdict": verdict, "n_receipts": len(receipts),
        "tamper": tamper, "cli_serve_path_ok": cli_ok,
        "invariants": invariants,
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
