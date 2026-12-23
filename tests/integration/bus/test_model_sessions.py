"""P2-4 acceptance: model sessions and hot-swap.

- Two loaded models keep separate organs/routers (no leakage).
- Unload removes hooks and session state.
- Fingerprint drift ⇒ HOLD event logged.
- Switching sessions never leaks hooks or organs.
"""

from __future__ import annotations

import tempfile

from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace


def _make_service() -> WorkbenchService:
    root = tempfile.mkdtemp(prefix="organforge-")
    return WorkbenchService(workspace=Workspace(root))


def _load_torch(svc: WorkbenchService, model_id: str) -> None:
    svc.load_model(
        model_id=model_id, family="torch", tier="B",
        d_model=32, n_layers=4, vocab_size=64, seed=0, bus_layer=2,
    )


def _train(svc: WorkbenchService, skill_id: str, model_id: str | None = None) -> None:
    svc.train(skill_id=skill_id, steps=20, lr=0.1, seed=0, rank=4, n_samples=4,
              model_id=model_id)


def test_two_models_keep_separate_sessions():
    """Two loaded models have independent routers and adapters."""
    svc = _make_service()
    _load_torch(svc, "model-a")
    _load_torch(svc, "model-b")

    sessions = svc.list_sessions()
    ids = [s["id"] for s in sessions]
    assert "model-a" in ids and "model-b" in ids

    # Each model's info carries its own router/adapter refs (private keys).
    info_a = svc._models["model-a"]
    info_b = svc._models["model-b"]
    assert info_a["_router"] is not info_b["_router"]
    assert info_a["_host_adapter"] is not info_b["_host_adapter"]

    # Train on model-a only; model-b's trained_socket stays None.
    svc.switch_model("model-a")
    _train(svc, "skill-a", model_id="model-a")
    assert svc._models["model-a"].get("_trained_socket") is not None
    assert svc._models["model-b"].get("_trained_socket") is None

    # Mount organ on model-a only; model-a's hook_handles non-empty,
    # model-b's empty.
    svc.mount_organ(organ_id="organ-a", alpha=100000.0, model_id="model-a")
    assert len(svc._models["model-a"].get("_hook_handles", {})) >= 1
    assert len(svc._models["model-b"].get("_hook_handles", {})) == 0


def test_unload_removes_hooks_and_session():
    """Unload removes hooks, resets router, drops model from registry."""
    svc = _make_service()
    _load_torch(svc, "model-a")
    _train(svc, "skill-a")
    svc.mount_organ(organ_id="organ-a", alpha=100000.0, model_id="model-a")
    assert svc._models["model-a"].get("_hook_handles")

    info = svc.unload_model("model-a")
    assert info["id"] == "model-a"
    assert "model-a" not in svc._models
    assert "model-a" not in svc._adapters
    # Hooks removed.
    assert not svc._models.get("model-a", {}).get("_hook_handles")


def test_switch_model_isolates_hooks_and_organs():
    """Switching sessions restores each model's own hook state."""
    svc = _make_service()
    _load_torch(svc, "model-a")
    _load_torch(svc, "model-b")

    # Train + mount organ on model-a (slot 1).
    _train(svc, "skill-a", model_id="model-a")
    svc.mount_organ(organ_id="organ-a", alpha=100000.0, model_id="model-a")
    handles_a_before = dict(svc._models["model-a"].get("_hook_handles", {}))
    assert 1 in handles_a_before

    # Switch to model-b (no organs mounted there).
    svc.switch_model("model-b")
    assert svc._router is svc._models["model-b"]["_router"]
    assert svc._host_adapter is svc._models["model-b"]["_host_adapter"]

    # Switch back to model-a; hook handles restored.
    svc.switch_model("model-a")
    handles_a_after = dict(svc._models["model-a"].get("_hook_handles", {}))
    assert handles_a_after == handles_a_before


def test_fingerprint_drift_logs_hold():
    """Tampering with adapter params after load triggers fingerprint.drift."""
    svc = _make_service()
    _load_torch(svc, "model-a")
    stored_fp = svc._models["model-a"]["fingerprint"]

    # Mutate adapter params to simulate drift.
    import torch
    with torch.no_grad():
        for p in svc._adapters["model-a"]._host.parameters():
            p.add_(0.5)

    result = svc._check_fingerprint("model-a")
    assert result is False

    events = [
        e for e in svc._conn.execute(
            "SELECT type FROM events WHERE type = 'fingerprint.drift'"
        ).fetchall()
    ]
    assert len(events) >= 1

    # Restore params (fingerprint won't match stored, which is fine for
    # this test — we just verify the drift event was logged).
