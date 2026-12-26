#!/usr/bin/env python3
"""TODO10 §10 N5 — Multi-step certified pipelines (CPU-only).

Runs three named exact-core chains through `organforge capability pipeline`,
exports chained receipts, verifies every chain offline with `organforge verify`,
and checks 100% tamper detection on chained step certificates.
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

from tools.t10_common import ROOT, seal_bundle


def _run(cmd: list[str]) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def _chains(n: int) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for i in range(n):
        out.append({
            "name": "convert_then_eval",
            "steps": [
                ("unit_convert", f"unit_convert value={10 + i * 7} from=km to=mi"),
                ("py_ast_eval", "py_ast_eval expr=({prev}) * 2 + 1"),
            ],
        })
        out.append({
            "name": "json_then_convert",
            "steps": [
                ("json_query", f"json_query path=payload.distance\njson: "
                               f'{{"payload": {{"distance": {120 + i * 13}}}}}'),
                ("unit_convert", "unit_convert value={prev} from=m to=km"),
            ],
        })
        day = 1 + (i % 28)
        out.append({
            "name": "extract_then_date",
            "steps": [
                ("regex_extract", f"regex_extract pattern=iso_date "
                                  f"text=meeting on 2025-03-{day:02d} at noon"),
                ("date_arith", "date_arith start={prev} op=add_days value=10"),
            ],
        })
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest",
                   default="artifacts/todo9/t9_11_expanded_cores/control_program_manifest.json")
    p.add_argument("--n-per-chain", type=int, default=10)
    p.add_argument("--output", default="artifacts/todo9/t9_13_certified_pipelines")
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
    receipts_dir = out / "receipts"
    if receipts_dir.exists():
        shutil.rmtree(receipts_dir)
    receipts_dir.mkdir(parents=True, exist_ok=True)

    rows = []
    for idx, chain in enumerate(_chains(a.n_per_chain)):
        rpath = receipts_dir / f"pipeline_{idx:03d}_{chain['name']}.json"
        cmd = [
            sys.executable, "-m", "organforge.cli.main", "capability", "pipeline",
            "--manifest", str(manifest_path), "--receipt-json", str(rpath),
        ]
        for core, template in chain["steps"]:
            cmd += ["--step", f"{core}|{template}"]
        rc, _ = _run(cmd)
        if rc != 0 or not rpath.exists():
            rows.append({"name": chain["name"], "export_ok": False, "verify_ok": False})
            continue
        vrc, _ = _run(["organforge", "verify", str(rpath)])
        receipt = json.loads(rpath.read_text(encoding="utf-8"))
        rows.append({
            "name": chain["name"], "export_ok": True, "verify_ok": vrc == 0,
            "n_steps": len(receipt.get("steps", [])),
            "certified": receipt.get("certified"), "answer": receipt.get("answer"),
        })

    # Chained tamper detection.
    valid = next((i for i, r in enumerate(rows) if r["verify_ok"]), None)
    tamper: dict[str, bool] = {}
    if valid is not None:
        base = json.loads((receipts_dir / f"pipeline_{valid:03d}_{rows[valid]['name']}.json")
                          .read_text(encoding="utf-8"))
        variants = {
            "step_answer_change": lambda d: d["steps"][0].update({"answer": "999999"}),
            "step_derivation_swap": lambda d: d["steps"][-1].update(
                {"derivation": "s0=0;answer:0"}),
            "step_core_spec_hash": lambda d: d["steps"][0].update(
                {"core_spec_sha256": "0" * 64}),
            "program_digest": lambda d: d.update({"program_digest": "1" * 64}),
            "receipt_sha256": lambda d: d.update({"receipt_sha256": "2" * 64}),
        }
        for name, mutate in variants.items():
            bad = copy.deepcopy(base)
            mutate(bad)
            tmp = Path(tempfile.mkdtemp(prefix="t10_pipeline_"))
            bad_path = tmp / "pipeline.json"
            bad_path.write_text(json.dumps(bad, sort_keys=True) + "\n", encoding="utf-8")
            tamper[name] = _run(["organforge", "verify", str(bad_path)])[0] != 0
            shutil.rmtree(tmp, ignore_errors=True)

    invariants = {
        "n_chains": len(rows) >= 30,
        "all_exported": all(r["export_ok"] for r in rows),
        "all_certified": all(r.get("certified") for r in rows),
        "all_offline_verified": all(r["verify_ok"] for r in rows),
        "all_two_step": all(r.get("n_steps") == 2 for r in rows),
        "tamper_detection_100pct": len(tamper) == 5 and all(tamper.values()),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report = {
        "format": "organforge-t10-certified-pipelines-v1",
        "verdict": verdict,
        "program_id": program.program_id,
        "program_digest": program.program_digest(),
        "chains": ["convert_then_eval", "json_then_convert", "extract_then_date"],
        "n_chains": len(rows),
        "tamper": tamper,
        "invariants": invariants,
    }
    db = out / "run.db"
    sealed = seal_bundle(db, "certified_pipelines", report, verdict, {
        "n_chains": len(rows),
        "tamper_detection_rate": sum(tamper.values()) / max(1, len(tamper)),
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    (out / "per_chain.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows), encoding="utf-8"
    )
    print(json.dumps({
        "verdict": verdict, "n_chains": len(rows), "tamper": tamper,
        "invariants": invariants,
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
