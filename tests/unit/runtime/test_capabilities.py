"""P0-3 unit tests: capability registry + doctor.

Tests that WorkbenchService.capabilities() / doctor() reflect the live
environment: available backends report status "available" + implementation
"real", missing backends report "not_implemented" + "hold" (never success).
"""

from __future__ import annotations

import tempfile

from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace


def test_capabilities_available_backends_are_real():
    """Backends that are importable report status "available"."""
    with Workspace(tempfile.mkdtemp()) as ws:
        svc = WorkbenchService(workspace=ws)
        caps = svc.capabilities()
        for family, info in caps["backends"].items():
            assert "status" in info
            assert "implementation" in info
            assert "hold_reason" in info
            assert info["status"] in ("available", "not_implemented")
            assert info["implementation"] in ("real", "hold")
            if info["status"] == "available":
                assert info["implementation"] == "real"
                assert info["hold_reason"] is None
            else:
                assert info["implementation"] == "hold"
                assert info["hold_reason"] is not None


def test_capabilities_has_sandbox_and_evidence_db():
    with Workspace(tempfile.mkdtemp()) as ws:
        svc = WorkbenchService(workspace=ws)
        caps = svc.capabilities()
        assert "sandbox" in caps
        assert "available" in caps["sandbox"]
        assert "hold_reason" in caps["sandbox"]
        assert caps["evidence_db"] == "healthy"


def test_capabilities_include_tier():
    with Workspace(__import__("tempfile").mkdtemp()) as ws:
        svc = WorkbenchService(workspace=ws)
        caps = svc.capabilities()
        for info in caps["backends"].values():
            assert info["tier"] in ("A", "B")


def test_doctor_reflects_live_environment():
    """doctor() returns status ok with backends, sandbox, evidence_db, models."""
    with Workspace(tempfile.mkdtemp()) as ws:
        svc = WorkbenchService(workspace=ws)
        report = svc.doctor()
        assert report["status"] == "ok"
        assert "backends" in report
        assert "sandbox" in report
        assert "evidence_db" in report
        assert "models" in report
        assert isinstance(report["models"], list)
        # No models loaded yet -> empty list.
        assert report["models"] == []


def test_doctor_models_show_hold_without_adapter():
    """A model entry without an adapter reports implementation "hold"."""
    with Workspace(tempfile.mkdtemp()) as ws:
        svc = WorkbenchService(workspace=ws)
        # Load a llama.cpp model without a GGUF path -> stub, no adapter.
        svc.load_model(model_id="stub", family="llama.cpp", tier="A")
        report = svc.doctor()
        stub = [m for m in report["models"] if m["id"] == "stub"][0]
        assert stub["adapter_available"] is False
        assert stub["implementation"] == "hold"
        assert stub["hold_reason"] == "no adapter loaded"

