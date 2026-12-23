"""TODO4 F1/F2 regression tests: canonical hook and seed ownership."""

from __future__ import annotations

import torch

from organforge.adapters.attention_host import SmallAttentionHost
from organforge.experiments.hook import OrganHook
from organforge.experiments.runner import ordered_items
from organforge.train.socket_train import TorchSocket, train_socket


def _fixture():
    net = SmallAttentionHost(d_model=16, n_layers=2, n_heads=2, d_ff=32, seed=1)
    sock = TorchSocket(16, rank=2)
    with torch.no_grad():
        sock.A.fill_(1.0)
    return net, sock


def test_hook_injects_once_per_item_not_once_per_run():
    net, sock = _fixture()
    hook = OrganHook(sock, scale=1.0)
    handle = net.blocks[1].register_forward_hook(hook)
    x = torch.tensor([[1, 2, 3]])
    try:
        with torch.no_grad():
            for _ in range(3):
                hook.reset()
                net(x)
                net(torch.cat([x, torch.tensor([[4]])], dim=1))
    finally:
        handle.remove()
    assert hook.stats.requests == 3
    assert hook.stats.injections == 3
    assert hook.stats.skipped_calls == 3


def test_hook_without_reset_does_not_double_inject_or_reinject_second_item():
    net, sock = _fixture()
    hook = OrganHook(sock, scale=1.0)
    handle = net.blocks[1].register_forward_hook(hook)
    x = torch.tensor([[1, 2, 3]])
    try:
        with torch.no_grad():
            hook.reset()
            net(x)
            net(x)
            net(x)
    finally:
        handle.remove()
    assert hook.stats.injections == 1
    assert hook.stats.skipped_calls == 2


def test_zero_socket_hook_is_bit_identical_noop():
    net, _ = _fixture()
    zero = TorchSocket(16, rank=2)
    hook = OrganHook(zero, scale=10.0)
    x = torch.tensor([[1, 2, 3]])
    with torch.no_grad():
        before = net(x).clone()
    handle = net.blocks[1].register_forward_hook(hook)
    try:
        with torch.no_grad():
            hook.reset()
            after = net(x).clone()
    finally:
        handle.remove()
    assert torch.equal(before, after)


def test_socket_init_controlled_by_explicit_seed_before_construction():
    def make(seed):
        torch.manual_seed(seed)
        return TorchSocket(8, rank=2)

    a, a2, b = make(0), make(0), make(1)
    assert torch.equal(a.B, a2.B)
    assert not torch.equal(a.B, b.B)


def test_train_socket_does_not_change_global_rng():
    host = torch.nn.Linear(4, 4)
    torch.manual_seed(9)
    sock = TorchSocket(4, rank=2)
    ds = [(torch.randn(4), torch.randn(4))]
    before = torch.random.get_rng_state()
    train_socket(host, sock, ds, steps=1, seed=999)
    after = torch.random.get_rng_state()
    assert torch.equal(before, after)


def test_ordered_items_explicit_and_seed_dependent():
    items = [{"id": str(i), "prompt": str(i)} for i in (3, 1, 2, 0)]
    first = ordered_items(items, 0)
    same = ordered_items(list(reversed(items)), 0)
    assert [x["id"] for x in first] == [x["id"] for x in same]
    assert sorted(x["id"] for x in first) == ["0", "1", "2", "3"]
    orders = {tuple(x["id"] for x in ordered_items(items, s)) for s in range(6)}
    assert len(orders) > 1


def test_per_step_rule_injects_each_forward_but_still_resets_per_item():
    from organforge.experiments.hook import OrganHook

    net, sock = _fixture()
    hook = OrganHook(sock, scale=1.0, rule="per_step")
    handle = net.blocks[1].register_forward_hook(hook)
    x = torch.tensor([[1, 2, 3]])
    try:
        with torch.no_grad():
            for _ in range(2):
                hook.reset()
                net(x)
                net(x)
                net(x)
    finally:
        handle.remove()
    assert hook.stats.requests == 2
    assert hook.stats.injections == 6
    assert hook.stats.skipped_calls == 0


def test_multi_position_training_dataset_has_one_example_per_answer_token():
    import torch.nn as nn
    from types import SimpleNamespace
    from organforge.experiments.runner import build_training_dataset

    class ToyWrapper(nn.Module):
        def __init__(self):
            super().__init__()
            self.emb = nn.Embedding(32, 4)
            self.head = nn.Linear(4, 32)

        def forward(self, input_ids, layer_override=None):
            return self.emb(input_ids)

        def continue_from_layer(self, hidden_states, start_layer):
            return hidden_states

        def get_logits_from_hidden(self, hidden_states):
            return self.head(hidden_states)

    wrapper = ToyWrapper()
    adapter = SimpleNamespace(
        _encode_ids=lambda text, use_chat_template=False: [ord(c) % 32 for c in text]
    )
    skill = SimpleNamespace(
        train_items=[{"id": "t0", "prompt": "abc", "answer": "de"}]
    )
    prefill_ds, _ = build_training_dataset(
        wrapper, adapter, skill, 0, False, 1.0, 0, target_mode="prefill"
    )
    multi_ds, ids = build_training_dataset(
        wrapper, adapter, skill, 0, False, 1.0, 0, target_mode="multi_position"
    )
    assert len(prefill_ds) == 1
    assert len(multi_ds) == 2 and ids == ["t0"]
    assert all(c.shape == (4,) and t.shape == (4,) for c, t in multi_ds)


def test_paired_binary_stats_exact_mcnemar_and_net_corrections():
    from organforge.evidence.stats import paired_binary_stats

    base = [True, True, False, False, False, False, False, False]
    organ = [True, True, True, False, False, False, False, False]
    stats = paired_binary_stats(base, organ)
    assert stats["discordant_base_wrong_treatment_right"] == 1
    assert stats["discordant_base_right_treatment_wrong"] == 0
    assert stats["net_corrected_items"] == 1
    assert stats["accuracy_diff"] == 0.125
    # One discordant pair cannot be significant two-sided.
    assert stats["mcnemar_exact_p"] == 1.0
    assert stats["significant"] is False


def test_prompt_answer_margin_is_nonnegative_and_deterministic():
    import torch.nn as nn
    from organforge.adapters.hf import HFAdapter
    from organforge.experiments.runner import prompt_answer_margin

    class Tiny(nn.Module):
        def __init__(self):
            super().__init__()
            self.vocab_size = 16
            self.d_model = 8
            self.n_layers = 1
            self.embed = nn.Embedding(self.vocab_size, self.d_model)
            self.head = nn.Linear(self.d_model, self.vocab_size, bias=False)

        def forward(self, input_ids):
            return self.head(self.embed(input_ids))

    adapter = HFAdapter(id="margin-fixture", model=Tiny(), seed=1)
    m1 = prompt_answer_margin(adapter, "hello")
    m2 = prompt_answer_margin(adapter, "hello")
    assert m1 == m2
    assert m1 >= 0.0


def test_inactive_hook_does_not_inject_and_router_at_most_one_fires():
    from organforge.experiments.hook import OrganHook
    net, sock = _fixture()
    h1 = OrganHook(sock, scale=1.0, active=False)
    h2 = OrganHook(sock, scale=1.0, active=True)
    handle = net.blocks[1].register_forward_hook(h1)
    handle2 = net.blocks[1].register_forward_hook(h2)
    x = torch.tensor([[1, 2, 3]])
    try:
        with torch.no_grad():
            h1.reset(); h2.reset()
            net(x)
    finally:
        handle.remove(); handle2.remove()
    assert h1.stats.injections == 0
    assert h2.stats.injections == 1
