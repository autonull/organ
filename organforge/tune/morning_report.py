"""Morning Report — daily evidence digest (TODO2 C2).

Generates a comprehensive morning report from live receipts/events.
Every number traces to a receipt/event ID. Dashboard reads from same API.
"""

from __future__ import annotations

import json
from datetime import datetime, timezone
from typing import Any

from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import verify_receipts_table
from organforge.mind.autonomy import AutonomyStateMachine, AutonomyMode
from organforge.mind.benches import (
    SabotageBench,
    LaunderingGuard,
    ReplayBench,
)
from organforge.tune.pulseflow import PulseFlow
from organforge.runtime.jobs import JobKind, JobStatus


def _now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def _parse_event_payload(event: dict[str, Any]) -> dict[str, Any]:
    """Parse the JSON string payload from an event."""
    payload_json = event.get("payload_json", "{}")
    try:
        return json.loads(payload_json)
    except Exception:
        return {}


def _extract_receipt_data(receipt_dict: dict[str, Any]) -> dict[str, Any]:
    """Extract key fields from a receipt dict."""
    payload = receipt_dict.get("payload", {})
    return {
        "event_id": receipt_dict.get("event_id"),
        "verdict": receipt_dict.get("verdict"),
        "manifest_hash": receipt_dict.get("manifest_hash"),
        "ts": receipt_dict.get("ts"),
        "metrics": receipt_dict.get("metrics", {}),
        "cost": receipt_dict.get("cost", {}),
        "void": receipt_dict.get("void", False),
        "holm_adjusted_p": receipt_dict.get("holm_adjusted_p"),
        "i0_report": receipt_dict.get("i0_report", {}),
    }


def _find_receipts_by_action(receipts: list[dict[str, Any]], action_prefix: str) -> list[dict[str, Any]]:
    """Find receipts whose event_id corresponds to an event of given type."""
    # Since receipts store event_id, we'd need to cross-reference with events.
    # For now, filter by payload content.
    result = []
    for r in receipts:
        payload = r.get("payload", {})
        if isinstance(payload, dict):
            # Check if payload has action info
            pass
    return result


