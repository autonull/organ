"""Pure-stdlib CPU verifier (README §8.5; TODO M0-4).

`organforge verify` implementation: re-checks receipt hashes, gates,
invariants, replays nine-field payloads, and verifies the event-log chain.
Zero training dependencies. Exits nonzero on any failure.
"""

from __future__ import annotations

import json
import sqlite3
import sys
from pathlib import Path
from typing import Any

from organforge.bus.schemas import Receipt
from organforge.evidence.event_log import EventLog, ChainError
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


def verify_standalone_receipt(path: str | Path) -> dict[str, Any]:
    """Offline-verify a self-contained receipt JSON with no database.

    The receipt embeds prompt, derivation, expected answer, and all hashes;
    `receipt_sha256` binds the canonical payload. Any tamper is detected by
    re-running the exact-core certifier and hash checks.
    """
    root = str(Path(__file__).resolve().parents[2])
    if root not in sys.path:
        sys.path.insert(0, root)
    from organforge.capability.pipeline import verify_pipeline_receipt
    from organforge.grounding.cpr import sha256_canonical, verify_delegation_receipt

    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if raw.get("format") == "organforge-pipeline-receipt-v1":
        res = verify_pipeline_receipt(raw)
        if not res["verified"]:
            raise ReceiptError(f"pipeline receipt verification failed: {res['reason']} "
                               f"checks={res['checks']}")
        return res
    expected_sha = raw.get("receipt_sha256")
    payload = {k: v for k, v in raw.items() if k not in ("receipt_sha256", "payload_sha256")}
    if expected_sha != sha256_canonical(payload):
        raise ReceiptError("standalone receipt sha256 mismatch (tampered payload)")
    result = verify_delegation_receipt(
        raw, prompt=raw.get("prompt", ""), derivation=raw.get("derivation", ""),
        expected=raw.get("expected"), program_digest=raw.get("program_digest"),
        host_fingerprint=raw.get("host_fingerprint"),
    )
    if not result["verified"]:
        raise ReceiptError(f"standalone receipt verification failed: {result['reason']} "
                           f"checks={result['checks']}")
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

__all__ = ["verify_bundle", "verify_event_log", "verify_receipts", "main"]
