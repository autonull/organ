"""Tests for end-to-end socket training (TODO7 impact track)."""

from __future__ import annotations

import torch

from organforge.experiments.runner import ExperimentConfig, get_skill
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import TorchSocket


class _TinyWrapper(torch.nn.Module):
    def __init__(self, d_model: int = 8, vocab: int = 16) -> None:
        super().__init__()
        self.emb = torch.nn.Embedding(16, d_model)
        self.proj = torch.nn.Linear(d_model, d_model, bias=False)
        self.head = torch.nn.Linear(d_model, vocab, bias=False)
        self._device = next(self.parameters()).device

    def forward(self, input_ids, layer_override=None):
        h = self.proj(self.emb(input_ids))
        return h if layer_override is not None else self.head(h)[:, -1, :]

    def continue_from_layer(self, hidden, start_layer=None):
        return self.proj(hidden)

    def get_logits_from_hidden(self, hidden):
        return self.head(hidden)


class _TinyAdapter:
    def _encode_ids(self, text, use_chat_template=False):
        return [ord(c) % 16 for c in text] or [0]


def test_e2e_training_updates_only_socket():
    torch.manual_seed(0)
    wrapper = _TinyWrapper()
    adapter = _TinyAdapter()
    items = [
        {"prompt": "ab", "answer": "cd"},
        {"prompt": "ef", "answer": "gh"},
    ]
    socket = TorchSocket(8, rank=2)
    result = train_socket_e2e(
        wrapper, adapter, socket, items,
        bus_layer=0, use_chat_template=False,
        scale=5.0, steps=5, lr=0.02, seed=0,
    )
    assert result.host_mutated is False
    assert result.host_grads_all_none is True
    assert result.socket_grad_nonzero is True
    assert result.steps == 5
    assert socket.is_zero is False


def test_answer_sequence_training_updates_only_socket():
    torch.manual_seed(0)
    wrapper = _TinyWrapper()
    adapter = _TinyAdapter()
    items = [
        {"prompt": "ab", "answer": "cd ef"},
        {"prompt": "ef", "answer": "gh ij"},
    ]
    socket = TorchSocket(8, rank=2, b_init="fixed")
    result = train_socket_e2e(
        wrapper, adapter, socket, items,
        bus_layer=0, use_chat_template=False,
        scale=5.0, steps=5, lr=0.02, seed=0,
        target_mode="answer_sequence", minibatch=2,
        answer_final_weight=10.0,
    )
    assert result.host_mutated is False
    assert result.host_grads_all_none is True
    assert result.socket_grad_nonzero is True
    assert socket.is_zero is False


def test_per_step_answer_sequence_training():
    torch.manual_seed(0)
    wrapper = _TinyWrapper()
    adapter = _TinyAdapter()
    items = [
        {"prompt": "ab", "answer": "cd ef"},
        {"prompt": "ef", "answer": "gh ij"},
    ]
    socket = TorchSocket(8, rank=2, b_init="fixed")
    result = train_socket_e2e(
        wrapper, adapter, socket, items,
        bus_layer=0, use_chat_template=False,
        scale=5.0, steps=5, lr=0.02, seed=0,
        target_mode="answer_sequence", minibatch=2,
        injection_mode="per_step",
    )
    assert result.host_mutated is False
    assert result.host_grads_all_none is True
    assert result.socket_grad_nonzero is True
    assert socket.is_zero is False


def test_ce_e2e_config_and_public_skill_registered():
    cfg = ExperimentConfig(
        model_id="SmolLM2-135M-Instruct", model_path="x",
        skill_id="hf_public_agnews_instruct", trainer="ce_e2e",
        device="cuda",
    )
    assert cfg.to_dict()["trainer"] == "ce_e2e"
    assert cfg.to_dict()["device"] == "cuda"
    skill = get_skill("hf_public_agnews_instruct")
    assert skill is not None and skill.leakage_audit["leakage_free"] is True
