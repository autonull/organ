"""C1 acceptance: Auto-revert on DET violation.

- Injected DET violation in test triggers auto-revert + halt + receipt
- No mutation proceeds past violation
- Works for train, infer, mount, revert, grow
"""

from __future__ import annotations

import tempfile

import pytest

from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from organforge.mind.det_governance import DETViolation


def _make_service() -> WorkbenchService:
    """Create a service with a workspace."""
    tmpdir = tempfile.mkdtemp()
    workspace = Workspace(tmpdir)
    service = WorkbenchService(workspace)
    return service


def test_det_governance_creation():
    """DETGovernance can be created and has required methods."""
    service = _make_service()
    assert service._det_governance is not None
    assert service._autonomy is not None
    service.close()


def test_gradient_isolation_violation_detected():
    """Training with host_mutated=True triggers DET violation."""
    service = _make_service()
    
    # Simulate a training result with host_mutated=True
    train_result = {
        "host_mutated": True,  # VIOLATION: host should not mutate
        "socket_grad_nonzero": True,
        "steps": 10,
    }
    
    violation = service._det_governance.check_gradient_isolation(train_result, "test-model")
    assert violation is not None
    assert violation.invariant == "gradient_isolation"
    assert "mutated" in violation.detail
    
    service.close()


def test_gradient_isolation_pass():
    """Training with host_mutated=False passes DET check."""
    service = _make_service()
    
    train_result = {
        "host_mutated": False,
        "socket_grad_nonzero": True,
        "steps": 10,
    }
    
    violation = service._det_governance.check_gradient_isolation(train_result, "test-model")
    assert violation is None
    
    service.close()


def test_bit_identity_violation_detected():
    """Routing with slot=0 but fire=True triggers DET violation."""
    service = _make_service()
    
    routing_decision = {
        "slot": 0,  # QUIET_HOST
        "fire": True,  # VIOLATION: should not fire
    }
    
    violation = service._det_governance.check_bit_identity(routing_decision, "test-model")
    assert violation is not None
    assert violation.invariant == "bit_identity"
    assert "QUIET_HOST" in violation.detail
    
    service.close()


def test_bit_identity_pass():
    """Routing with slot=0 and fire=False passes DET check."""
    service = _make_service()
    
    routing_decision = {
        "slot": 0,
        "fire": False,
    }
    
    violation = service._det_governance.check_bit_identity(routing_decision, "test-model")
    assert violation is None
    
    service.close()


def test_zero_init_violation_detected():
    """Organ firing with zero socket triggers DET violation."""
    service = _make_service()
    
    violation = service._det_governance.check_zero_init(
        organ_firing=True,
        socket_is_zero=True,
        model_id="test-model",
    )
    assert violation is not None
    assert violation.invariant == "zero_init"
    assert "zero/untrained" in violation.detail
    
    service.close()


def test_zero_init_pass():
    """Organ not firing with zero socket passes DET check."""
    service = _make_service()
    
    violation = service._det_governance.check_zero_init(
        organ_firing=False,
        socket_is_zero=True,
        model_id="test-model",
    )
    assert violation is None
    
    service.close()


def test_deficit_gate_violation_detected():
    """Organ OOD not > host OOD triggers DET violation."""
    service = _make_service()
    
    violation = service._det_governance.check_mount_deficit_gate(
        organ_ood=0.70,
        host_ood=0.75,  # VIOLATION: organ not > host
        organ_id="test-organ",
        model_id="test-model",
    )
    assert violation is not None
    assert violation.invariant == "deficit_gate"
    assert "Law 19" in violation.detail
    
    service.close()


def test_deficit_gate_pass():
    """Organ OOD > host OOD passes DET check."""
    service = _make_service()
    
    violation = service._det_governance.check_mount_deficit_gate(
        organ_ood=0.85,
        host_ood=0.70,
        organ_id="test-organ",
        model_id="test-model",
    )
    assert violation is None
    
    service.close()


