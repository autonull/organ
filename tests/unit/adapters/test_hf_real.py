"""P2-1 acceptance: HFAdapter with a real token-level host fixture.

- tokenizer round-trip
- hooks fire at the requested layer
- hidden shape == d_model
- fingerprint stable across reloads
- fixture emits deterministic tokens
- pretrained path: FileNotFoundError when no local model (HOLD, not success)
"""

from __future__ import annotations

import torch

from organforge.adapters.attention_host import (
    CharTokenizer,
    SmallAttentionHost,
)
from organforge.adapters.hf import HFAdapter


def _make_host_adapter(id: str = "hf-real") -> HFAdapter:
    host = SmallAttentionHost(
        vocab_size=99, d_model=32, n_layers=3, n_heads=4, d_ff=128, seed=0
    )
    return HFAdapter(id=id, model=host, tokenizer=CharTokenizer(),
                     bus_layer=1, seed=0)


def test_tokenizer_round_trip_real_host():
    adapter = _make_host_adapter()
    text = "organ growth"
    ids = adapter._tokenizer.encode(text)
    assert adapter._tokenizer.decode(ids) == text


def test_hooks_fire_at_requested_layer():
    """Hook registered at bus layer fires with hidden states of shape d_model."""
    adapter = _make_host_adapter()
    captured = []

    def hook_fn(out):
        captured.append(out)

    handle = adapter.register_hook(adapter.bus_layer, hook_fn)
    try:
        adapter.hidden_states("hello world")
        assert len(captured) == 1
        out = captured[0]
        # Hidden states at bus layer: (batch, seq, d_model)
        assert out.shape[-1] == adapter.d_model
    finally:
        handle.close()


def test_hidden_shape_equals_d_model():
    adapter = _make_host_adapter()
    states = adapter.hidden_states("hello world")
    # states is a nested list; last dim == d_model
    assert len(states) == 1  # batch
    assert len(states[0]) > 0  # seq
    assert len(states[0][0]) == adapter.d_model


def test_fingerprint_stable_across_reloads():
    """Same weights => identical fingerprint across instances (C1)."""
    torch.manual_seed(0)
    h1 = SmallAttentionHost(vocab_size=99, d_model=32, n_layers=3,
                            n_heads=4, d_ff=128, seed=0)
    torch.manual_seed(0)
    h2 = SmallAttentionHost(vocab_size=99, d_model=32, n_layers=3,
                            n_heads=4, d_ff=128, seed=0)
    a1 = HFAdapter(id="fp1", model=h1, tokenizer=CharTokenizer(), seed=0)
    a2 = HFAdapter(id="fp2", model=h2, tokenizer=CharTokenizer(), seed=0)
    assert a1.fingerprint() == a2.fingerprint()
    assert len(a1.fingerprint()) == 64


def test_fixture_emits_deterministic_tokens():
    """Same seed => identical token stream; different prompt => different stream."""
    adapter = _make_host_adapter()
    t1 = list(adapter.generate("hello", {"seed": 5, "max_new": 10}))
    t2 = list(adapter.generate("hello", {"seed": 5, "max_new": 10}))
    assert t1 == t2
    t3 = list(adapter.generate("world", {"seed": 5, "max_new": 10}))
    assert t3 != t1  # different prompt => different output


def test_pretrained_path_missing_is_hold_not_success():
    """from_pretrained on a missing path raises FileNotFoundError (HOLD)."""
    try:
        HFAdapter.from_pretrained(
            id="no-such-model", model_path="/nonexistent/hf/model",
        )
    except FileNotFoundError:
        pass
    else:
        raise AssertionError(
            "from_pretrained on a missing path must raise FileNotFoundError "
            "(HOLD), not report success"
        )
