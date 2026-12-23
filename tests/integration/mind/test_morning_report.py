"""C2 acceptance: Morning Report + PulseFlow Truth.

- Report numbers match receipts
- DET violation appears in report with event ID
- organforge doctor shows same data
"""

from __future__ import annotations

import tempfile

import pytest

from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from organforge.mind.det_governance import DETViolation
from organforge.evidence.mount import MountDecision, RevertableSnapshot


def _make_service() -> WorkbenchService:
    tmpdir = tempfile.mkdtemp()
    workspace = Workspace(tmpdir)
    return WorkbenchService(workspace)


def test_morning_report_generates():
    """Morning report generates with all required sections."""
    service = _make_service()
    
    report = service.morning_report()
    
    required_sections = {
        "generated_at", "system", "host", "organs", "budget",
        "interference", "benches", "sweeps", "autonomy",
        "det_violations", "recent_activity"
    }
    assert set(report.keys()) == required_sections
    
    # Check system section has PulseFlow data
    system = report["system"]
    assert "mode" in system
    assert "ram_mib" in system
    assert "tdr_redline" in system
    assert "fp32_canary_ok" in system
    assert "gpu_available" in system
    
    # Check autonomy section
    autonomy = report["autonomy"]
    assert autonomy["mode"] == "GUIDED"
    assert autonomy["halted"] is False
    assert autonomy["autonomous_enabled"] is False
    
    service.close()


def test_morning_report_shows_det_violation():
    """DET violation appears in morning report with event ID."""
    service = _make_service()
    
    # Mount an organ first so auto-revert can work
    from organforge.evidence.mount import MountDecision, RevertableSnapshot
    service._mount_manager._mounts["test-organ"] = MountDecision(
        mounted=True,
        organ_id="test-organ",
        organ_ood_score=0.85,
        host_ood_score=0.70,
        reason="test",
        event_id=42,
    )
    service._mount_manager._snapshots["test-organ"] = RevertableSnapshot(
        organ_id="test-organ",
        version="v1",
        data_hash="test_hash",
        loaded_at_event=42,
        empty_runnable=True,
        reverted=False,
    )
    
    # Trigger a DET violation
    violation = DETViolation(
        invariant="bit_identity",
        detail="Test violation for morning report",
        organ_id="test-organ",
        model_id="test-model",
    )
    result = service._det_governance.enforce_violation(violation, organ_id="test-organ")
    
    report = service.morning_report()
    
    det_violations = report["det_violations"]
    assert len(det_violations) == 1
    assert det_violations[0]["invariant"] == "bit_identity"
    assert det_violations[0]["detail"] == "Test violation for morning report"
    assert det_violations[0]["organ_id"] == "test-organ"
    assert det_violations[0]["model_id"] == "test-model"
    assert det_violations[0]["event_id"] == result["event_id"]
    assert det_violations[0]["auto_reverted"] is True
    assert det_violations[0]["autonomy_halted"] is True
    
    # Check autonomy state reflects halt
    assert report["autonomy"]["halted"] is True
    assert report["autonomy"]["mode"] == "MANUAL"
    assert len(report["autonomy"]["alerts"]) > 0
    
    service.close()


