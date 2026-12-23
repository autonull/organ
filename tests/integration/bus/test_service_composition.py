"""Service-level composition: two organs mount, route one at a time, revert.

Exercises WorkbenchService mount/infer/revert with prototypes (Law-18
confidence routing) rather than legacy always-fire mounts.
"""

from __future__ import annotations

import tempfile

from organforge.bus.router import last_hidden_vector
from organforge.evidence.verify import verify_bundle
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace


def _make_service() -> WorkbenchService:
    root = tempfile.mkdtemp(prefix="organforge-service-demo-")
    return WorkbenchService(workspace=Workspace(root))


def _load_host(svc: WorkbenchService) -> None:
    svc.load_model(
        model_id="host-1", family="torch", tier="B",
        d_model=32, n_layers=4, vocab_size=64, seed=0, bus_layer=2,
    )


def _prototype(svc: WorkbenchService, prompts: list[str]) -> tuple[float, ...]:
    vecs = [
        last_hidden_vector(svc._host_adapter.hidden_states(p))
        for p in prompts
    ]
    width = min(len(v) for v in vecs)
    return tuple(sum(v[i] for v in vecs) / len(vecs) for i in range(width))


def test_two_organs_route_one_revert_identical_and_verify():
    svc = _make_service()
    _load_host(svc)

    prompts = {
        "organ-a": ["Task ALPHA. animal word", "Task ALPHA. object word"],
        "organ-b": ["Task BETA. animal word", "Task BETA. object word"],
    }
    # Train two distinct sockets through the service API.
    svc.train(skill_id="skill-a", organ_id="organ-a", steps=20, lr=0.1,
              seed=0, rank=4, n_samples=4)
    svc.train(skill_id="skill-b", organ_id="organ-b", steps=20, lr=0.1,
              seed=1, rank=4, n_samples=4)

    mixed = [(prompts["organ-a"][0], "organ-a"),
             (prompts["organ-b"][0], "organ-b")]

    # Baseline (QUIET_HOST, no organs mounted).
    base_outputs = [
        svc.infer(prompt=p, model_id="host-1", max_new=6, temperature=0.0)["text"]
        for p, _ in mixed
    ]

    res_a = svc.mount_organ(
        organ_id="organ-a", alpha=1000.0,
        prototype=_prototype(svc, prompts["organ-a"]),
        p_min=-1.0, tau=-1.0,
    )
    res_b = svc.mount_organ(
        organ_id="organ-b", alpha=1000.0,
        prototype=_prototype(svc, prompts["organ-b"]),
        p_min=-1.0, tau=-1.0,
    )
    assert res_a["mounted"] is True and res_a["slot"] == 1
    assert res_b["mounted"] is True and res_b["slot"] == 2

    slots = {"organ-a": 1, "organ-b": 2}
    for prompt, expected in mixed:
        out = svc.infer(prompt=prompt, model_id="host-1", max_new=6,
                        temperature=0.0)
        decision = svc._last_routing_decision
        assert decision is not None
        assert decision["slot"] == slots[expected]
        assert decision["fire"] is True
        assert out["organ_firing"] is True

    # Revert both organs; output must return bit-identical to base.
    assert svc.revert_organ(organ_id="organ-a")["reverted"] is True
    assert svc.revert_organ(organ_id="organ-b")["reverted"] is True
    assert svc._router.active_slot == 0
    after = [
        svc.infer(prompt=p, model_id="host-1", max_new=6, temperature=0.0)["text"]
        for p, _ in mixed
    ]
    assert after == base_outputs

    # Sealed workspace bundle verifies offline.
    verify_bundle(str(svc.workspace.db_path))
    assert svc.verify()["sealed"] is True
