"""Tests for TODO8 §2 consolidation and T5 exact cores (CPU only)."""

from __future__ import annotations

import json
from pathlib import Path

import torch

from organforge.experiments.hook import OrganHook
from organforge.experiments.runner import ExperimentConfig, expand_conditions, get_skill
from organforge.grounding.exact_core_solver import (
    solve_boolean_expression,
    verify_gsm8k_derivation,
)
from organforge.skills.hf_exact_core import EXACT_CORE_SKILLS
from organforge.train.socket_train import TorchSocket, zero_init_socket_is_noop

ROOT = Path(__file__).resolve().parents[3]


def test_deterministic_b_init_and_zero_init_noop():
    a = TorchSocket(16, rank=4, b_init="fixed")
    b = TorchSocket(16, rank=4, b_init="fixed")
    o = TorchSocket(16, rank=4, b_init="orthonormal")
    assert torch.equal(a.B, b.B)
    assert not torch.equal(a.B, o.B)
    assert a.is_zero and b.is_zero and o.is_zero
    core = torch.randn(16)
    assert zero_init_socket_is_noop(a, core)
    assert zero_init_socket_is_noop(o, core)


def test_inference_hook_keeps_no_autograd_graph():
    sock = TorchSocket(8, rank=2, b_init="fixed")
    with torch.no_grad():
        sock.A.copy_(torch.ones_like(sock.A) * 0.01)
    hook = OrganHook(sock, scale=10.0)
    hook.reset()
    hidden = torch.ones(1, 3, 8, requires_grad=True)
    out = hook(None, None, hidden)
    assert out.grad_fn is None
    assert hook.stats.injections == 1


def test_condition_presets():
    assert expand_conditions(["controls"]) == ["base", "organ", "sham", "null"]
    assert expand_conditions(["full"]) == [
        "base", "organ", "sham", "null", "prompt_only", "matched_lora"
    ]
    cfg = ExperimentConfig(
        model_id="m", model_path="m", skill_id="s",
        device="auto", b_init="fixed", prereg_path="p",
    )
    d = cfg.to_dict()
    assert d["b_init"] == "fixed" and d["prereg_path"] == "p"


def test_public_slice_manifest_and_leakage_free():
    m = json.loads(
        (ROOT / "organforge/skills/public_data/manifest.json").read_text()
    )
    assert m["format"] == "organforge-public-slices-v1"
    assert all(t["leakage_free"] for t in m["targets"].values())
    agnews = m["targets"]["agnews"]
    assert agnews["split_sizes"]["full_test"] == 7344
    skill = get_skill("hf_public_agnews_instruct")
    assert len(skill.full_test_items) == 7344
    assert get_skill("hf_public_trec_instruct") is not None
    assert get_skill("hf_public_dbpedia_instruct") is not None


def test_exact_core_hf_skills_certified():
    assert set(EXACT_CORE_SKILLS) == {"hf_exact_z8_ledger", "hf_exact_z4_kv_arith"}
    for skill in EXACT_CORE_SKILLS.values():
        assert skill.leakage_audit["leakage_free"] is True
        assert skill.panel().passes_nn
        items = (skill.train_items + skill.heldout_items
                 + skill.confirmation_items + skill.fresh_ood_items)
        assert all(skill.derivation_verifies(it) for it in items)
        assert get_skill(skill.id) is skill


def test_exact_core_solvers():
    r = solve_boolean_expression(
        "Evaluate the boolean expression and answer True or False.\n"
        "not True or False or ( False ) is\nAnswer with one word."
    )
    assert r["solved"] and r["answer"] == "False"
    assert verify_gsm8k_derivation(
        "Natalia sold 48 <<48/2=24>>, then 20 <<48-20=28>>.\n#### 28", "28"
    )["certified"]
    assert not verify_gsm8k_derivation(
        "Natalia sold 48 <<48/2=25>>.\n#### 25", "25"
    )["certified"]
