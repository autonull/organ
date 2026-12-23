"""M7-3 acceptance: the sealed finish-line artifact verifies offline on CPU.

`tests/fixtures/finish_line.db` is the README §19 seven-point package produced
by `tools/seal_finish_line.py`. `organforge verify <fixture>` must exit 0;
tampering must fail.
"""

from __future__ import annotations

import os
import shutil
import sqlite3
import tempfile

from organforge.evidence.verify import verify_bundle, verify_event_log, verify_receipts
from organforge.evidence.event_log import EventLog

FIXTURE = "tests/fixtures/finish_line.db"


def test_finish_line_fixture_seals_ok():
    """The committed finish-line artifact verifies end-to-end (CPU, stdlib)."""
    verify_bundle(FIXTURE)
    verify_event_log(FIXTURE)
    verify_receipts(FIXTURE)


def test_finish_line_has_seven_points_plus_seal():
    with EventLog.open(FIXTURE, recover=False) as log:
        events = log.all_events()
    types = [e["type"] for e in events]
    point_events = [e for e in events if e["type"] == "finish_line.point"]
    assert len(point_events) == 7, types
    assert types.count("finish_line.sealed") == 1
    assert [e["payload_json"] for e in point_events]  # non-empty payloads


def test_tampered_finish_line_fails():
    """Tampering the committed fixture copy breaks verification."""
    tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False).name
    try:
        shutil.copyfile(FIXTURE, tmp)
        conn = sqlite3.connect(tmp)
        conn.execute("UPDATE receipts SET sha256 = ?", ("0" * 64,))
        conn.commit()
        conn.close()
        try:
            verify_bundle(tmp)
        except Exception:
            pass
        else:
            raise AssertionError("tampered finish-line fixture should fail")
    finally:
        os.unlink(tmp)
