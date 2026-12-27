#!/usr/bin/env python3
"""T9_42 (TODO11 W18): external anchors, gossip/witness, key rotation/revocation."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from organforge.capability.anchors import (
    AnchorLog, WitnessNetwork, build_trust_root, verify_anchor_proof,
    verify_with_trust_root,
)
from organforge.capability.control_program import ControlProgramManifest
from organforge.capability.signing import generate_keypair, sign_manifest
from organforge.grounding.cpr import sha256_canonical
from tools.t10_common import seal_bundle, sha256_file

ART = ROOT / "artifacts" / "todo9"
OUT = ART / "t9_42_external_anchor_keys"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default=str(OUT))
    args = p.parse_args(argv)
    started = time.perf_counter()
    out = Path(args.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    prereg = out / "preregistration.md"
    if not prereg.exists():
        prereg.write_text(
            "# T9_42 pre-registration — portable trust: external anchors + keys\n\n"
            "- Signing-key rotation/revocation with trust-root snapshots;\n"
            "  rotated keys verify old receipts, revoked/expired/wrong rejected.\n"
            "- Anchor/gossip/witness adapters with inclusion proofs, equivocation\n"
            "  and rollback rejection; offline self-contained verification remains\n"
            "  authoritative (no DB/network).\n",
            encoding="utf-8",
        )
    prereg_sha = sha256_file(prereg)
    program = ControlProgramManifest.from_file(
        ART / "t9_41_pipeline_dag_adapters" / "control_program_manifest.json"
    )
    old_priv, _ = generate_keypair()
    new_priv, _ = generate_keypair()
    revoked_priv, _ = generate_keypair()
    stranger_priv, _ = generate_keypair()
    from organforge.capability.anchors import _key_doc
    old_doc = _key_doc(old_priv)
    new_doc = _key_doc(new_priv)
    revoked_doc = _key_doc(revoked_priv)
    root = build_trust_root(
        epoch=5, keys=[old_doc, new_doc, revoked_doc],
        revoked=[revoked_doc["key_id"]],
        retired={old_doc["key_id"]: 5},
    )
    root_path = out / "trust_root.json"
    root_path.write_text(json.dumps(root, indent=2, sort_keys=True) + "\n")
    sigs = {
        "old": sign_manifest(program, old_priv),
        "new": sign_manifest(program, new_priv),
        "revoked": sign_manifest(program, revoked_priv),
        "stranger": sign_manifest(program, stranger_priv),
    }
    key_results = {
        "old_at_epoch_2": verify_with_trust_root(
            program, sigs["old"], root, at_epoch=2),
        "old_at_epoch_5": verify_with_trust_root(
            program, sigs["old"], root, at_epoch=5),
        "new_at_epoch_5": verify_with_trust_root(
            program, sigs["new"], root, at_epoch=5),
        "revoked_at_epoch_2": verify_with_trust_root(
            program, sigs["revoked"], root, at_epoch=2),
        "stranger_at_epoch_2": verify_with_trust_root(
            program, sigs["stranger"], root, at_epoch=2),
    }
    # Tampered trust-root snapshot rejected.
    bad_root = json.loads(json.dumps(root))
    bad_root["keys"][0]["status"] = "revoked"
    tampered_root = verify_with_trust_root(program, sigs["new"], bad_root, at_epoch=5)

    # Anchor/gossip/witness simulation.
    receipt_payload = {
        "program_digest": program.program_digest(),
        "prereg_sha256": prereg_sha,
        "fixed_receipt": sha256_canonical({"probe": "t9_42"}),
    }
    anchors = [AnchorLog("anchor-a"), AnchorLog("anchor-b"), AnchorLog("witness-c")]
    proofs = []
    for anchor in anchors:
        proofs.append(anchor.append(receipt_payload))
    roots = [pr["root"] for pr in proofs]
    network = WitnessNetwork(anchors)
    observed = []
    for anchor, proof in zip(anchors, proofs):
        observed.append(network.observe(anchor.name, proof["log_index"], proof["root"]))
    quorum = network.quorum(roots[0], min_witnesses=2)
    proof_verify = [verify_anchor_proof(pr, expected_root=roots[0]) for pr in proofs]
    bad_proof = json.loads(json.dumps(proofs[0]))
    bad_proof["root"] = "0" * 64
    wrong_root_rejected = not verify_anchor_proof(
        bad_proof, expected_root=roots[0]
    )["verified"]
    tampered_inner = json.loads(json.dumps(proofs[0]))
    tampered_inner["proof"]["leaf_hash"] = "0" * 64
    tampered_proof_rejected = not verify_anchor_proof(
        tampered_inner, expected_root=roots[0]
    )["verified"]
    # Equivocation: same index, conflicting root.
    equiv = network.observe("anchor-a", 0, "f" * 64)
    # Rollback: lower index than max after advancing log.
    anchors[0].append({"later": 1})
    network.observe("anchor-a", 1, anchors[0].roots[-1])
    rollback = network.observe("anchor-a", 0, roots[0])
    alerts = [a["kind"] for a in network.alerts]

    (out / "anchor_proofs.json").write_text(
        json.dumps({
            "payload": receipt_payload,
            "proofs": proofs,
            "trust_root": root,
            "signatures": {k: v for k, v in sigs.items() if k != "stranger"},
        }, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )
    invariants = {
        "rotated_key_verifies_old_receipt": bool(key_results["old_at_epoch_2"]["verified"]),
        "new_key_verifies_current": bool(key_results["new_at_epoch_5"]["verified"]),
        "expired_rotated_key_rejected": not key_results["old_at_epoch_5"]["verified"],
        "revoked_key_rejected": not key_results["revoked_at_epoch_2"]["verified"],
        "wrong_key_rejected": not key_results["stranger_at_epoch_2"]["verified"],
        "tampered_trust_root_rejected": not tampered_root["verified"],
        "offline_anchor_proofs_verify": all(p["verified"] for p in proof_verify),
        "wrong_anchor_root_rejected": wrong_root_rejected,
        "tampered_anchor_proof_rejected": tampered_proof_rejected,
        "gossip_quorum_met": bool(quorum["quorum"]),
        "equivocation_rejected": not equiv["accepted"] and "equivocation" in alerts,
        "rollback_rejected": not rollback["accepted"] and "rollback" in alerts,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t11-external-anchor-keys-v1",
        "probe": "t9_42_external_anchor_keys",
        "verdict": verdict,
        "prereg_sha256": prereg_sha,
        "program_digest": program.program_digest(),
        "trust_root": {
            "path": str(root_path.relative_to(ROOT)),
            "sha256": sha256_file(root_path),
            "epoch": root["epoch"],
            "keys": [
                {"key_id": k["key_id"][:16], "status": k["status"],
                 "rotation_epoch": k.get("rotation_epoch")}
                for k in root["keys"]
            ],
        },
        "key_verification": key_results,
        "tampered_trust_root": tampered_root,
        "anchors": {
            "n_anchors": len(anchors),
            "roots": roots,
            "observations": observed,
            "proof_verification": proof_verify,
            "quorum": quorum,
            "wrong_root_rejected": wrong_root_rejected,
            "tampered_proof_rejected": tampered_proof_rejected,
            "equivocation": equiv,
            "rollback": rollback,
            "alerts": network.alerts,
        },
        "offline_only": True,
        "invariants": invariants,
        "cost": {"wall_time_s": time.perf_counter() - started,
                 "cpu_only": True, "joules": None},
    }
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    sealed = seal_bundle(out / "run.db", "t9_42_external_anchor_keys",
                         report, verdict, metrics={"anchors": len(anchors)})
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"verdict": verdict, "invariants": invariants},
                     indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
