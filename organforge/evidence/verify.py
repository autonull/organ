"""Pure-stdlib CPU verifier (README §8.5; TODO M0-4; TODO10 W2 T2).

`organforge verify` implementation: re-checks receipt hashes, gates,
invariants, replays nine-field payloads, verifies optional Merkle inclusion
proofs, and verifies the event-log chain.
Zero training dependencies. Exits nonzero on any failure.
"""

from __future__ import annotations

import hashlib
import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

from organforge.bus.schemas import Receipt, canonical
from organforge.evidence.event_log import EventLog, ChainError
from organforge.evidence.merkle import hash_leaf, verify_proof
from organforge.evidence.receipts import verify_receipts_table, ReceiptError


def verify_event_log(path: str) -> None:
    """Verify the event-log chain at *path*. Raises ChainError on break."""
    with EventLog.open(path, recover=False) as log:
        report = log.verify_chain()
        if not report.valid:
            raise ChainError(report.message)


def verify_receipts(path: str) -> None:
    """Verify every stored receipt in the database at *path."""
    conn = sqlite3.connect(path)
    try:
        verify_receipts_table(conn)
    finally:
        conn.close()


def verify_bundle(path: str) -> None:
    """Full verify of an OrganForge bundle: event log + receipts.

    Raises ChainError / ReceiptError on the first problem. Exits nonzero
    when called from main().
    """
    verify_event_log(path)
    verify_receipts(path)


def verify_merkle_proof_block(merkle_block: dict[str, Any],
                              receipt_sha256: str) -> dict[str, Any]:
    """Offline-verify a receipt's Merkle inclusion proof block."""
    checks: dict[str, bool] = {}
    if not isinstance(merkle_block, dict):
        return {"verified": False, "reason": "malformed_merkle_block", "checks": {}}
    checks["format"] = merkle_block.get("format") == "organforge-receipt-merkle-v1"
    checks["receipt_sha256"] = merkle_block.get("receipt_sha256") == receipt_sha256
    leaf_hash = merkle_block.get("leaf_hash")
    checks["leaf_hash"] = bool(
        isinstance(leaf_hash, str) and leaf_hash == hash_leaf(receipt_sha256)
    )
    leaf_index = merkle_block.get("leaf_index")
    tree_size = merkle_block.get("tree_size")
    proof = merkle_block.get("proof")
    root = merkle_block.get("root")
    checks["inclusion"] = bool(
        isinstance(leaf_hash, str)
        and isinstance(root, str)
        and isinstance(proof, list)
        and isinstance(leaf_index, int)
        and isinstance(tree_size, int)
        and verify_proof(leaf_hash, proof, root, leaf_index, tree_size)
    )
    verified = all(checks.values())
    return {
        "verified": verified,
        "reason": "merkle_proof_verified" if verified else "merkle_proof_tampered",
        "checks": checks,
    }


def verify_event_merkle_block(raw: dict[str, Any],
                              block: dict[str, Any]) -> dict[str, Any]:
    """Verify a standalone receipt bound to an EventLog Merkle inclusion proof."""
    checks: dict[str, bool] = {}
    if not isinstance(block, dict):
        return {"verified": False, "reason": "malformed_merkle_block", "checks": {}}
    checks["format"] = block.get("format") == "organforge-event-merkle-receipt-v1"
    service_payload = {
        k: v for k, v in raw.items()
        if k not in ("prompt", "derivation", "receipt_sha256", "payload_sha256", "merkle")
    }
    payload_sha = hashlib.sha256(
        json.dumps(
            service_payload, sort_keys=True, separators=(",", ":"), ensure_ascii=False
        ).encode()
    ).hexdigest()
    checks["payload_sha256"] = block.get("payload_sha256") == payload_sha
    event_payload = {**service_payload, "payload_sha256": payload_sha}
    payload_json = canonical(event_payload)
    prev_hash = block.get("prev_hash")
    event_type = block.get("event_type")
    event_hash = None
    if isinstance(prev_hash, str) and isinstance(event_type, str):
        event_hash = hashlib.sha256(
            f"{prev_hash}|{event_type}|{payload_json}".encode("utf-8")
        ).hexdigest()
    checks["event_hash"] = bool(
        event_hash is not None
        and block.get("event_hash") == event_hash
        and block.get("leaf_value") == event_hash
    )
    leaf_hash = block.get("leaf_hash")
    checks["leaf_hash"] = bool(
        event_hash is not None and leaf_hash == hash_leaf(event_hash)
    )
    leaf_index = block.get("leaf_index")
    tree_size = block.get("tree_size")
    proof = block.get("proof")
    root = block.get("root")
    checks["inclusion"] = bool(
        isinstance(leaf_hash, str)
        and isinstance(root, str)
        and isinstance(proof, list)
        and isinstance(leaf_index, int)
        and isinstance(tree_size, int)
        and verify_proof(leaf_hash, proof, root, leaf_index, tree_size)
    )
    verified = all(checks.values())
    return {
        "verified": verified,
        "reason": "merkle_proof_verified" if verified else "merkle_proof_tampered",
        "checks": checks,
    }


