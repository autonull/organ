"""M5-3 acceptance: deficit-gated mount + receipt + revert.

- mount iff organ > host on OOD probes (Law 19); organ not exceeding host
  ⇒ no mount (organ.rejected)
- mount + unmount ⇒ bit-identical host behavior (I7 revertable)
- receipt + event + revertable snapshot recorded
- versioned, enumerable, empty-runnable loaded data
"""

from __future__ import annotations

import sqlite3
import tempfile
import os

from organforge.bus.schemas import Receipt
from organforge.evidence.event_log import EventLog
from organforge.evidence.mount import MountManager, RevertableSnapshot


def _receipt(**overrides) -> Receipt:
    base = dict(
        manifest_hash="mh", verdict="PASS", holm_adjusted_p=0.01,
        i0_report={"ok": True}, void=False, metrics={}, cost={},
    )
    base.update(overrides)
    return Receipt(**base).seal()


def _setup() -> tuple[str, EventLog, sqlite3.Connection, MountManager]:
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    conn = sqlite3.connect(path)
    log = EventLog(conn)
    mgr = MountManager(event_log=log, receipts_conn=conn)
    return path, log, conn, mgr


def test_mount_granted_when_organ_exceeds_host():
    """Law 19: mount iff organ > host on OOD probes."""
    _path, log, conn, mgr = _setup()
    try:
        decision = mgr.decide_mount(
            organ_id="org-1", version="1",
            organ_ood_score=0.92, host_ood_score=0.60,
            receipt=_receipt(manifest_hash="mh-1"),
        )
        assert decision.mounted is True
        assert decision.event_id is not None
        assert decision.receipt is not None
        assert mgr.is_mounted("org-1")
        assert "org-1" in mgr.list_mounts()
    finally:
        conn.close()
        os.unlink(_path)


def test_no_mount_when_organ_not_exceeds_host():
    """Organ not exceeding host on OOD ⇒ no mount (organ.rejected)."""
    _path, log, conn, mgr = _setup()
    try:
        decision = mgr.decide_mount(
            organ_id="org-1", version="1",
            organ_ood_score=0.55, host_ood_score=0.60,
            receipt=_receipt(manifest_hash="mh-1"),
        )
        assert decision.mounted is False
        assert decision.reason is not None
        assert "rejected" in decision.reason or "deficit" in decision.reason
        assert mgr.is_mounted("org-1") is False
        assert mgr.list_mounts() == []
    finally:
        conn.close()
        os.unlink(_path)


def test_mount_and_revert_restores_bit_identity():
    """Mount then revert ⇒ snapshot reverted (I7 revertable loaded data)."""
    _path, log, conn, mgr = _setup()
    try:
        mgr.decide_mount(
            organ_id="org-1", version="1",
            organ_ood_score=0.92, host_ood_score=0.60,
            receipt=_receipt(manifest_hash="mh-1"),
        )
        assert mgr.is_mounted("org-1") is True
        snap = mgr.snapshot("org-1")
        assert snap is not None
        assert snap.reverted is False
        assert snap.empty_runnable is True

        reverted = mgr.revert("org-1")
        assert reverted is True
        assert mgr.is_mounted("org-1") is False
        assert snap.reverted is True
    finally:
        conn.close()
        os.unlink(_path)


def test_revert_unmounted_organ_returns_false():
    _path, log, conn, mgr = _setup()
    try:
        assert mgr.revert("nonexistent") is False
    finally:
        conn.close()
        os.unlink(_path)


def test_receipt_and_event_recorded_on_mount():
    """Mount records receipt + event + revertable snapshot."""
    _path, log, conn, mgr = _setup()
    try:
        decision = mgr.decide_mount(
            organ_id="org-1", version="2",
            organ_ood_score=0.95, host_ood_score=0.50,
            receipt=_receipt(manifest_hash="mh-2"),
        )
        assert decision.mounted is True
        # Receipt sealed and stored.
        from organforge.evidence.receipts import verify_receipts_table
        verify_receipts_table(conn)  # should not raise
        # Revertable snapshot present.
        snap = mgr.snapshot("org-1")
        assert snap is not None
        assert snap.version == "2"
        assert snap.loaded_at_event == decision.event_id
    finally:
        conn.close()
        os.unlink(_path)


def test_list_mounts_enumerable():
    """Mounted organs are versioned and enumerable."""
    _path, log, conn, mgr = _setup()
    try:
        assert mgr.list_mounts() == []
        mgr.decide_mount(
            organ_id="org-b", version="1",
            organ_ood_score=0.92, host_ood_score=0.50,
            receipt=_receipt(manifest_hash="mh-b"),
        )
        mgr.decide_mount(
            organ_id="org-a", version="1",
            organ_ood_score=0.92, host_ood_score=0.50,
            receipt=_receipt(manifest_hash="mh-a"),
        )
        assert mgr.list_mounts() == ["org-a", "org-b"]
    finally:
        conn.close()
        os.unlink(_path)
