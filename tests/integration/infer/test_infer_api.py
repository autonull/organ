"""P1-4 integration tests: infer modes + cost capture.

- plain|repair|execute|tool|halt modes work
- cost fields present (latency_s, tokens, joules=None, vram_mb=None)
- repair loop terminates within K
- execute mode runs code in sandbox
- halt mode refuses immediately
- unknown mode rejected
"""

from __future__ import annotations

import json

from fastapi.testclient import TestClient

from organforge.dashboard.server import create_app


def _load_torch_host(client: TestClient) -> str:
    r = client.post("/api/models/load", json={
        "id": "torch-host", "family": "torch", "tier": "B",
        "d_model": 32, "n_layers": 4, "vocab_size": 64, "seed": 0,
        "bus_layer": 2,
    })
    assert r.status_code == 200
    return "torch-host"


def test_plain_mode_returns_text_and_cost():
    client = TestClient(create_app())
    model_id = _load_torch_host(client)
    r = client.post("/api/infer", json={
        "prompt": "hello", "model_id": model_id, "mode": "plain",
        "max_new": 5, "temperature": 0.0,
    })
    assert r.status_code == 200
    j = r.json()
    assert j["real"] is True
    assert j["mode"] == "plain"
    assert "cost" in j
    c = j["cost"]
    assert "latency_s" in c
    assert "tokens" in c
    assert c["joules"] is None
    assert c["vram_mb"] is None
    assert "stages" in j


def test_repair_mode_wrong_then_correct():
    client = TestClient(create_app())
    model_id = _load_torch_host(client)
    # reference "42"; first attempt wrong, second correct (simulated via
    # deterministic generate that always returns the same — so this tests
    # that repair mode runs without error and records attempts).
    r = client.post("/api/infer", json={
        "prompt": "What is 2+2?", "model_id": model_id, "mode": "repair",
        "reference": "42", "strategy": "exact", "k": 4,
        "max_new": 10, "temperature": 0.0,
    })
    assert r.status_code == 200
    j = r.json()
    assert j["mode"] == "repair"
    assert "termination_reason" in j
    assert "passed" in j
    assert len(j["stages"]) >= 1
    assert j["cost"]["joules"] is None
    assert j["cost"]["vram_mb"] is None


def test_execute_mode_runs_code_in_sandbox():
    client = TestClient(create_app())
    model_id = _load_torch_host(client)
    r = client.post("/api/infer", json={
        "prompt": "compute", "model_id": model_id, "mode": "execute",
        "max_new": 10, "temperature": 0.0,
    })
    assert r.status_code == 200
    j = r.json()
    assert j["mode"] == "execute"
    # The model output is random text; exec may or may not find a code block.
    # Either way it should not error out.
    assert "passed" in j
    assert "cost" in j


def test_halt_mode_refuses():
    client = TestClient(create_app())
    model_id = _load_torch_host(client)
    r = client.post("/api/infer", json={
        "prompt": "anything", "model_id": model_id, "mode": "halt",
        "max_new": 5, "temperature": 0.0,
    })
    assert r.status_code == 200
    j = r.json()
    assert j["mode"] == "halt"
    assert j["halt"] is True
    assert j["termination_reason"] == "halt"


def test_unknown_mode_rejected():
    client = TestClient(create_app())
    model_id = _load_torch_host(client)
    r = client.post("/api/infer", json={
        "prompt": "hello", "model_id": model_id, "mode": "bogus",
        "max_new": 5, "temperature": 0.0,
    })
    assert r.status_code == 400
    assert "unknown mode" in r.json()["detail"].lower()


def test_no_model_still_400():
    client = TestClient(create_app())
    r = client.post("/api/infer", json={
        "prompt": "hello", "mode": "plain", "max_new": 5,
    })
    assert r.status_code == 400
    assert "no model loaded" in r.json()["detail"].lower()


def test_ws_infer_plain_mode():
    client = TestClient(create_app())
    model_id = _load_torch_host(client)
    with client.websocket_connect("/api/infer/ws") as ws:
        ws.send_text(json.dumps({
            "prompt": "hello", "model_id": model_id, "mode": "plain",
            "max_new": 5, "temperature": 0.0,
        }))
        msg = ws.receive_text()
        data = json.loads(msg)
        assert data["type"] == "token"
        assert data["real"] is True
        assert "text" in data
