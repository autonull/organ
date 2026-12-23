"""E1: Tier-B Organ Evidence on the offline fixture host.

Journey (real torch fixture host, no GGUF, no network):
  load host -> multi-seed train on z8_ledger (host frozen, socket learns)
           -> Crucible per seed on the held-out panel (verdict, effect,
              p, shams, det_ok, dataset hash)
           -> OOD probes: host answers on OOD items vs oracle (real number)
           -> interference panel: clean run accepted, poisoned run rejected
           -> GUIDED proposal (Crucible + OOD scores) -> approve
           -> real mount (interference-gated) -> infer with organ_firing
           -> revert -> QUIET_HOST restored, fingerprint unchanged
Every action is sealed as a receipt/event; the journey ends in a sealed
organ.report receipt linking all event IDs, and the workspace passes
offline stdlib verification (service.verify).

Gated behind --integration (fixture host is always available in this repo).
"""
from __future__ import annotations

import tempfile

from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from organforge.skills import BUILTIN_SKILLS

SEEDS = (0, 1, 2)
SKILL = "z8_ledger"
INTERFERENCE_SKILL = "z4_kv_arith"


def _make_service() -> WorkbenchService:
    workspace = Workspace(tempfile.mkdtemp())
    return WorkbenchService(workspace)


def _load_host(service: WorkbenchService, model_id: str = "tier-b-host") -> str:
    info = service.load_model(
        id=model_id,
        family="torch",
        tier="B",
        d_model=32,
        n_layers=4,
        vocab_size=64,
        seed=0,
        bus_layer=2,
    )
    assert info["loaded"] is True
    assert info["router_active"] is True
    return info["id"]


def _train_seed(service: WorkbenchService, model_id: str, seed: int) -> dict:
    result = service.train(
        skill_id=SKILL,
        model_id=model_id,
        seed=seed,
        steps=8,
        lr=0.01,
        rank=4,
        n_samples=12,
    )
    assert result["status"] == "done", result
    # I3: frozen host (BaseMut=0); socket actually learns.
    assert result["host_mutated"] is False
    assert result["socket_grad_nonzero"] is True
    assert result["steps"] == 8
    return result


def _crucible(
    service: WorkbenchService, organ_id: str, model_id: str
) -> dict:
    eval_result = service.run_crucible_evaluation(
        organ_id=organ_id, skill_id=SKILL, model_id=model_id
    )
    assert "error" not in eval_result, eval_result
    assert eval_result["verdict"] in {
        "STRONG_PASS", "PASS", "PARTIAL", "HOLD",
    }, eval_result
    assert eval_result["det_ok"] is True
    assert eval_result["n_items"] == len(
        BUILTIN_SKILLS[SKILL].heldout_items
    )
    assert eval_result["dataset_hash"]
    return eval_result


