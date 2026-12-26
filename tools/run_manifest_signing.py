#!/usr/bin/env python3
"""TODO10 W2 T3 — Detached Ed25519 manifest signing (CPU-only).

Uses the audited `cryptography` dependency to sign a manifest's
host-agnostic `program_digest`. Verifies valid signatures, rejects wrong keys,
tampered digests/signatures/public keys, serves signed manifests through
`WorkbenchService.serve_certified`, and proves serving refuses unsigned or
invalid signatures when policy requires a signature.
"""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import shutil
import subprocess
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.control_program import ControlProgramManifest
from organforge.capability.signing import (
    generate_keypair, private_key_from_seed, public_key_id, save_private_key,
    save_public_key, save_signature, sign_manifest, verify_manifest_signature,
)
from organforge.evidence.verify import verify_bundle
from organforge.grounding.cpr import verify_delegation_receipt
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace

from tools.t10_common import ROOT, eval_items, seal_bundle
from tools.t11_data import extra_items, ops_items


def _run(cmd: list[str], cwd: Path | None = None) -> tuple[int, str]:
    proc = subprocess.run(cmd, cwd=cwd or ROOT, text=True, capture_output=True)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def _tamper_signature(doc: dict[str, Any]) -> dict[str, Any]:
    bad = copy.deepcopy(doc)
    raw = bad["signature"]
    bad["signature"] = raw[:-2] + ("AA" if raw[-2:] != "AA" else "BB")
    return bad


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--manifest",
        default="artifacts/todo9/t9_16_ops_cores/control_program_manifest.json",
    )
    p.add_argument("--output", default="artifacts/todo9/t9_21_manifest_signing")
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    ws_dir = out / "workspace"
    if ws_dir.exists():
        shutil.rmtree(ws_dir)
    ws_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    manifest_path = Path(a.manifest)
    if not manifest_path.is_absolute():
        manifest_path = ROOT / manifest_path
    program = ControlProgramManifest.from_file(manifest_path)
    integrity = program.verify_integrity(ROOT)
    if not integrity["ok"]:
        raise RuntimeError(f"manifest integrity failed: {integrity}")

    seed = hashlib.sha256(b"organforge-t10-t3-manifest-signing-probe").digest()
    private_key = private_key_from_seed(seed)
    public_key = private_key.public_key()
    key_id = public_key_id(public_key)
    signature_doc = sign_manifest(program, private_key)
    signature_path = save_signature(
        signature_doc, out / "manifest_signature.json"
    )
    public_key_path = save_public_key(public_key, out / "public_key.pem")

    valid = verify_manifest_signature(program, signature_doc, public_key)
    wrong_key, _wrong_pub = generate_keypair()
    wrong_doc = sign_manifest(program, wrong_key)
    wrong_key_result = verify_manifest_signature(program, wrong_doc, public_key)
    tampered_digest_doc = {**signature_doc, "program_digest": "0" * 64}
    tampered_digest_result = verify_manifest_signature(
        program, tampered_digest_doc, public_key
    )
    tampered_program_raw = program.to_dict()
    tampered_program_raw["gate"] = {
        **tampered_program_raw["gate"], "own_task_recall_floor": 0.91,
    }
    tampered_program = ControlProgramManifest.from_dict(tampered_program_raw)
    tampered_manifest_result = verify_manifest_signature(
        tampered_program, signature_doc, public_key
    )
    tampered_sig_result = verify_manifest_signature(
        program, _tamper_signature(signature_doc), public_key
    )
    tampered_pub_doc = {**signature_doc, "public_key": signature_doc["public_key"][:-4] + "AAAA"}
    tampered_pub_result = verify_manifest_signature(
        program, tampered_pub_doc, public_key
    )

    tmp_key_dir = Path(tempfile.mkdtemp(prefix="t10_signing_key_"))
    save_private_key(private_key, tmp_key_dir / "private.pem")
    cli_sig_path = tmp_key_dir / "cli_signature.json"
    cli_sign_rc, _ = _run([
        sys.executable, "-m", "organforge.cli.main", "capability", "sign",
        "--manifest", str(manifest_path), "--key-file", str(tmp_key_dir / "private.pem"),
        "--signature-out", str(cli_sig_path),
    ])
    cli_sign_ok = False
    if cli_sign_rc == 0 and cli_sig_path.exists():
        cli_sign_ok = (
            json.loads(cli_sig_path.read_text(encoding="utf-8")) == signature_doc
        )
    shutil.rmtree(tmp_key_dir, ignore_errors=True)

    cli_verify_rc, _ = _run([
        sys.executable, "-m", "organforge.cli.main", "capability", "verify",
        "--manifest", str(manifest_path), "--base-dir", str(ROOT),
        "--signature", str(signature_path), "--public-key", str(public_key_path),
    ])
    cli_unsigned_rc, _ = _run([
        sys.executable, "-m", "organforge.cli.main", "capability", "verify",
        "--manifest", str(manifest_path), "--base-dir", str(ROOT),
        "--require-signature",
    ])

    items = (
        eval_items(1, seed=31)
        + extra_items(1, 31, heldout=True)
        + ops_items(1, 31, heldout=True)
    )
    assert {it["core"] for it in items} == set(program.core_refs)
    hfp = next(iter(program.host_fingerprints.values()), "")
    served_rows: list[dict[str, Any]] = []
    refused: dict[str, bool] = {}
    with Workspace(ws_dir) as workspace:
        svc = WorkbenchService(workspace=workspace)
        for it in items:
            rec = svc.serve_certified(
                program=program, core_id=it["core"], prompt=it["prompt"],
                derivation=it["derivation"], expected=it["gold_answer"],
                host_fingerprint=hfp, signature=signature_doc,
                public_key=public_key, require_signature=True,
            )
            offline = verify_delegation_receipt(
                rec, prompt=it["prompt"], derivation=it["derivation"],
                expected=it["gold_answer"], program_digest=program.program_digest(),
                host_fingerprint=hfp,
            )
            served_rows.append({
                "core": it["core"], "certified": bool(rec["certified"]),
                "wrong_certified": bool(
                    rec["certified"] and rec["answer"] != str(it["gold_answer"])
                ),
                "manifest_signature_key_id": rec.get("manifest_signature_key_id"),
                "offline_verified": bool(offline["verified"]),
                "receipt_sha256": rec["receipt_sha256"],
            })
        before = svc._conn.execute("SELECT COUNT(*) FROM receipts").fetchone()[0]
        for name, kwargs in {
            "unsigned": {},
            "wrong_key": {"signature": wrong_doc, "public_key": public_key},
            "tampered_signature": {
                "signature": _tamper_signature(signature_doc),
                "public_key": public_key,
            },
        }.items():
            try:
                svc.serve_certified(
                    program=program, core_id=items[0]["core"],
                    prompt=items[0]["prompt"], derivation=items[0]["derivation"],
                    expected=items[0]["gold_answer"], host_fingerprint=hfp,
                    require_signature=True, **kwargs,
                )
                refused[name] = False
            except PermissionError:
                refused[name] = True
        after = svc._conn.execute("SELECT COUNT(*) FROM receipts").fetchone()[0]
        refused["no_receipt_written_on_refusal"] = (before == after)

    db = ws_dir / "db.sqlite"
    verify_bundle(str(db))
    cli_db_rc, _ = _run(["organforge", "verify", str(db)])

    cli_serve_ws = out / "cli_workspace"
    if cli_serve_ws.exists():
        shutil.rmtree(cli_serve_ws)
    first = items[0]
    cli_serve_rc, _ = _run([
        sys.executable, "-m", "organforge.cli.main", "capability", "serve",
        "--manifest", str(manifest_path), "--core", first["core"],
        "--prompt", first["prompt"], "--derivation", first["derivation"],
        "--expected", first["gold_answer"], "--workspace", str(cli_serve_ws),
        "--signature", str(signature_path), "--public-key", str(public_key_path),
        "--require-signature",
    ])
    cli_refuse_rc, _ = _run([
        sys.executable, "-m", "organforge.cli.main", "capability", "serve",
        "--manifest", str(manifest_path), "--core", first["core"],
        "--prompt", first["prompt"], "--derivation", first["derivation"],
        "--expected", first["gold_answer"], "--workspace", str(cli_serve_ws),
        "--require-signature",
    ])

    invariants = {
        "crypto_dependency_available": True,
        "valid_signature_verified": bool(valid["verified"])
        and valid.get("key_id") == key_id
        and valid.get("key_pinned") is True,
        "wrong_key_rejected": not wrong_key_result["verified"],
        "tampered_digest_rejected": not tampered_digest_result["verified"],
        "tampered_manifest_rejected": not tampered_manifest_result["verified"],
        "tampered_signature_rejected": not tampered_sig_result["verified"],
        "tampered_public_key_rejected": not tampered_pub_result["verified"],
        "signed_serve_all_12_cores": (
            len(served_rows) == len(items)
            and all(r["certified"] and r["offline_verified"] for r in served_rows)
            and all(r["manifest_signature_key_id"] == key_id for r in served_rows)
            and all(r["wrong_certified"] is False for r in served_rows)
        ),
        "serving_refuses_unsigned_or_invalid_when_required": all(refused.values()),
        "workspace_db_offline_verify": cli_db_rc == 0,
        "cli_sign_matches": cli_sign_ok,
        "cli_verify_accepts_valid_signature": cli_verify_rc == 0,
        "cli_verify_refuses_missing_when_required": cli_unsigned_rc != 0,
        "cli_serve_accepts_signed": cli_serve_rc == 0,
        "cli_serve_refuses_unsigned_when_required": cli_refuse_rc != 0,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-manifest-signing-v1",
        "verdict": verdict,
        "program_id": program.program_id,
        "program_digest": program.program_digest(),
        "manifest": str(manifest_path.relative_to(ROOT)),
        "algorithm": signature_doc["algorithm"],
        "key_id": key_id,
        "key_pinned": True,
        "crypto_dependency": "cryptography",
        "signature_path": str((out / "manifest_signature.json").relative_to(ROOT)),
        "public_key_path": str((out / "public_key.pem").relative_to(ROOT)),
        "n_signed_served": len(served_rows),
        "served": served_rows,
        "checks": {
            "valid": valid,
            "wrong_key": wrong_key_result,
            "tampered_digest": tampered_digest_result,
            "tampered_manifest": tampered_manifest_result,
            "tampered_signature": tampered_sig_result,
            "tampered_public_key": tampered_pub_result,
        },
        "refused": refused,
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    db_run = out / "run.db"
    sealed = seal_bundle(db_run, "manifest_signing", report, verdict, {
        "n_signed_served": len(served_rows),
        "key_pinned": 1.0,
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "verdict": verdict, "n_signed_served": len(served_rows),
        "key_id": key_id, "invariants": invariants,
        "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
