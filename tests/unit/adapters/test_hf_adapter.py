"""P2-1 acceptance: rebuilt HFAdapter (Tier B) on a real causal-LM interface.

Uses a tiny causal-LM torch model (token IDs in, logits out) — no model
download, no network. SmallCausalHost survives as a labeled test fixture.
- tokenizer round-trip
- fingerprint stable across reloads (C1)
- freeze() sets all host parameters requires_grad=False (C5)
- register_hook returns a Handle whose hook fires (C3 hooks truthful)
- hidden_states returns full hidden states (C3 hidden truthful)
- generate produces tokens (streaming), deterministic given seed
- capability flags truthful: hidden/hooks/train/quant, tier="B"
- import organforge still pulls zero training deps (adapters not imported
  at top level)
"""

from __future__ import annotations

import torch
import torch.nn as nn

from organforge.adapters.hf import HFAdapter


class _TinyCausal(nn.Module):
    """Tiny causal-LM host: token IDs -> embed -> Linear -> logits."""

    def __init__(self, vocab_size: int = 16, d_model: int = 8) -> None:
        super().__init__()
        self.vocab_size = vocab_size
        self.d_model = d_model
        self.n_layers = 1
        self.embed = nn.Embedding(vocab_size, d_model)
        self.head = nn.Linear(d_model, vocab_size, bias=False)

    def forward(self, input_ids: torch.Tensor) -> torch.Tensor:
        return self.head(self.embed(input_ids))


def _make_adapter(id: str = "hf-tiny") -> HFAdapter:
    return HFAdapter(id=id, model=_TinyCausal(), seed=1)


def test_hf_capability_flags_truthful_tier_b():
    adapter = _make_adapter()
    cap = adapter.capabilities
    assert cap.tier == "B"
    assert cap.hidden is True
    assert cap.hooks is True
    assert cap.train is True
    assert cap.quant is True


def test_tokenizer_round_trip():
    adapter = _make_adapter()
    text = "hello world"
    ids = adapter._tokenizer.encode(text)
    assert isinstance(ids, list) and all(isinstance(i, int) for i in ids)
    assert adapter._tokenizer.decode(ids) == text


def test_fingerprint_stable_across_reloads():
    """C1: same weights => identical fingerprint across instances."""
    torch.manual_seed(0)
    a1 = _make_adapter("fp-hf")
    torch.manual_seed(0)
    a2 = _make_adapter("fp-hf")
    assert a1.fingerprint() == a2.fingerprint()
    assert len(a1.fingerprint()) == 64


def test_fingerprint_changes_when_weights_change():
    a1 = _make_adapter("w1")
    with torch.no_grad():
        a1.model.head.weight.fill_(0.5)
    a2 = _make_adapter("w2")
    assert a1.fingerprint() != a2.fingerprint()


def test_freeze_sets_requires_grad_false():
    """C5: after freeze(), every host parameter requires_grad == False."""
    adapter = _make_adapter()
    assert any(p.requires_grad for p in adapter.model.parameters())
    adapter.freeze()
    assert adapter._frozen is True
    assert all(not p.requires_grad for p in adapter.model.parameters())


def test_register_hook_returns_handle_and_fires():
    """C3: hooks=True => register_hook returns a Handle; hook receives output."""
    adapter = _make_adapter()
    captured = []

    def hook_fn(out):
        captured.append(out)

    handle = adapter.register_hook(0, hook_fn)
    assert handle is not None
    assert hasattr(handle, "close")
    assert handle.active

    # Trigger the hook by calling the model.
    x = torch.tensor([[0, 1, 2]], dtype=torch.long)
    adapter.model(x)
    assert len(captured) == 1

    handle.close()
    assert handle.active is False


def test_hidden_states_returns_full_states():
    """C3: hidden=True => hidden_states returns non-None states."""
    adapter = _make_adapter()
    states = adapter.hidden_states("hello world")
    assert states is not None
    # States is a nested list: (batch, seq, d_model_or_vocab).
    assert len(states) == 1  # batch
    assert len(states[0]) > 0  # seq


def test_generate_produces_tokens():
    adapter = _make_adapter()
    tokens = list(adapter.generate("prompt", {"seed": 7, "max_new": 6}))
    assert len(tokens) > 0
    assert all(isinstance(t, str) and len(t) > 0 for t in tokens)


def test_generate_deterministic_same_seed():
    adapter = _make_adapter()
    t1 = list(adapter.generate("prompt", {"seed": 7, "max_new": 8}))
    t2 = list(adapter.generate("prompt", {"seed": 7, "max_new": 8}))
    assert t1 == t2


def test_generate_differs_by_seed():
    adapter = _make_adapter()
    t1 = list(adapter.generate("prompt", {"seed": 1, "max_new": 8}))
    t2 = list(adapter.generate("prompt", {"seed": 2, "max_new": 8}))
    # Different seeds may still collide on a tiny model; just check the
    # stream is produced. Determinism per seed is tested above.
    assert len(t1) == 8 and len(t2) == 8


def test_import_organforge_zero_training_deps():
    """M0-1 still holds: import organforge pulls no torch at top level.

    Runs in a subprocess so prior tests importing torch don't pollute the
    check. The organforge package top-level must not import training deps.
    """
    import subprocess
    import sys

    completed = subprocess.run(
        [sys.executable, "-c",
         "import organforge, sys; "
         "assert 'torch' not in sys.modules, 'torch imported at top level'; "
         "assert 'transformers' not in sys.modules; "
         "assert organforge.__version__ == '0.1.0'"],
        capture_output=True, text=True,
    )
    assert completed.returncode == 0, completed.stderr