def verify_standalone_receipt(path: str | Path) -> dict[str, Any]:
    """Offline-verify a self-contained receipt JSON with no database.

    The receipt embeds prompt, derivation, expected answer, and all hashes;
    `receipt_sha256` binds the canonical payload. Any tamper is detected by
    re-running the exact-core certifier and hash checks. If a Merkle inclusion
    proof block is present, it is verified offline as well.
    """
    root = str(Path(__file__).resolve().parents[2])
    if root not in sys.path:
        sys.path.insert(0, root)
    from organforge.capability.pipeline import verify_pipeline_receipt
    from organforge.grounding.cpr import sha256_canonical, verify_delegation_receipt

    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if raw.get("format") in {
        "organforge-pipeline-receipt-v1", "organforge-pipeline-receipt-v2"
    }:
        res = verify_pipeline_receipt(raw)
        if not res["verified"]:
            raise ReceiptError(f"pipeline receipt verification failed: {res['reason']} "
                               f"checks={res['checks']}")
        return res
    expected_sha = raw.get("receipt_sha256")
    payload = {
        k: v for k, v in raw.items()
        if k not in ("receipt_sha256", "payload_sha256", "merkle")
    }
    if expected_sha != sha256_canonical(payload):
        raise ReceiptError("standalone receipt sha256 mismatch (tampered payload)")
    merkle_result = None
    if "merkle" in raw:
        block = raw["merkle"]
        if (
            isinstance(block, dict)
            and block.get("format") == "organforge-event-merkle-receipt-v1"
        ):
            merkle_result = verify_event_merkle_block(raw, block)
        else:
            merkle_result = verify_merkle_proof_block(block, str(expected_sha))
        if not merkle_result["verified"]:
            raise ReceiptError(
                f"standalone receipt merkle proof failed: {merkle_result['reason']} "
                f"checks={merkle_result['checks']}"
            )
    result = verify_delegation_receipt(
        raw, prompt=raw.get("prompt", ""), derivation=raw.get("derivation", ""),
        expected=raw.get("expected"), program_digest=raw.get("program_digest"),
        host_fingerprint=raw.get("host_fingerprint"),
    )
    if not result["verified"]:
        raise ReceiptError(f"standalone receipt verification failed: {result['reason']} "
                           f"checks={result['checks']}")
    if merkle_result is not None:
        result = {**result, "merkle": merkle_result}
    return result


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    if argv and (argv[0] == "--receipt" or argv[0].endswith(".json")):
        path = argv[1] if argv[0] == "--receipt" else argv[0]
        try:
            verify_standalone_receipt(path)
        except (ChainError, ReceiptError, ValueError, OSError, KeyError) as exc:
            print(f"organforge verify: FAIL — {exc}", file=sys.stderr)
            return 1
        print(f"organforge verify: OK — standalone receipt at {path!r}")
        return 0
    if not argv:
        # Respond with exit 0 when invoked bare (M0-1: every subcommand
        # responds); a BUNDLE_PATH is required to actually verify.
        print(
            "organforge verify: stub — pass BUNDLE_PATH to verify a bundle "
            "(see TODO1.md M0-4)"
        )
        return 0
    path = argv[0]
    try:
        verify_bundle(path)
    except (ChainError, ReceiptError) as exc:
        print(f"organforge verify: FAIL — {exc}", file=sys.stderr)
        return 1
    print(f"organforge verify: OK — sealed bundle at {path!r}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "verify_bundle", "verify_event_log", "verify_event_merkle_block",
    "verify_merkle_proof_block", "verify_receipts", "verify_standalone_receipt",
    "main",
]