def test_interference_false_fire_violation():
    """False fire > 0 triggers DET violation."""
    service = _make_service()
    
    interference = {
        "own_task_recall": 0.95,
        "false_fire_on_existing": 1,  # VIOLATION
        "false_fire_on_neutral": 0,
        "neutral_chat_n": 100,
        "neutral_kl": 0.0,
    }
    
    violation = service._det_governance.check_interference(
        interference, "test-organ", "test-model"
    )
    assert violation is not None
    assert violation.invariant == "interference_false_fire"
    assert "False fire" in violation.detail
    
    service.close()


def test_interference_neutral_n_violation():
    """Neutral N < 100 triggers DET violation."""
    service = _make_service()
    
    interference = {
        "own_task_recall": 0.95,
        "false_fire_on_existing": 0,
        "false_fire_on_neutral": 0,
        "neutral_chat_n": 50,  # VIOLATION
        "neutral_kl": 0.0,
    }
    
    violation = service._det_governance.check_interference(
        interference, "test-organ", "test-model"
    )
    assert violation is not None
    assert violation.invariant == "interference_neutral_n"
    assert "N=50" in violation.detail
    
    service.close()


def test_enforce_violation_auto_reverts():
    """Enforcing violation auto-reverts organ and halts autonomy."""
    service = _make_service()
    
    # Mount an organ first (using stub mode since no real model)
    service._organs["test-organ"] = {
        "organ_id": "test-organ",
        "version": "1",
        "slot": 1,
        "alpha": 1.0,
        "mounted": True,
        "mounted_at": "2026-01-01T00:00:00+00:00",
    }
    # Also add to MountManager for auto-revert to work
    from organforge.evidence.mount import MountDecision, RevertableSnapshot
    service._mount_manager._mounts["test-organ"] = MountDecision(
        mounted=True,
        organ_id="test-organ",
        organ_ood_score=0.85,
        host_ood_score=0.70,
        reason="test",
    )
    service._mount_manager._snapshots["test-organ"] = RevertableSnapshot(
        organ_id="test-organ",
        version="1",
        data_hash="test_hash",
        loaded_at_event=1,
        empty_runnable=True,
        reverted=False,
    )
    
    violation = DETViolation(
        invariant="bit_identity",
        detail="Test violation",
        organ_id="test-organ",
    )
    
    result = service._det_governance.enforce_violation(violation, organ_id="test-organ")
    
    assert result["violation"] is True
    assert result["invariant"] == "bit_identity"
    assert result["auto_reverted"] is True
    assert result["autonomy_halted"] is True
    assert result["receipt"] is not None
    assert result["event_id"] is not None
    assert result["receipt"]["verdict"] == "FAIL"
    assert result["receipt"]["void"] is True
    
    # Check autonomy was halted
    assert service._autonomy.halted is True
    assert service._autonomy.mode.value == "MANUAL"
    assert len(service._autonomy.alerts) > 0
    
    # Check organ was reverted
    assert service._mount_manager.is_mounted("test-organ") is False
    
    service.close()


def test_enforce_violation_seals_receipt():
    """Violation receipt is sealed and stored."""
    service = _make_service()
    
    violation = DETViolation(
        invariant="gradient_isolation",
        detail="Host mutated during training",
        model_id="test-model",
    )
    
    result = service._det_governance.enforce_violation(violation)
    
    assert result["receipt"] is not None
    assert result["receipt"]["verdict"] == "FAIL"
    assert result["receipt"]["void"] is True
    assert "invariant" in result["receipt"]["i0_report"]
    assert result["receipt"]["i0_report"]["invariant"] == "gradient_isolation"
    
    service.close()


def test_enforce_violation_emits_event():
    """governance.halt event is emitted."""
    service = _make_service()
    
    violation = DETViolation(
        invariant="zero_init",
        detail="Organ fired with zero socket",
        organ_id="test-organ",
        model_id="test-model",
    )
    
    result = service._det_governance.enforce_violation(violation, organ_id="test-organ")
    
    assert result["event_id"] is not None
    assert isinstance(result["event_id"], int)
    
    # Check event was logged
    events = service.log.all_events()
    halt_events = [e for e in events if e["type"] == "governance.halt"]
    assert len(halt_events) > 0
    import json
    payload = json.loads(halt_events[-1]["payload_json"])
    assert payload["invariant"] == "zero_init"
    assert payload["organ_id"] == "test-organ"
    
    service.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])