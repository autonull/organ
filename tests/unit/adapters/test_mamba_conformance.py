"""Deferred Mamba/SSM adapter conformance (C1-C5).
Uses MambaSSMAdapter with a tiny synthetic torch model — no model download,
no network. A Tier B adapter passes C1-C5 and registers; a
nondeterministic proxy is refused.
"""

from __future__ import annotations
import torch
import torch.nn as nn
from organforge.adapters.mamba import MambaSSMAdapter
from organforge.bus.capabilities import CapabilitySet
from organforge.bus.conformance import (
    AdapterRegistry,
    ConformanceError,
    ConformanceRunner,
)

_PROBES = [
    {"prompt": "mamba conformance alpha", "cfg": {"seed": 1, "max_new": 8}},
    {"prompt": "mamba conformance beta", "cfg": {"seed": 2, "max_new": 8}},
]


class _TinyMambaModel(nn.Module):
    def __init__(self, d_model: int = 8) -> None:
        super().__init__()
        self.fc = nn.Linear(d_model, d_model)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.fc(x)


def _make_mamba_adapter(id: str = "mamba-tiny") -> MambaSSMAdapter:
    torch.manual_seed(0)
    return MambaSSMAdapter(
        id=id, model=_TinyMambaModel(d_model=8), dtype=torch.float32,
    )


class BrokenNondetMamba:
    """Declares Tier B but has a time-varying fingerprint (C1 fails)."""
    family = "broken-nondet-mamba"
    capabilities = CapabilitySet(
        hidden=True, hooks=True, train=True, quant=True, tier="B",
    )
    def __init__(self, id: str = "broken-nondet-mamba") -> None:
        self.id = id
    def fingerprint(self) -> str:
        import time
        return str(time.time_ns())
    def generate(self, prompt: str, cfg: dict):
        yield "tok_0"
    def hidden_states(self, prompt: str):
        return [0.0]
    def register_hook(self, layer: int, fn: object) -> object:
        return object()
    def freeze(self) -> None:
        pass


def test_mamba_adapter_passes_conformance_registered():
    """Mamba Tier B adapter passes C1-C5 and is registered."""
    adapter = _make_mamba_adapter()
    registry = AdapterRegistry()
    result = registry.register(adapter, _PROBES)
    assert result.passed is True, result.failures
    assert result.c1_fingerprint_stable is True
    assert result.c2_i0_determinism is True
    assert result.c3_capability_truthful is True
    assert result.c4_streaming_parity is True
    assert result.c5_freeze_correct is True
    assert result.certified_paths
    assert registry.is_registered("mamba-tiny")


def test_nondeterministic_mamba_adapter_refused():
    adapter = BrokenNondetMamba()
    registry = AdapterRegistry()
    try:
        registry.register(adapter, _PROBES)
    except ConformanceError:
        pass
    else:
        raise AssertionError("non-deterministic Mamba adapter must be refused")
    assert registry.is_registered("broken-nondet-mamba") is False
    assert "broken-nondet-mamba" not in registry.list()


def test_mamba_conformance_result_records_failures():
    adapter = BrokenNondetMamba()
    runner = ConformanceRunner(adapter, _PROBES)
    result = runner.run()
    assert result.passed is False
    assert result.c1_fingerprint_stable is False
    assert result.c3_capability_truthful is True
    assert result.c4_streaming_parity is True
    assert result.c5_freeze_correct is True
