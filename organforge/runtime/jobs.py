"""Minimal persistent job queue (TODO2 A3).

One heavy job at a time (GPU/CPU arbiter). Cancellation + resume-from-checkpoint.
Interactive inference keeps priority.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path
from typing import Any, Callable, Optional

from organforge.runtime.workspace import Workspace


class JobStatus(str, Enum):
    """Job lifecycle states."""

    QUEUED = "queued"
    RUNNING = "running"
    PROGRESS = "progress"
    DONE = "done"
    FAILED = "failed"
    CANCELLED = "cancelled"


class JobKind(str, Enum):
    """Types of background jobs."""

    TRAIN = "train"
    CRUCIBLE = "crucible"
    INTERFERENCE = "interference"
    SWEEP = "sweep"
    BENCH_SABOTAGE = "bench_sabotage"
    BENCH_LAUNDERING = "bench_laundering"
    BENCH_REPLAY = "bench_replay"
    EXPORT_BUNDLE = "export_bundle"
    VERIFY_BUNDLE = "verify_bundle"
    CUSTOM = "custom"


@dataclass
class Job:
    """Persistent job record."""

    id: str
    kind: JobKind
    status: JobStatus
    payload: dict[str, Any]
    result: dict[str, Any] | None = None
    error: str | None = None
    progress: float = 0.0  # 0.0 to 1.0
    progress_detail: str = ""
    checkpoint: dict[str, Any] | None = None
    created_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())
    started_at: str | None = None
    completed_at: str | None = None
    cancelled_at: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "kind": self.kind.value,
            "status": self.status.value,
            "payload": self.payload,
            "result": self.result,
            "error": self.error,
            "progress": self.progress,
            "progress_detail": self.progress_detail,
            "checkpoint": self.checkpoint,
            "created_at": self.created_at,
            "started_at": self.started_at,
            "completed_at": self.completed_at,
            "cancelled_at": self.cancelled_at,
        }

    @staticmethod
    def from_row(row: sqlite3.Row) -> "Job":
        return Job(
            id=row["id"],
            kind=JobKind(row["kind"]),
            status=JobStatus(row["status"]),
            payload=json.loads(row["payload_json"]),
            result=json.loads(row["result_json"]) if row["result_json"] else None,
            error=row["error"],
            progress=row["progress"],
            progress_detail=row["progress_detail"],
            checkpoint=json.loads(row["checkpoint_json"]) if row["checkpoint_json"] else None,
            created_at=row["created_at"],
            started_at=row["started_at"],
            completed_at=row["completed_at"],
            cancelled_at=row["cancelled_at"],
        )


class JobQueue:
    """Persistent job queue with single-heavy-job serialization."""

    def __init__(self, workspace: Workspace) -> None:
        self.workspace = workspace
        self._conn = workspace.connect()
        self._lock = threading.Lock()
        self._worker_thread: threading.Thread | None = None
        self._shutdown = threading.Event()
        self._current_job_id: str | None = None
        self._cancel_requested = threading.Event()
        self._init_db()

    def _init_db(self) -> None:
        self._conn.execute("""
            CREATE TABLE IF NOT EXISTS jobs (
                id TEXT PRIMARY KEY,
                kind TEXT NOT NULL,
                status TEXT NOT NULL,
                payload_json TEXT NOT NULL,
                result_json TEXT,
                error TEXT,
                progress REAL DEFAULT 0.0,
                progress_detail TEXT DEFAULT '',
                checkpoint_json TEXT,
                created_at TEXT NOT NULL,
                started_at TEXT,
                completed_at TEXT,
                cancelled_at TEXT
            )
        """)
        self._conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_status ON jobs(status)
        """)
        self._conn.execute("""
            CREATE INDEX IF NOT EXISTS idx_jobs_kind ON jobs(kind)
        """)
        self._conn.commit()

    def submit(
        self,
        kind: JobKind,
        payload: dict[str, Any],
        *,
        priority: int = 0,
    ) -> Job:
        """Submit a new job to the queue."""
        job_id = str(uuid.uuid4())
        job = Job(
            id=job_id,
            kind=kind,
            status=JobStatus.QUEUED,
            payload=payload,
        )
        with self._lock:
            self._conn.execute(
                """
                INSERT INTO jobs (id, kind, status, payload_json, created_at)
                VALUES (?, ?, ?, ?, ?)
                """,
                (
                    job.id,
                    job.kind.value,
                    job.status.value,
                    json.dumps(job.payload),
                    job.created_at,
                ),
            )
            self._conn.commit()
        self._ensure_worker()
        return job

    def _ensure_worker(self) -> None:
        if self._worker_thread is None or not self._worker_thread.is_alive():
            self._worker_thread = threading.Thread(target=self._worker_loop, daemon=True)
            self._worker_thread.start()

    def _worker_loop(self) -> None:
        while not self._shutdown.is_set():
            job = self._claim_next_job()
            if job is None:
                time.sleep(0.5)
                continue
            self._run_job(job)

    def _claim_next_job(self) -> Job | None:
        with self._lock:
            row = self._conn.execute(
                """
                SELECT * FROM jobs
                WHERE status = ?
                ORDER BY created_at ASC
                LIMIT 1
                """,
                (JobStatus.QUEUED.value,),
            ).fetchone()
            if row is None:
                return None
            job = Job.from_row(row)
            job.status = JobStatus.RUNNING
            job.started_at = datetime.now(timezone.utc).isoformat()
            self._conn.execute(
                """
                UPDATE jobs SET status = ?, started_at = ? WHERE id = ?
                """,
                (job.status.value, job.started_at, job.id),
            )
            self._conn.commit()
            self._current_job_id = job.id
            self._cancel_requested.clear()
            return job

    def _run_job(self, job: Job) -> None:
        try:
            handler = self._get_handler(job.kind)
            if handler is None:
                raise ValueError(f"No handler for job kind: {job.kind.value}")
            result = handler(job, self._make_progress_callback(job))
            job.status = JobStatus.DONE
            job.result = result
            job.progress = 1.0
            job.completed_at = datetime.now(timezone.utc).isoformat()
        except Exception as e:
            job.status = JobStatus.FAILED
            job.error = str(e)
            job.completed_at = datetime.now(timezone.utc).isoformat()
        finally:
            with self._lock:
                self._conn.execute(
                    """
                    UPDATE jobs
                    SET status = ?, result_json = ?, error = ?, progress = ?,
                        progress_detail = ?, completed_at = ?, checkpoint_json = ?
                    WHERE id = ?
                    """,
                    (
                        job.status.value,
                        json.dumps(job.result) if job.result else None,
                        job.error,
                        job.progress,
                        job.progress_detail,
                        job.completed_at,
                        json.dumps(job.checkpoint) if job.checkpoint else None,
                        job.id,
                    ),
                )
                self._conn.commit()
                self._current_job_id = None

    def _make_progress_callback(self, job: Job) -> Callable[[float, str, dict[str, Any] | None], bool]:
        """Returns a callback that updates job progress. Returns False if cancelled."""

        def callback(progress: float, detail: str = "", checkpoint: dict[str, Any] | None = None) -> bool:
            if self._cancel_requested.is_set() and job.id == self._current_job_id:
                job.status = JobStatus.CANCELLED
                job.cancelled_at = datetime.now(timezone.utc).isoformat()
                job.error = "cancelled"
                return False
            job.progress = max(0.0, min(1.0, progress))
            job.progress_detail = detail
            if checkpoint is not None:
                job.checkpoint = checkpoint
            with self._lock:
                self._conn.execute(
                    """
                    UPDATE jobs
                    SET progress = ?, progress_detail = ?, checkpoint_json = ?
                    WHERE id = ?
                    """,
                    (
                        job.progress,
                        job.progress_detail,
                        json.dumps(job.checkpoint) if job.checkpoint else None,
                        job.id,
                    ),
                )
                self._conn.commit()
            return True

        return callback

    def _get_handler(self, kind: JobKind) -> Optional[Callable[[Job, Callable], dict[str, Any]]]:
        # Handlers are registered externally via register_handler
        return self._handlers.get(kind)

    def register_handler(self, kind: JobKind, handler: Callable[[Job, Callable], dict[str, Any]]) -> None:
        if not hasattr(self, "_handlers"):
            self._handlers: dict[JobKind, Callable] = {}
        self._handlers[kind] = handler

    def get_job(self, job_id: str) -> Job | None:
        row = self._conn.execute("SELECT * FROM jobs WHERE id = ?", (job_id,)).fetchone()
        if row is None:
            return None
        return Job.from_row(row)

    def list_jobs(
        self,
        status: JobStatus | None = None,
        kind: JobKind | None = None,
        limit: int = 100,
    ) -> list[Job]:
        query = "SELECT * FROM jobs WHERE 1=1"
        params: list[Any] = []
        if status is not None:
            query += " AND status = ?"
            params.append(status.value)
        if kind is not None:
            query += " AND kind = ?"
            params.append(kind.value)
        query += " ORDER BY created_at DESC LIMIT ?"
        params.append(limit)
        rows = self._conn.execute(query, params).fetchall()
        return [Job.from_row(row) for row in rows]

    def cancel_job(self, job_id: str) -> bool:
        """Request cancellation of a queued or running job."""
        with self._lock:
            row = self._conn.execute(
                "SELECT status FROM jobs WHERE id = ?", (job_id,)
            ).fetchone()
            if row is None:
                return False
            status = JobStatus(row["status"])
            if status in (JobStatus.QUEUED, JobStatus.RUNNING, JobStatus.PROGRESS):
                if status == JobStatus.RUNNING and job_id == self._current_job_id:
                    self._cancel_requested.set()
                else:
                    self._conn.execute(
                        "UPDATE jobs SET status = ?, cancelled_at = ?, error = ? WHERE id = ?",
                        (
                            JobStatus.CANCELLED.value,
                            datetime.now(timezone.utc).isoformat(),
                            "cancelled",
                            job_id,
                        ),
                    )
                    self._conn.commit()
                return True
            return False

    def resume_from_checkpoint(self, job_id: str) -> Job | None:
        """Resume a failed/cancelled job from its checkpoint."""
        job = self.get_job(job_id)
        if job is None or job.checkpoint is None:
            return None
        if job.status not in (JobStatus.FAILED, JobStatus.CANCELLED):
            return None
        # Create a new job with the checkpoint as payload
        new_job = self.submit(job.kind, {**job.payload, "checkpoint": job.checkpoint})
        return new_job

    def shutdown(self) -> None:
        self._shutdown.set()
        if self._worker_thread and self._worker_thread.is_alive():
            self._worker_thread.join(timeout=5.0)

    def __enter__(self) -> "JobQueue":
        return self

    def __exit__(self, *exc: object) -> None:
        self.shutdown()


# Module-level queue instance for convenience (initialized by service)
_job_queue: JobQueue | None = None


def get_job_queue(workspace: Workspace) -> JobQueue:
    global _job_queue
    if _job_queue is None:
        _job_queue = JobQueue(workspace)
    return _job_queue


def submit_job(
    workspace: Workspace,
    kind: JobKind,
    payload: dict[str, Any],
) -> Job:
    """Convenience function to submit a job."""
    return get_job_queue(workspace).submit(kind, payload)


def job_status(workspace: Workspace, job_id: str) -> Job | None:
    return get_job_queue(workspace).get_job(job_id)


def job_cancel(workspace: Workspace, job_id: str) -> bool:
    return get_job_queue(workspace).cancel_job(job_id)


def list_jobs(
    workspace: Workspace,
    status: JobStatus | None = None,
    kind: JobKind | None = None,
    limit: int = 100,
) -> list[Job]:
    return get_job_queue(workspace).list_jobs(status, kind, limit)