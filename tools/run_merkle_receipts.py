#!/usr/bin/env python3
"""TODO10 W2 T2 — Merkle transparency receipts (CPU-only).

Serves certified receipts across all 12 exact cores, exports self-contained
receipts with Merkle inclusion proofs, verifies every proof offline with no
database, checks the workspace receipt-store and event-log Merkle roots, and
runs a tamper suite over root, leaf, index, tree-size, proof-hash, proof-side,
proof-truncation, swapped-proof, and payload mutations.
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
from organforge.evidence.event_log import EventLog
from organforge.evidence.merkle import verify_proof_document
from organforge.evidence.receipts import receipt_merkle_root
from organforge.evidence.verify import (
    verify_bundle, verify_event_merkle_block, verify_merkle_proof_block,
    verify_standalone_receipt,
)

from tools.t10_common import ROOT, eval_items, seal_bundle
from tools.t11_data import extra_items, ops_items


def _run(cmd: list[str], cwd: Path | None = None) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=cwd or ROOT, text=True, capture_output=True)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def _mutate_and_verify_cli(base: dict[str, Any], mutate, tmp_root: Path) -> bool:
    bad = copy.deepcopy(base)
    mutate(bad)
    tmp = Path(tempfile.mkdtemp(prefix="t10_merkle_", dir=tmp_root))
    path = tmp / "receipt.json"
    path.write_text(json.dumps(bad, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    rc, _ = _run(["organforge", "verify", str(path)], cwd=tmp)
    shutil.rmtree(tmp, ignore_errors=True)
    return rc != 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--manifest",
        default="artifacts/todo9/t9_16_ops_cores/control_program_manifest.json",
    )
    p.add_argument("--per-core", type=int, default=2)
    p.add_argument("--output", default="artifacts/todo9/t9_19_merkle_receipts")
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    receipts_dir = out / "receipts"
    ws_dir = out / "workspace"
    for d in (receipts_dir, ws_dir):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
    manifest_path = Path(a.manifest)
    if not manifest_path.is_absolute():
        manifest_path = ROOT / manifest_path
    program = ControlProgramManifest.from_file(manifest_path)
    integrity = program.verify_integrity(ROOT)
    if not integrity["ok"]:
        raise RuntimeError(f"manifest integrity failed: {integrity}")
    items = (
        eval_items(a.per_core, seed=21)
        + extra_items(a.per_core, 21, heldout=True)
        + ops_items(a.per_core, 21, heldout=True)
    )
    assert {it["core"] for it in items} == set(program.core_refs)

    rows: list[dict[str, Any]] = []
    valid_paths: list[Path] = []
    for index, it in enumerate(items):
        rpath = receipts_dir / f"receipt_{index:02d}_{it['core']}.json"
        rc, text = _run([
            sys.executable, "-m", "organforge.cli.main", "capability", "serve",
            "--manifest", str(manifest_path), "--core", it["core"],
            "--prompt", it["prompt"], "--derivation", it["derivation"],
            "--expected", it["gold_answer"], "--workspace", str(ws_dir),
            "--receipt-json", str(rpath),
        ])
        if rc != 0 or not rpath.exists():
            rows.append({
                "core": it["core"], "export_ok": False, "certified": False,
                "verify_ok": False, "merkle_present": False,
                "merkle_verified": False, "error": text[-300:],
            })
            continue
        receipt = json.loads(rpath.read_text(encoding="utf-8"))
        merkle_block = receipt.get("merkle")
        if isinstance(merkle_block, dict):
            if merkle_block.get("format") == "organforge-event-merkle-receipt-v1":
                merkle_ok = bool(
                    verify_event_merkle_block(receipt, merkle_block)["verified"]
                )
            else:
                merkle_ok = bool(
                    verify_merkle_proof_block(
                        merkle_block, str(receipt.get("receipt_sha256", ""))
                    )["verified"]
                )
        else:
            merkle_ok = False
        try:
            py_ok = bool(verify_standalone_receipt(rpath)["verified"])
        except Exception:  # noqa: BLE001
            py_ok = False
        tmp = Path(tempfile.mkdtemp(prefix="t10_merkle_nodb_"))
        copied = tmp / "receipt.json"
        shutil.copyfile(rpath, copied)
        cli_rc, _ = _run(["organforge", "verify", str(copied)], cwd=tmp)
        shutil.rmtree(tmp, ignore_errors=True)
        rows.append({
            "core": it["core"], "source": it["source"], "export_ok": True,
            "certified": bool(receipt.get("certified")),
            "verify_ok": bool(py_ok and cli_rc == 0),
            "merkle_present": isinstance(merkle_block, dict),
            "merkle_verified": merkle_ok,
            "tree_size": merkle_block.get("tree_size") if isinstance(merkle_block, dict) else None,
            "leaf_index": merkle_block.get("leaf_index") if isinstance(merkle_block, dict) else None,
            "proof_len": len(merkle_block.get("proof", [])) if isinstance(merkle_block, dict) else 0,
        })
        if py_ok and cli_rc == 0:
            valid_paths.append(rpath)

    db = ws_dir / "db.sqlite"
    verify_bundle(str(db))
    ws_cli_rc, _ = _run(["organforge", "verify", str(db)])
    import sqlite3

    conn = sqlite3.connect(str(db))
    try:
        store_root = receipt_merkle_root(conn)
    finally:
        conn.close()
    with EventLog.open(str(db)) as log:
        event_root = log.merkle_root()
        events = log.all_events()
        event_proofs_ok = True
        for seq in range(1, len(events) + 1):
            proof = log.merkle_proof(seq)
            res = verify_proof_document(proof, expected_leaf_value=proof["event_hash"])
            event_proofs_ok = event_proofs_ok and bool(res["verified"])

    tamper: dict[str, bool] = {}
    if valid_paths:
        base_path = max(
            valid_paths,
            key=lambda p: len(json.loads(p.read_text(encoding="utf-8")).get(
                "merkle", {}).get("proof", [])),
        )
        base = json.loads(base_path.read_text(encoding="utf-8"))
        other_path = next(p for p in valid_paths if p != base_path)
        other_merkle = json.loads(other_path.read_text(encoding="utf-8")).get("merkle")
        tmp_root = Path(tempfile.mkdtemp(prefix="t10_merkle_mut_"))

        def flip_hash(block: dict[str, Any], key: str) -> None:
            block[key] = ("1" if block.get(key) != "1" * 64 else "2") * 64

        variants = {
            "root_tamper": lambda d: flip_hash(d["merkle"], "root"),
            "leaf_hash_tamper": lambda d: flip_hash(d["merkle"], "leaf_hash"),
            "payload_binding_tamper": lambda d: d["merkle"].update(
                {"payload_sha256": "0" * 64}
            ),
            "proof_hash_tamper": lambda d: d["merkle"]["proof"][0].update(
                {"hash": "3" * 64}
            ),
            "proof_side_tamper": lambda d: d["merkle"]["proof"][0].update({
                "side": "left" if d["merkle"]["proof"][0]["side"] == "right" else "right"
            }),
            "proof_truncate": lambda d: d["merkle"]["proof"].pop(),
            "leaf_index_tamper": lambda d: d["merkle"].update({
                "leaf_index": (d["merkle"]["leaf_index"] + 1) % d["merkle"]["tree_size"]
            }),
            "tree_size_tamper": lambda d: d["merkle"].update({
                "tree_size": d["merkle"]["tree_size"] + 1
            }),
            "merkle_swap": lambda d: d.update({"merkle": other_merkle}),
            "prev_hash_tamper": lambda d: flip_hash(d["merkle"], "prev_hash"),
            "payload_tamper": lambda d: d.update({"prompt": d["prompt"] + " tampered"}),
        }
        for name, mutate in variants.items():
            tamper[name] = _mutate_and_verify_cli(base, mutate, tmp_root)
        shutil.rmtree(tmp_root, ignore_errors=True)

    invariants = {
        "all_exported": all(r["export_ok"] for r in rows) and len(rows) == len(items),
        "all_certified": all(r["certified"] for r in rows),
        "all_offline_verified_no_db": all(r["verify_ok"] for r in rows),
        "all_merkle_proofs_present_and_valid": all(
            r["merkle_present"] and r["merkle_verified"] for r in rows
        ),
        "workspace_db_offline_verify": ws_cli_rc == 0,
        "event_log_merkle_proofs_verify": event_proofs_ok and len(events) > 0,
        "receipt_store_merkle_root_recorded": len(store_root) == 64 and len(event_root) == 64,
        "tamper_detection_100pct": len(tamper) == 11 and all(tamper.values()),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-merkle-receipts-v1",
        "verdict": verdict,
        "program_id": program.program_id,
        "program_digest": program.program_digest(),
        "manifest": str(manifest_path.relative_to(ROOT)),
        "n_receipts": len(rows),
        "n_cores": len({r["core"] for r in rows}),
        "cores": sorted({r["core"] for r in rows}),
        "max_tree_size": max((r["tree_size"] or 0 for r in rows), default=0),
        "max_proof_length": max((r["proof_len"] for r in rows), default=0),
        "receipt_store_merkle_root": store_root,
        "event_log_merkle_root": event_root,
        "event_log_events": len(events),
        "tamper": tamper,
        "invariants": invariants,
    }
    db_run = out / "run.db"
    sealed = seal_bundle(db_run, "merkle_receipts", report, verdict, {
        "n_receipts": len(rows),
        "tamper_detection_rate": sum(tamper.values()) / max(1, len(tamper)),
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (out / "per_receipt.jsonl").write_text(
        "".join(json.dumps(r, sort_keys=True) + "\n" for r in rows),
        encoding="utf-8",
    )
    print(json.dumps({
        "verdict": verdict, "n_receipts": len(rows), "n_cores": report["n_cores"],
        "tamper": tamper, "invariants": invariants,
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