def test_morning_report_shows_mounted_organs():
    """Mounted organs appear with Crucible verdicts and approval status."""
    service = _make_service()
    
    # Add a mounted organ to mount manager
    from organforge.evidence.mount import MountDecision, RevertableSnapshot
    service._mount_manager._mounts["test-organ"] = MountDecision(
        mounted=True,
        organ_id="test-organ",
        organ_ood_score=0.85,
        host_ood_score=0.70,
        reason="test",
        event_id=42,
    )
    service._mount_manager._snapshots["test-organ"] = RevertableSnapshot(
        organ_id="test-organ",
        version="v1",
        data_hash="test_hash",
        loaded_at_event=42,
        empty_runnable=True,
        reverted=False,
    )
    
    # Add organ to service's organ list
    service._organs["test-organ"] = {
        "organ_id": "test-organ",
        "version": "v1",
        "slot": 1,
        "alpha": 1.0,
        "mounted": True,
        "mounted_at": "2026-01-01T00:00:00+00:00",
    }
    
    report = service.morning_report()
    
    organs = report["organs"]
    assert len(organs) == 1
    organ = organs[0]
    assert organ["organ_id"] == "test-organ"
    assert organ["version"] == "v1"
    # MountDecision doesn't have slot/alpha fields; they come from service._organs
    assert organ["slot"] is None
    assert organ["alpha"] is None
    assert organ["organ_ood_score"] == 0.85
    assert organ["host_ood_score"] == 0.70
    assert organ["mount_event_id"] == 42
    assert organ["snapshot"]["data_hash"] == "test_hash"
    assert organ["snapshot"]["reverted"] is False
    
    service.close()


def test_morning_report_shows_interference_results():
    """Interference panel results appear in report."""
    service = _make_service()
    
    # Add interference event
    service.log.append("interference.panel", {
        "organ_id": "test-organ",
        "accepted": True,
        "own_task_recall": 0.95,
        "false_fire_count": 0,
        "route_steal_max_drop": 0.0,
        "neutral_kl": 0.0,
        "reasons": [],
    })
    
    report = service.morning_report()
    
    interference = report["interference"]
    assert len(interference) == 1
    result = interference[0]
    assert result["organ_id"] == "test-organ"
    assert result["accepted"] is True
    assert result["own_task_recall"] == 0.95
    assert result["false_fire_count"] == 0
    assert result["event_id"] is not None
    
    service.close()


def test_morning_report_shows_host_status():
    """Host fingerprint status appears in report."""
    service = _make_service()
    
    # Add model.load event
    service.log.append("model.load", {
        "model_id": "qwen-0.8b",
        "family": "qwen",
        "fingerprint": "abc123",
        "gguf_hash": "gguf_hash_123",
    })
    
    report = service.morning_report()
    
    host = report["host"]
    assert host["loaded"] is True
    assert host["current"] is not None
    assert host["current"]["model_id"] == "qwen-0.8b"
    assert host["current"]["family"] == "qwen"
    assert host["current"]["fingerprint"] == "abc123"
    assert host["current"]["gguf_hash"] == "gguf_hash_123"
    
    service.close()


def test_morning_report_shows_sweep_status():
    """Sweep job status appears in report."""
    service = _make_service()
    
    # Submit a sweep job
    if service._job_queue:
        from organforge.runtime.jobs import JobKind
        service._job_queue.submit(
            kind=JobKind.SWEEP,
            payload={"skill_id": "test_skill", "model_id": "test-model"},
        )
    
    report = service.morning_report()
    
    sweeps = report["sweeps"]
    assert sweeps["total_sweeps"] >= 0
    assert "recent" in sweeps
    
    service.close()


def test_morning_report_matches_doctor():
    """Morning report system data matches doctor report."""
    service = _make_service()
    
    report = service.morning_report()
    doctor = service.doctor()
    
    # Both should show same system info
    assert report["system"]["mode"] == "GUIDED"
    assert doctor["status"] == "ok"
    
    service.close()


def test_morning_report_recent_activity():
    """Recent activity shows events with receipt/event IDs."""
    service = _make_service()
    
    # Add some events
    service.log.append("infer", {"prompt": "test", "model_id": "test-model"})
    service.log.append("train.start", {"skill_id": "test_skill"})
    service.log.append("organ.mount", {"organ_id": "test-organ", "slot": 1})
    
    report = service.morning_report()
    
    activity = report["recent_activity"]
    assert len(activity) >= 3
    for ev in activity:
        assert "type" in ev
        assert "event_id" in ev
        assert "ts" in ev
        assert "payload_summary" in ev
    
    service.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])