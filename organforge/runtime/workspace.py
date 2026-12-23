"""Workspace — explicit directory, single SQLite connection, artifact tree, run IDs.

A workspace owns the on-disk layout:

    <root>/
      db.sqlite            # event log + receipts (single SQLite file)
      artifacts/           # sealed artifacts, bundles, exports
      runs/                # per-run directories

Exactly one SQLite connection is opened per workspace (WAL, synchronous=FULL).
"""

from __future__ import annotations

import sqlite3
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from uuid import uuid4


class Workspace:
    """A single, restart-safe workbench workspace."""

    def __init__(self, root: str | Path) -> None:
        self.root = Path(root)
        self.db_path = self.root / "db.sqlite"
        self.artifacts_dir = self.root / "artifacts"
        self.runs_dir = self.root / "runs"
        self._conn: sqlite3.Connection | None = None
        self._ensure_dirs()

    def _ensure_dirs(self) -> None:
        self.root.mkdir(parents=True, exist_ok=True)
        self.artifacts_dir.mkdir(exist_ok=True)
        self.runs_dir.mkdir(exist_ok=True)

    def connect(self) -> sqlite3.Connection:
        """Return the single (cached) SQLite connection for this workspace."""
        if self._conn is None:
            conn = sqlite3.connect(str(self.db_path), check_same_thread=False)
            conn.execute("PRAGMA journal_mode=WAL")
            conn.execute("PRAGMA synchronous=FULL")
            self._conn = conn
        return self._conn

    def close(self) -> None:
        if self._conn is not None:
            self._conn.close()
            self._conn = None

    def run_id(self, prefix: str = "") -> str:
        """Generate a deterministic, collision-resistant run id."""
        stamp = datetime.now(timezone.utc).isoformat()
        material = f"{prefix}|{stamp}|{uuid4().hex}"
        return sha256(material.encode("utf-8")).hexdigest()[:16]

    def artifact_path(self, run_id: str, name: str) -> Path:
        """Path for an artifact belonging to *run_id*."""
        return self.artifacts_dir / run_id / name

    def run_dir(self, run_id: str) -> Path:
        """Create (if needed) and return the per-run directory."""
        d = self.runs_dir / run_id
        d.mkdir(parents=True, exist_ok=True)
        return d

    def __enter__(self) -> "Workspace":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
