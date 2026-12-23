"""Pure-stdlib CPU verifier (README §8.5; TODO M0-4).

`organforge verify` implementation: re-checks receipt hashes, gates,
invariants, replays nine-field payloads, and verifies the event-log chain.
Zero training dependencies. Exits nonzero on any failure.
"""

from __future__ import annotations

import sqlite3
import sys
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


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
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
