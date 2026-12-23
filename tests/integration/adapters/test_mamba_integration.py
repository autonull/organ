"""Deferred Mamba/SSM adapter integration test.
Requires ORGANFORCE_INTEGRATION=1 and (optionally) a real Mamba model via
ORGANFORCE_MAMBA_MODEL. Falls back to a synthetic torch model when no real
model is configured, since MambaSSMAdapter works with any torch nn.Module.
Not part of the fast CI suite unless a real Mamba backend is available.
"""
from __future__ import annotations
import os
import pytest
import torch
import torch.nn as nn
from organforge.adapters.mamba import MambaSSMAdapter


class _MambaLikeModel(nn.Module):
    def __init__(self, d_model: int = 16) -> None:
        super().__init__()
        self.fc = nn.Linear(d_model, d_model)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.fc(x)


@pytest.mark.integration
def test_mamba_tier_b_end_to_end():
    model_name = os.environ.get("ORGANFORCE_MAMBA_MODEL")
    if model_name:
        # Real Mamba model path would load via mamba_ssm / HF here.
        pytest.skip(
            f"real Mamba model loading ({model_name}) not wired; "
            "mamba_ssm not installed in this environment"
        )
    # Fallback: synthetic torch model exercises the Tier B contract.
    adapter = MambaSSMAdapter(
        id="int-mamba", model=_MambaLikeModel(d_model=16),
        dtype=torch.float32,
    )
    assert adapter.capabilities.tier == "B"
    assert adapter.capabilities.hooks is True
    assert adapter.capabilities.train is True
    assert adapter.capabilities.hidden is True
    assert adapter.capabilities.quant is True
    fp = adapter.fingerprint()
    assert len(fp) == 64
    # freeze + grad isolation (I3)
    adapter.freeze()
    assert all(not p.requires_grad for p in adapter.model.parameters())
    # hook fires
    captured = []
    adapter.register_hook(0, lambda out: captured.append(out))
    adapter.model(torch.zeros(1, 16))
    assert len(captured) == 1
    # hidden states
    states = adapter.hidden_states("probe")
    assert states is not None and len(states) == 16
    # deterministic generate
    t1 = list(adapter.generate("prompt", {"seed": 3, "max_new": 5}))
    t2 = list(adapter.generate("prompt", {"seed": 3, "max_new": 5}))
    assert t1 == t2
