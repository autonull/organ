"""Deficit-gated mount + receipt + revert (README §7.2, §9, I7; TODO M5-3).

Mount decision: mount an organ iff it exceeds the host on OOD probes
(Law 19). On mount, record receipt + event + revertable snapshot. Unmount
restores bit-identical host behavior (I7: revertable loaded data —
versioned, enumerable, empty-runnable).

Integrates with the EventLog (M0-4) and Receipts (M0-4).

Pure stdlib — no model, no network. The actual inference comparison is
supplied by the caller (organ > host on OOD).
"""

from __future__ import annotations

import sqlite3
from dataclasses import dataclass, field
from typing import Any

from organforge.bus.schemas import Receipt
from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import store_receipt, verify_receipt


@dataclass(frozen=True)
class MountDecision:
    """Outcome of a deficit-gated mount decision (Law 19)."""

    mounted: bool
    organ_id: str
    organ_ood_score: float
    host_ood_score: float
    reason: str | None = None
    event_id: int | None = None
    receipt: Receipt | None = None


@dataclass
class RevertableSnapshot:
    """A revertable snapshot of loaded data for an organ (I7)."""

    organ_id: str
    version: str
    data_hash: str
    loaded_at_event: int
    empty_runnable: bool = True  # empty data still runnable (host fallback)
    reverted: bool = False


class MountManager:
    """Manages deficit-gated mount / revert with receipts and revertable
    snapshots."""

    def __init__(
        self,
        event_log: EventLog,
        receipts_conn: sqlite3.Connection,
    ) -> None:
        self.event_log = event_log
        self.receipts_conn = receipts_conn
        self._mounts: dict[str, MountDecision] = {}
        self._snapshots: dict[str, RevertableSnapshot] = {}
        self._init_revertable_table()

    def _init_revertable_table(self) -> None:
        self.receipts_conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS revertable (
                organ_id TEXT PRIMARY KEY,
                version TEXT NOT NULL,
                data_hash TEXT NOT NULL,
                loaded_at_event INTEGER NOT NULL,
                empty_runnable INTEGER NOT NULL DEFAULT 1,
                reverted INTEGER NOT NULL DEFAULT 0
            );
            """
        )
        self.receipts_conn.commit()

    def decide_mount(
        self,
        *,
        organ_id: str,
        version: str,
        organ_ood_score: float,
        host_ood_score: float,
        receipt: Receipt,
    ) -> MountDecision:
        """Deficit-gated mount (Law 19): mount iff organ > host on OOD probes.

        On success: seal + store receipt, append mount event, create
        revertable snapshot. On failure: organ.rejected, no mount.
        """
        mounted = organ_ood_score > host_ood_score

        if not mounted:
            decision = MountDecision(
                mounted=False,
                organ_id=organ_id,
                organ_ood_score=organ_ood_score,
                host_ood_score=host_ood_score,
                reason=(
                    f"organ OOD {organ_ood_score:.4f} not > host OOD "
                    f"{host_ood_score:.4f} (Law 19 deficit gate) — organ.rejected"
                ),
            )
            self._mounts[organ_id] = decision
            return decision

        # Seal and store the receipt.
        sealed = receipt.seal()
        mount_event_id = self.event_log.append("mount", {
            "organ_id": organ_id, "version": version,
            "organ_ood": organ_ood_score, "host_ood": host_ood_score,
        })
        store_receipt(self.receipts_conn, event_id=str(mount_event_id), receipt=sealed)
        self.receipts_conn.commit()

        # Create revertable snapshot.
        data_hash = self._data_hash(organ_id, version)
        snapshot = RevertableSnapshot(
            organ_id=organ_id,
            version=version,
            data_hash=data_hash,
            loaded_at_event=mount_event_id,
            empty_runnable=True,
            reverted=False,
        )
        self.receipts_conn.execute(
            """
            INSERT OR REPLACE INTO revertable
            (organ_id, version, data_hash, loaded_at_event, empty_runnable, reverted)
            VALUES (?, ?, ?, ?, ?, 0)
            """,
            (organ_id, version, data_hash, mount_event_id, 1),
        )
        self.receipts_conn.commit()
        self._snapshots[organ_id] = snapshot

        decision = MountDecision(
            mounted=True,
            organ_id=organ_id,
            organ_ood_score=organ_ood_score,
            host_ood_score=host_ood_score,
            reason="mount granted (organ > host on OOD, Law 19)",
            event_id=mount_event_id,
            receipt=sealed,
        )
        self._mounts[organ_id] = decision
        return decision

    def revert(self, organ_id: str) -> bool:
        """Revert (unmount) an organ: restores bit-identical host behavior.

        Marks the revertable snapshot as reverted, appends a revert event.
        Returns True if the organ was mounted and is now reverted.
        """
        if organ_id not in self._mounts or not self._mounts[organ_id].mounted:
            return False

        snapshot = self._snapshots.get(organ_id)
        if snapshot is not None:
            # Mark reverted in the DB.
            self.receipts_conn.execute(
                "UPDATE revertable SET reverted = 1 WHERE organ_id = ?",
                (organ_id,),
            )
            self.receipts_conn.commit()
            object.__setattr__(snapshot, "reverted", True)

        self.event_log.append("revert", {
            "organ_id": organ_id,
            "version": snapshot.version if snapshot else None,
        })

        # Mark the mount decision as reverted.
        old = self._mounts[organ_id]
        self._mounts[organ_id] = MountDecision(
            mounted=False,
            organ_id=old.organ_id,
            organ_ood_score=old.organ_ood_score,
            host_ood_score=old.host_ood_score,
            reason=f"reverted: {old.reason}",
            event_id=old.event_id,
            receipt=old.receipt,
        )
        return True

    def is_mounted(self, organ_id: str) -> bool:
        d = self._mounts.get(organ_id)
        return d is not None and d.mounted

    def list_mounts(self) -> list[str]:
        """Versioned, enumerable list of mounted organ ids."""
        return sorted(oid for oid, d in self._mounts.items() if d.mounted)

    def snapshot(self, organ_id: str) -> RevertableSnapshot | None:
        return self._snapshots.get(organ_id)

    @staticmethod
    def _data_hash(organ_id: str, version: str) -> str:
        from hashlib import sha256

        from organforge.bus.schemas import canonical

        return sha256(
            canonical({"organ_id": organ_id, "version": version}).encode()
        ).hexdigest()


__all__ = ["MountDecision", "MountManager", "RevertableSnapshot"]
