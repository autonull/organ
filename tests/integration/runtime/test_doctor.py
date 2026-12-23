"""P0-3 integration test: /api/doctor endpoint reflects live environment.

Runs against a real TestClient (create_app) and verifies the doctor
report matches the live service state.
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from organforge.dashboard.server import create_app


def test_doctor_endpoint():
    client = TestClient(create_app())
    r = client.get("/api/doctor")
    assert r.status_code == 200
    report = r.json()
    assert report["status"] == "ok"
    assert "backends" in report
    assert "sandbox" in report
    assert "evidence_db" in report
    assert "models" in report
    assert report["models"] == []


def test_capabilities_endpoint():
    client = TestClient(create_app())
    r = client.get("/api/capabilities")
    assert r.status_code == 200
    caps = r.json()
    assert "backends" in caps
    assert "sandbox" in caps
    assert "evidence_db" in caps
    for info in caps["backends"].values():
        assert info["status"] in ("available", "not_implemented")
        assert info["implementation"] in ("real", "hold")


def test_doctor_after_load_model():
    """Loading a model (stub, no adapter) shows implementation "hold"."""
    client = TestClient(create_app())
    client.post("/api/models/load", json={"id": "stub", "family": "llama.cpp", "tier": "A"})
    r = client.get("/api/doctor")
    assert r.status_code == 200
    report = r.json()
    stub = [m for m in report["models"] if m["id"] == "stub"][0]
    assert stub["adapter_available"] is False
    assert stub["implementation"] == "hold"
    assert stub["hold_reason"] == "no adapter loaded"