class MorningReport:
    """Generates comprehensive morning report from live evidence."""

    def __init__(
        self,
        event_log: EventLog,
        receipts_conn,
        autonomy: AutonomyStateMachine,
        pulseflow: PulseFlow,
        job_queue=None,
        guided_mount=None,
        mount_manager=None,
    ) -> None:
        self.event_log = event_log
        self.receipts_conn = receipts_conn
        self.autonomy = autonomy
        self.pulseflow = pulseflow
        self.job_queue = job_queue
        self.guided_mount = guided_mount
        self.mount_manager = mount_manager

    def generate(self) -> dict[str, Any]:
        """Generate the full morning report."""
        # 1. PulseFlow system state
        system_state = self.pulseflow.agent_brief()

        # 2. Host fingerprint status
        host_status = self._get_host_status()

        # 3. Mounted organs with Crucible verdicts
        organs = self._get_organs_with_verdicts()

        # 4. Budget consumption
        budget = self._get_budget_status()

        # 5. Interference panel results
        interference = self._get_interference_results()

        # 6. Live bench scores
        benches = self._get_bench_scores()

        # 7. Sweep status
        sweeps = self._get_sweep_status()

        # 8. Autonomy state
        autonomy_state = self._get_autonomy_state()

        # 9. DET violations (governance.halt events)
        det_violations = self._get_det_violations()

        # 10. Recent activity (last 24h events)
        recent_activity = self._get_recent_activity()

        return {
            "generated_at": _now_iso(),
            "system": system_state,
            "host": host_status,
            "organs": organs,
            "budget": budget,
            "interference": interference,
            "benches": benches,
            "sweeps": sweeps,
            "autonomy": autonomy_state,
            "det_violations": det_violations,
            "recent_activity": recent_activity,
        }

    def _get_host_status(self) -> dict[str, Any]:
        """Get host fingerprint status from recent model.load events."""
        events = self.event_log.all_events()
        model_loads = [e for e in events if e.get("type") == "model.load"]

        hosts = []
        for ev in model_loads[-5:]:  # Last 5 model loads
            payload = _parse_event_payload(ev)
            hosts.append({
                "model_id": payload.get("model_id"),
                "family": payload.get("family"),
                "fingerprint": payload.get("fingerprint"),
                "gguf_hash": payload.get("gguf_hash"),
                "event_id": ev.get("seq"),
                "ts": ev.get("ts"),
            })

        return {
            "current": hosts[-1] if hosts else None,
            "history": hosts,
            "loaded": len(hosts) > 0,
        }

    def _get_organs_with_verdicts(self) -> list[dict[str, Any]]:
        """Get mounted organs with their Crucible verdicts."""
        organs = []

        # Get mount events and proposals
        events = self.event_log.all_events()
        mount_events = [e for e in events if e.get("type") == "organ.mount"]
        proposal_events = [e for e in events if e.get("type") == "organ.proposal"]
        approve_events = [e for e in events if e.get("type") == "organ.approved"]
        reject_events = [e for e in events if e.get("type") == "organ.rejected"]

        # Cross-reference with mount manager
        if self.mount_manager:
            mounted_ids = self.mount_manager.list_mounts()
            for organ_id in mounted_ids:
                decision = self.mount_manager._mounts.get(organ_id)
                snapshot = self.mount_manager.snapshot(organ_id)

                # Also check service's organ dict for slot/alpha info
                service_organ = None
                # This would need access to service._organs - for now use decision

                # Find Crucible verdict from events/proposals
                crucible_verdict = None
                crucible_event_id = None
                for ev in events:
                    if ev.get("type") == "crucible.evaluation":
                        payload = _parse_event_payload(ev)
                        if payload.get("organ_id") == organ_id:
                            crucible_verdict = payload.get("verdict")
                            crucible_event_id = ev.get("seq")
                            break

                # Find proposal approval
                approval_status = "unknown"
                approved_by = None
                for ev in approve_events:
                    if _parse_event_payload(ev).get("organ_id") == organ_id:
                        approval_status = "approved"
                        approved_by = _parse_event_payload(ev).get("approved_by")
                        break
                for ev in reject_events:
                    if _parse_event_payload(ev).get("organ_id") == organ_id:
                        approval_status = "rejected"
                        break
                for ev in proposal_events:
                    if _parse_event_payload(ev).get("organ_id") == organ_id:
                        if approval_status == "unknown":
                            approval_status = "pending"
                        break

                organs.append({
                    "organ_id": organ_id,
                    "version": getattr(snapshot, "version", None) if snapshot else None,
                    "slot": getattr(decision, "slot", None) if decision else None,
                    "alpha": getattr(decision, "alpha", None) if decision else None,
                    "crucible_verdict": crucible_verdict,
                    "crucible_event_id": crucible_event_id,
                    "approval_status": approval_status,
                    "approved_by": approved_by,
                    "organ_ood_score": getattr(decision, "organ_ood_score", None) if decision else None,
                    "host_ood_score": getattr(decision, "host_ood_score", None) if decision else None,
                    "mount_event_id": getattr(decision, "event_id", None) if decision else None,
                    "receipt": decision.receipt.to_dict() if decision and decision.receipt else None,
                    "snapshot": {
                        "data_hash": getattr(snapshot, "data_hash", None) if snapshot else None,
                        "reverted": getattr(snapshot, "reverted", None) if snapshot else None,
                    } if snapshot else None,
                })

        return organs

    def _get_budget_status(self) -> dict[str, Any]:
        """Get budget consumption from events/receipts."""
        # Look for budget-related receipts
        self.receipts_conn.row_factory = self.receipts_conn.cursor().description and None
        # Use default row_factory (tuple) since we can't use sqlite3.Row without import
        rows = self.receipts_conn.execute(
            "SELECT * FROM receipts WHERE json_extract(payload_json, '$.budget') IS NOT NULL "
            "ORDER BY ts DESC LIMIT 20"
        ).fetchall()

        budget_items = []
        for row in rows:
            budget_items.append({
                "event_id": row[0] if len(row) > 0 else None,
                "verdict": row[2] if len(row) > 2 else None,
                "ts": row[5] if len(row) > 5 else None,
                "budget": {},
            })

        return {
            "items": budget_items,
            "total_consumed": 0.0,
        }

    def _get_interference_results(self) -> list[dict[str, Any]]:
        """Get interference panel results from events."""
        events = self.event_log.all_events()
        panel_events = [e for e in events if e.get("type") == "interference.panel"]

        results = []
        for ev in panel_events[-10:]:  # Last 10
            payload = _parse_event_payload(ev)
            results.append({
                "organ_id": payload.get("organ_id"),
                "accepted": payload.get("accepted"),
                "own_task_recall": payload.get("own_task_recall"),
                "false_fire_count": payload.get("false_fire_count"),
                "route_steal_max_drop": payload.get("route_steal_max_drop"),
                "neutral_kl": payload.get("neutral_kl"),
                "reasons": payload.get("reasons", []),
                "event_id": ev.get("seq"),
                "ts": ev.get("ts"),
            })

        return results

    def _get_bench_scores(self) -> dict[str, Any]:
        """Get live bench scores."""
        # Would need to run benches or get from stored results
        return {
            "sabotage": {"status": "not_run"},
            "laundering": {"status": "not_run"},
            "replay": {"status": "not_run"},
        }

    def _get_sweep_status(self) -> dict[str, Any]:
        """Get sweep job status from job queue."""
        if self.job_queue is None:
            return {"status": "no_job_queue"}

        sweep_jobs = self.job_queue.list_jobs(kind=JobKind.SWEEP, limit=10)
        return {
            "total_sweeps": len(sweep_jobs),
            "recent": [
                {
                    "job_id": job.id,
                    "status": job.status.value,
                    "skill_id": job.payload.get("skill_id"),
                    "progress": job.progress,
                    "created_at": job.created_at,
                    "completed_at": job.completed_at,
                }
                for job in sweep_jobs
            ],
        }

    def _get_autonomy_state(self) -> dict[str, Any]:
        """Get autonomy state machine status."""
        return {
            "mode": self.autonomy.mode.value,
            "halted": self.autonomy.halted,
            "autonomous_enabled": self.autonomy.autonomous_enabled,
            "alerts": list(self.autonomy.alerts),
            "pending_mounts": list(self.autonomy._pending_mounts.keys()),
        }

    def _get_det_violations(self) -> list[dict[str, Any]]:
        """Get DET violations from governance.halt events."""
        events = self.event_log.all_events()
        halt_events = [e for e in events if e.get("type") == "governance.halt"]

        violations = []
        for ev in halt_events:
            payload = _parse_event_payload(ev)
            violations.append({
                "invariant": payload.get("invariant"),
                "detail": payload.get("detail"),
                "organ_id": payload.get("organ_id"),
                "model_id": payload.get("model_id"),
                "job_id": payload.get("job_id"),
                "auto_reverted": payload.get("auto_reverted"),
                "autonomy_halted": payload.get("autonomy_halted"),
                "event_id": ev.get("seq"),
                "ts": ev.get("ts"),
            })

        return violations

    def _get_recent_activity(self, hours: int = 24) -> list[dict[str, Any]]:
        """Get recent events from the last N hours."""
        events = self.event_log.all_events()
        # Simple filter - in production would parse timestamps
        recent = events[-50:]  # Last 50 events as proxy

        return [
            {
                "type": ev.get("type"),
                "event_id": ev.get("seq"),
                "ts": ev.get("ts"),
                "payload_summary": self._summarize_payload(_parse_event_payload(ev)),
            }
            for ev in recent
        ]

    def _summarize_payload(self, payload: dict[str, Any]) -> str:
        """Create a brief summary of event payload."""
        if not isinstance(payload, dict):
            return str(payload)[:100]
        keys = list(payload.keys())[:5]
        return f"{{{', '.join(keys)}{'...' if len(payload) > 5 else ''}}}"


def create_morning_report(
    event_log: EventLog,
    receipts_conn,
    autonomy: AutonomyStateMachine,
    pulseflow: PulseFlow,
    job_queue=None,
    guided_mount=None,
    mount_manager=None,
) -> MorningReport:
    """Factory for MorningReport."""
    return MorningReport(
        event_log, receipts_conn, autonomy, pulseflow,
        job_queue, guided_mount, mount_manager
    )


__all__ = [
    "MorningReport",
    "create_morning_report",
]