#!/usr/bin/env python3
"""TODO10 §10 N4 — Standalone third-party receipt verification (CPU-only).

Exports self-contained receipt JSONs (prompt + derivation + expected + hashes)
via `organforge capability serve --receipt-json`, verifies each offline with
`organforge verify <receipt.json>` (no database), and checks 100% tamper
detection on prompt, derivation, answer, hash, and host-fingerprint mutations.
"""

from __future__ import annotations

import argparse
import copy
import json
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.control_program import ControlProgramManifest

from tools.t10_common import ROOT, eval_items, seal_bundle
from tools.t11_data import extra_items


def _run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",
                   default="artifacts/todo9/t9_11_expanded_cores/control_program_manifest.json")
    p.add_argument("--per-core", type=int, default=2)
    p.add_argument("--output", default="artifacts/todo9/t9_12_standalone_receipts")
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    manifest_path = Path(a.manifest)
    if not manifest_path.is_absolute():
        manifest_path = ROOT / manifest_path
    program = ControlProgramManifest.from_file(manifest_path)
    if not program.verify_integrity(ROOT)["ok"]:
        raise RuntimeError("expanded program manifest integrity failed")
    hfp = next(iter(program.host_fingerprints.values()), "")
    receipts_dir = out / "receipts"
    if receipts_dir.exists():
        shutil.rmtree(receipts_dir)
    receipts_dir.mkdir(parents=True, exist_ok=True)
    items = eval_items(a.per_core, seed=11) + extra_items(a.per_core, 11, heldout=True)

    rows = []
    for i, it in enumerate(items):
        rpath = receipts_dir / f"receipt_{i:02d}_{it['core']}.json"
        rc, text = _run([
            sys.executable, "-m", "organforge.cli.main", "capability", "serve",
            "--manifest", str(manifest_path), "--core", it["core"],
            "--prompt", it["prompt"], "--derivation", it["derivation"],
            "--expected", it["gold_answer"], "--workspace", str(out / "cli_workspace"),
            "--receipt-json", str(rpath),
        ])
        if rc != 0 or not rpath.exists():
            rows.append({"core": it["core"], "export_ok": False, "verify_ok": False})
            continue
        vrc, _ = _run(["organforge", "verify", str(rpath)])
        receipt = json.loads(rpath.read_text(encoding="utf-8"))
        rows.append({
            "core": it["core"], "export_ok": True, "verify_ok": vrc == 0,
            "certified": receipt.get("certified"),
            "hashes": {k: receipt.get(k) for k in (
                "derivation_sha256", "core_spec_sha256", "host_fingerprint",
                "program_digest", "receipt_sha256")},
        })

    # Tamper suite on a valid exported receipt.
    valid = next((i for i, r in enumerate(rows) if r["verify_ok"]), None)
    tamper: dict[str, bool] = {}
    if valid is not None:
        base = json.loads((receipts_dir / f"receipt_{valid:02d}_{items[valid]['core']}.json")
                          .read_text(encoding="utf-8"))
        other = items[(valid + 1) % len(items)]
        variants = {
            "prompt_swap": lambda d: d.update({"prompt": other["prompt"]}),
            "derivation_swap": lambda d: d.update({"derivation": other["derivation"]}),
            "answer_change": lambda d: d.update({"expected": "999999"}),
            "derivation_hash": lambda d: d.update({"derivation_sha256": "0" * 64}),
            "host_fingerprint": lambda d: d.update({"host_fingerprint": "tampered-host"}),
            "core_spec_hash": lambda d: d.update({"core_spec_sha256": "1" * 64}),
        }
        for name, mutate in variants.items():
            bad = copy.deepcopy(base)
            mutate(bad)
            tmp = Path(tempfile.mkdtemp(prefix="t10_standalone_"))
            bad_path = tmp / "receipt.json"
            bad_path.write_text(json.dumps(bad, sort_keys=True) + "\n", encoding="utf-8")
            tamper[name] = _run(["organforge", "verify", str(bad_path)])[0] != 0
            shutil.rmtree(tmp, ignore_errors=True)

    invariants = {
        "all_exported": all(r["export_ok"] for r in rows) and len(rows) >= 20,
        "all_certified": all(r.get("certified") for r in rows),
        "all_offline_verified_no_db": all(r["verify_ok"] for r in rows),
        "tamper_detection_100pct": len(tamper) == 6 and all(tamper.values()),
        "host_fingerprint_recorded": all(r["hashes"]["host_fingerprint"] == hfp for r in rows),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report = {
        "format": "organforge-t10-standalone-receipts-v1",
        "verdict": verdict,
        "program_id": program.program_id,
        "program_digest": program.program_digest(),
        "host_fingerprint": hfp,
        "n_receipts": len(rows),
        "n_cores": len({r["core"] for r in rows}),
        "tamper": tamper,
        "invariants": invariants,
    }
    db = out / "run.db"
    sealed = seal_bundle(db, "standalone_receipts", report, verdict, {
        "n_receipts": len(rows),
        "tamper_detection_rate": sum(tamper.values()) / max(1, len(tamper)),
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    (out / "per_receipt.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8"
    )
    print(json.dumps({
        "verdict": verdict, "n_receipts": len(rows), "n_cores": report["n_cores"],
        "tamper": tamper, "invariants": invariants,
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
