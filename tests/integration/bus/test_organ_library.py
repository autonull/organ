"""P2-3 acceptance: organ library with interference-gated mounting.

- Mount organ 1 (first organ): succeeds, no interference check needed.
- Train organ 2 (interfering): mount with false_fire_on_existing > 0
  => organ.rejected event, no mount.
- Train organ 3 (clean): mount with zero false-fire => succeeds at a
  different slot; both organs coexist; Law-18 never fires both together.
- Revert: output bit-identical to base (I2).
"""

from __future__ import annotations

import tempfile

from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace


def _make_service() -> WorkbenchService:
    root = tempfile.mkdtemp(prefix="organforge-")
    return WorkbenchService(workspace=Workspace(root))


def _load_host(svc: WorkbenchService, model_id: str = "host-1") -> None:
    svc.load_model(
        model_id=model_id, family="torch", tier="B",
        d_model=32, n_layers=4, vocab_size=64, seed=0, bus_layer=2,
    )


def _train_socket(svc: WorkbenchService, skill_id: str) -> dict:
    return svc.train(
        skill_id=skill_id, steps=50, lr=0.1, seed=0,
        rank=4, n_samples=8,
    )


def _rejected_events(svc: WorkbenchService) -> list[dict]:
    rows = svc._conn.execute(
        "SELECT seq, type, payload_json FROM events WHERE type = 'organ.rejected' "
        "ORDER BY seq"
    ).fetchall()
    import json
    return [{"seq": r[0], "type": r[1], "payload": json.loads(r[2])} for r in rows]


def test_first_organ_mounts_without_interference_check():
    """First organ mounts; no existing organs => panel skipped."""
    svc = _make_service()
    _load_host(svc)
    _train_socket(svc, "skill-1")
    result = svc.mount_organ(organ_id="organ-1", alpha=100000.0)
    assert result["mounted"] is True
    assert result.get("rejected", False) is False
    assert result["slot"] == 1

    assert svc._router.active_slot == 0  # route() not yet called


def test_interfering_organ_is_rejected_with_organ_rejected_event():
    """Candidate with false_fire_on_existing > 0 => organ.rejected, no mount."""
    svc = _make_service()
    _load_host(svc)
    _train_socket(svc, "skill-1")
    svc.mount_organ(organ_id="organ-1", alpha=100000.0)

    # Train a second socket (interfering candidate).
    _train_socket(svc, "skill-2")

    # Attempt to mount with measured interference: false fires on organ 1's
    # prompts. The panel must reject.
    result = svc.mount_organ(
        organ_id="organ-2",
        alpha=100000.0,
        interference={
            "own_task_recall": 1.0,
            "false_fire_on_existing": 7,   # fires on organ 1's prompts
            "false_fire_on_neutral": 0,
            "neutral_chat_n": 100,
            "existing_recall_before": {"organ-1": 0.95},
            "existing_recall_after": {"organ-1": 0.90},
            "neutral_kl": 0.0,
        },
        organ_ood=0.9,
        host_ood=0.5,
    )
    assert result["mounted"] is False
    assert result["rejected"] is True
    assert len(result["reasons"]) > 0

    # organ.rejected event must be in the log.
    events = _rejected_events(svc)
    assert len(events) >= 1
    assert events[-1]["payload"]["organ_id"] == "organ-2"

    # organ-2 must NOT be mounted.
    assert not svc._mount_manager.is_mounted("organ-2")
    assert svc._router.active_slot == 0  # QUIET_HOST


def test_clean_second_organ_mounts_at_different_slot():
    """Clean candidate (zero false-fire) mounts at a new slot alongside
    organ 1; Law-18 picks exactly one slot per request."""
    svc = _make_service()
    _load_host(svc)
    _train_socket(svc, "skill-1")
    svc.mount_organ(organ_id="organ-1", alpha=100000.0)

    # Train organ 3 (clean, different task).
    _train_socket(svc, "skill-3")
    result = svc.mount_organ(
        organ_id="organ-3",
        alpha=100000.0,
        interference={
            "own_task_recall": 0.95,
            "false_fire_on_existing": 0,   # no false fire on organ 1
            "false_fire_on_neutral": 0,    # no false fire on neutral
            "neutral_chat_n": 100,
            "existing_recall_before": {"organ-1": 0.95},
            "existing_recall_after": {"organ-1": 0.95},  # no route-steal
            "neutral_kl": 0.0,
        },
        organ_ood=0.9,
        host_ood=0.5,
    )
    assert result["mounted"] is True
    assert result.get("rejected", False) is False
    assert result["slot"] == 2  # different slot from organ-1

    # Both organs mounted.
    assert svc._mount_manager.is_mounted("organ-1")
    assert svc._mount_manager.is_mounted("organ-3")
    assert svc._organs["organ-1"]["slot"] == 1
    assert svc._organs["organ-3"]["slot"] == 2

    # Law-18: route() picks exactly one slot; deterministic per prompt.
    dec1 = svc._router.route("organ-1 task prompt")
    dec1b = svc._router.route("organ-1 task prompt")
    assert dec1 == dec1b
    assert dec1["slot"] in (0, 1, 2)
    assert svc._router.active_slot in (0, 1, 2)


def test_revert_returns_bit_identical_base():
    """Revert removes the hook; subsequent generation matches base (I2)."""
    svc = _make_service()
    _load_host(svc)

    # Base output (QUIET_HOST, no organ).
    base_out = svc.infer(
        prompt="hello", model_id="host-1", max_new=8, temperature=0.0,
    )["text"]

    # Train + mount organ, route to slot 1.
    _train_socket(svc, "skill-1")
    svc.mount_organ(organ_id="organ-1", alpha=100000.0)
    svc._router.route("hello")
    assert svc._router.active_slot == 1
    organ_out = svc.infer(
        prompt="hello", model_id="host-1", max_new=8, temperature=0.0,
    )["text"]

    # Revert.
    rev = svc.revert_organ(organ_id="organ-1")
    assert rev["reverted"] is True
    assert not svc._mount_manager.is_mounted("organ-1")
    assert svc._router.active_slot == 0  # back to QUIET_HOST

    # Generate after revert: must match base exactly (I2 bit-identity).
    after_out = svc.infer(
        prompt="hello", model_id="host-1", max_new=8, temperature=0.0,
    )["text"]
    assert after_out == base_out

    # Hook handle removed for the reverted slot.
    assert 1 not in svc._hook_handles


def test_organ_rejected_event_names_reasons():
    """organ.rejected event carries the panel's reasons."""
    svc = _make_service()
    _load_host(svc)
    _train_socket(svc, "skill-1")
    svc.mount_organ(organ_id="organ-1", alpha=100000.0)
    _train_socket(svc, "skill-2")

    svc.mount_organ(
        organ_id="organ-2",
        alpha=100000.0,
        interference={
            "own_task_recall": 0.5,   # below 0.90 floor
            "false_fire_on_existing": 0,
            "false_fire_on_neutral": 0,
            "neutral_chat_n": 100,
            "existing_recall_before": {"organ-1": 0.95},
            "existing_recall_after": {"organ-1": 0.95},
            "neutral_kl": 0.0,
        },
        organ_ood=0.9,
        host_ood=0.5,
    )
    events = _rejected_events(svc)
    assert len(events) >= 1
    payload = events[-1]["payload"]
    assert payload["organ_id"] == "organ-2"
    assert len(payload["reasons"]) > 0
    assert any("recall" in r.lower() for r in payload["reasons"])
