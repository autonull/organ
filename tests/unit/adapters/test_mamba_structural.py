"""Deferred Mamba/SSM adapter structural tests (Tier B).
No model download, no network — builds a small nn.Linear model in-process
(torch is installed). Mirrors the HFAdapter structural tests.
- capability flags truthful: hidden/hooks/train/quant, tier="B"
- fingerprint stable across reloads (C1)
- freeze() sets all host parameters requires_grad=False (C5)
- register_hook returns a Handle whose hook fires (C3 hooks truthful)
- hidden_states returns full hidden states (C3 hidden truthful)
- generate produces deterministic tokens
"""
from __future__ import annotations
import torch
import torch.nn as nn
from organforge.adapters.mamba import MambaSSMAdapter


class _TinyMambaModel(nn.Module):
    def __init__(self, d_model: int = 8) -> None:
        super().__init__()
        self.fc = nn.Linear(d_model, d_model)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.fc(x)


def _make_adapter(id: str = "mamba-tiny") -> MambaSSMAdapter:
    return MambaSSMAdapter(
        id=id, model=_TinyMambaModel(d_model=8), dtype=torch.float32,
    )


def test_mamba_capability_flags_truthful_tier_b():
    adapter = _make_adapter()
    cap = adapter.capabilities
    assert cap.tier == "B"
    assert cap.hidden is True
    assert cap.hooks is True
    assert cap.train is True
    assert cap.quant is True


def test_mamba_requires_model():
    try:
        MambaSSMAdapter(id="x", model=None)
    except Exception:
        pass
    else:
        raise AssertionError("expected MambaUnavailable/ValueError for None model")


def test_fingerprint_stable_across_reloads():
    """C1: same weights => identical fingerprint across instances."""
    torch.manual_seed(0)
    a1 = _make_adapter("fp-mamba")
    torch.manual_seed(0)
    a2 = _make_adapter("fp-mamba")
    assert a1.fingerprint() == a2.fingerprint()
    assert len(a1.fingerprint()) == 64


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
    x = torch.zeros(1, 8)
    adapter.model(x)
    assert len(captured) == 1
    handle.close()
    assert handle.active is False


def test_hidden_states_returns_full_states():
    """C3: hidden=True => hidden_states returns non-None states."""
    adapter = _make_adapter()
    states = adapter.hidden_states("hello world")
    assert states is not None
    assert len(states) == 8  # d_model


def test_generate_produces_tokens():
    adapter = _make_adapter()
    tokens = list(adapter.generate("prompt", {"seed": 1, "max_new": 6}))
    assert len(tokens) == 6
    assert all(t.startswith("tok_") for t in tokens)


def test_generate_deterministic_same_seed():
    adapter = _make_adapter()
    t1 = list(adapter.generate("prompt", {"seed": 7, "max_new": 8}))
    t2 = list(adapter.generate("prompt", {"seed": 7, "max_new": 8}))
    assert t1 == t2