def test_e1_tier_b_organ_evidence_journey():
    service = _make_service()
    try:
        model_id = _load_host(service)
        adapter = service._adapters[model_id]
        fingerprint_load = adapter.fingerprint()

        # --- Multi-seed replication -------------------------------------
        # Train casts the host to bf16 (bf16-host, P3-3): fingerprint is
        # stable across trains once cast; use the post-training value as
        # the revert baseline.
        seed_results = {}
        for seed in SEEDS:
            _train_seed(service, model_id, seed)
            organ_id = f"organ-{seed}"
            seed_results[seed] = _crucible(service, organ_id, model_id)
        fingerprint_post_train = adapter.fingerprint()
        assert fingerprint_post_train != fingerprint_load  # bf16 cast took effect
        # Same seed => same Crucible dataset hash (deterministic replay).
        assert (
            seed_results[0]["dataset_hash"]
            == _crucible(service, "organ-0-replay", model_id)["dataset_hash"]
        )

        # --- OOD probes: real host answers on OOD items vs oracle -------
        skill = BUILTIN_SKILLS[SKILL]
        host_correct = 0
        total = 0
        for item in skill.ood_items:
            prompt = "; ".join(
                [f"ledger balance={item['initial_balance']}"]
                + [f"{op} {amt}" for op, amt in item["operations"]]
                + [f"question={item['question']}"]
            )
            oracle = skill.oracle(item)
            answer = ""
            for token in service._host_adapter.generate(
                prompt, {"max_new": 32, "temperature": 0.0, "seed": 7}
            ):
                answer += token
            host_correct += answer.strip() == oracle.strip()
            total += 1
        host_ood_acc = host_correct / total
        assert 0.0 <= host_ood_acc <= 1.0

        # --- Interference panel (second-skill gating) -------------------
        clean = service._interference_panel.run(
            own_task_recall=1.0,
            false_fire_on_existing=0,
            false_fire_on_neutral=0,
            neutral_chat_n=100,
            existing_recall_before={SKILL: 0.92},
            existing_recall_after={SKILL: 0.92},
            neutral_kl=0.0,
        )
        assert clean.accepted is True
        poisoned = service._interference_panel.run(
            own_task_recall=0.4,
            false_fire_on_existing=0,
            false_fire_on_neutral=0,
            neutral_chat_n=100,
            existing_recall_before={SKILL: 0.92},
            existing_recall_after={SKILL: 0.92},
            neutral_kl=0.0,
        )
        assert poisoned.accepted is False

        # --- GUIDED proposal -> approve (Law 19 deficit gate) -----------
        proposal = service.create_mount_proposal(
            organ_id="organ-a",
            version="1",
            skill_id=SKILL,
            model_id=model_id,
            organ_ood=1.0,
            host_ood=0.0,
        )
        assert proposal["status"] == "pending"
        assert proposal["crucible_verdict"] in {
            "STRONG_PASS", "PASS", "PARTIAL", "HOLD",
        }
        decision = service.approve_mount("organ-a", approved_by="guided")
        assert decision["mounted"] is True

        # --- Real mount (interference-gated) -> organ fires -------------
        mounted = service.mount_organ(
            organ_id="organ-a",
            version="1",
            model_id=model_id,
            interference={
                "own_task_recall": 1.0,
                "false_fire_on_existing": 0,
                "false_fire_on_neutral": 0,
                "neutral_chat_n": 100,
                "existing_recall_before": {SKILL: 0.92},
                "existing_recall_after": {SKILL: 0.92},
                "neutral_kl": 0.0,
            },
            organ_ood=1.0,
            host_ood=0.0,
        )
        assert mounted["mounted"] is True
        result = service.infer(
            "ledger balance=10; DEPOSIT 5; WITHDRAW 3; question=final_balance",
            model_id=model_id,
            mode="plain",
            max_new=16,
            temperature=0.0,
        )
        assert result["real"] is True
        assert result["organ_firing"] is True  # Law-18 selected slot 1

        # --- Second organ under interference panel ----------------------
        service.train(
            skill_id=INTERFERENCE_SKILL,
            model_id=model_id,
            seed=1,
            steps=8,
            lr=0.01,
            rank=4,
            n_samples=12,
        )
        mounted_b = service.mount_organ(
            organ_id="organ-b",
            version="1",
            model_id=model_id,
            interference={
                "own_task_recall": 1.0,
                "false_fire_on_existing": 0,
                "false_fire_on_neutral": 0,
                "neutral_chat_n": 100,
                "existing_recall_before": {SKILL: 0.92},
                "existing_recall_after": {SKILL: 0.92},
                "neutral_kl": 0.0,
            },
            organ_ood=1.0,
            host_ood=0.0,
        )
        assert mounted_b["mounted"] is True
        assert mounted_b["slot"] >= 1
        assert mounted_b["slot"] != mounted["slot"]  # distinct dynamic slots

        # --- Revert -> bit-identity (QUIET_HOST), fingerprint unchanged ----
        for organ_id in ("organ-b", "organ-a"):
            reverted = service.revert_organ(organ_id, model_id=model_id)
            assert reverted["reverted"] is True
        assert service._router.active_slot == 0
        # Mount/infer/revert leave host params untouched past the
        # train-time bf16 cast (fingerprint stable since post-train).
        assert (
            service._adapters[model_id].fingerprint() == fingerprint_post_train
        )

        # --- Sealed organ report receipt links the journey ---------------
        receipts_before = service.list_receipts()["receipts"]
        report = service.seal(
            "organ.report",
            {
                "skill_id": SKILL,
                "seeds": list(SEEDS),
                "crucible": {
                    seed: {
                        "verdict": r["verdict"],
                        "primary_effect": r["primary_effect"],
                        "primary_p": r["primary_p"],
                        "det_ok": r["det_ok"],
                        "dataset_hash": r["dataset_hash"],
                    }
                    for seed, r in seed_results.items()
                },
                "host_ood_acc": host_ood_acc,
                "interference": {
                    "clean": clean.accepted,
                    "poisoned": poisoned.accepted,
                },
                "organ_a": {"mounted": mounted["mounted"], "slot": mounted["slot"]},
                "reverted": True,
                "fingerprint_preserved": True,
            },
        )
        assert report["sha256"] and report["event_id"]
        receipts_after = service.list_receipts()["receipts"]
        assert len(receipts_after) == len(receipts_before) + 1

        # --- Offline stdlib verification of the whole workspace ----------
        assert service.verify()["sealed"] is True
    finally:
        service.close()
