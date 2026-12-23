"""M6-5 acceptance: dashboard API via TestClient.

- / returns the SPA
- API endpoints respond (/models/load, /train, /organs/mount|revert,
  /receipts, /verify, /system/pulseflow/agent_brief)
- /api/verify returns sealed receipt (one-click verify)
- agent_brief morning report renders
"""

from __future__ import annotations

from fastapi.testclient import TestClient

from organforge.dashboard.server import create_app


def _client():
    return TestClient(create_app())


def test_spa_root():
    client = _client()
    r = client.get("/")
    assert r.status_code == 200
    assert "OrganForge" in r.text
    assert "Evidence / Verify" in r.text


def test_models_load():
    client = _client()
    # Use torch family (fixture host) which doesn't require model_path
    r = client.post("/api/models/load", json={"id": "m1", "family": "torch", "tier": "B"})
    assert r.status_code == 200
    j = r.json()
    assert j["id"] == "m1"
    assert j["tier"] == "B"


def test_train_endpoint():
    client = _client()
    r = client.post("/api/train", json={"skill_id": "s1"})
    assert r.status_code == 200
    assert r.json()["status"] == "started"


def test_infer_http_endpoint():
    """HTTP fallback for /api/infer must answer POST.

    With no model loaded, /api/infer returns 400 with a named reason
    (P0-2: no echo fallback). With a model loaded, it generates.
    """
    client = _client()
    # No model loaded ⇒ 400 with named reason.
    r = client.post("/api/infer", json={"prompt": "ping", "mode": "guarded"})
    assert r.status_code == 400
    assert "no model loaded" in r.json()["detail"].lower()


def test_organs_mount_revert():
    client = _client()
    r = client.post("/api/organs/mount", json={"organ_id": "o1", "version": "1"})
    assert r.status_code == 200
    assert r.json()["mounted"] is True
    r = client.post("/api/organs/revert", json={"organ_id": "o1"})
    assert r.status_code == 200
    assert r.json()["reverted"] is True


def test_verify_returns_sealed_receipt():
    """One-click verify seals a run (offline CPU verify)."""
    client = _client()
    r = client.post("/api/verify")
    assert r.status_code == 200
    j = r.json()
    assert "sealed" in j
    assert j["sealed"] is True


def test_receipts_list():
    client = _client()
    client.post("/api/models/load", json={"id": "m1"})
    r = client.get("/api/receipts")
    assert r.status_code == 200
    assert "receipts" in r.json()


def test_agent_brief_morning_report():
    client = _client()
    r = client.get("/api/system/pulseflow/agent_brief")
    assert r.status_code == 200
    j = r.json()
    assert j["mode"] == "GUIDED"
    assert j["firewall"] == "active"
    assert "morning_report" in j and "OrganForge morning report" in j["morning_report"]


def test_organ_loop_mount_fire_revert():
    """Real organ loop: load Tier-B host → train socket (frozen host) → mount
    organ → infer (organ fires, output changes) → revert (bit-identical base)
    → verify seals.
    """
    client = _client()
    # 1. Load a Tier-B torch host (creates router + host adapter).
    r = client.post("/api/models/load", json={
        "id": "torch-host", "family": "torch", "tier": "B",
        "d_model": 32, "n_layers": 4, "vocab_size": 64, "seed": 0, "bus_layer": 2,
    })
    assert r.status_code == 200
    assert r.json()["router_active"] is True
    assert r.json()["adapter_available"] is True

    # 2. Train a socket on the frozen host (BaseMut=0, gradient isolation).
    r = client.post("/api/train", json={
        "skill_id": "skill-1", "steps": 50, "lr": 0.1, "seed": 0,
        "rank": 4, "n_samples": 8,
    })
    assert r.status_code == 200
    d = r.json()
    assert d["status"] == "done"
    assert d["host_mutated"] is False, "host must not mutate (BaseMut=0)"
    assert d["socket_grad_nonzero"] is True, "socket must receive gradients"

    # 3. Base output (QUIET_HOST, no organ mounted).
    r = client.post("/api/infer", json={
        "prompt": "hello", "model_id": "torch-host", "max_new": 10,
        "temperature": 0.0,
    })
    assert r.status_code == 200
    base_out = r.json()["text"]
    assert r.json().get("organ_firing") is False

    # 4. Mount the trained organ (slot 1, active_slot=1).
    r = client.post("/api/organs/mount", json={
        "organ_id": "organ-1", "version": "1", "alpha": 100000.0,
    })
    assert r.status_code == 200
    d = r.json()
    assert d["mounted"] is True
    assert d["slot"] == 1
    assert d["socket_trained"] is True

    # 5. Infer with organ firing — output must differ from base.
    r = client.post("/api/infer", json={
        "prompt": "hello", "model_id": "torch-host", "max_new": 10,
        "temperature": 0.0,
    })
    assert r.status_code == 200
    organ_out = r.json()["text"]
    assert r.json().get("organ_firing") is True
    assert organ_out != base_out, "organ output must differ from base"

    # 6. Revert — back to QUIET_HOST, output bit-identical to base.
    r = client.post("/api/organs/revert", json={"organ_id": "organ-1"})
    assert r.status_code == 200
    assert r.json()["reverted"] is True

    # 7. Infer after revert — must match base exactly.
    r = client.post("/api/infer", json={
        "prompt": "hello", "model_id": "torch-host", "max_new": 10,
        "temperature": 0.0,
    })
    assert r.status_code == 200
    assert r.json()["text"] == base_out, "after revert must equal base"
    assert r.json().get("organ_firing") is False

    # 8. Verify seals the run.
    r = client.post("/api/verify")
    assert r.status_code == 200
    assert r.json()["sealed"] is True
