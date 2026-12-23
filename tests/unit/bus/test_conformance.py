"""M1-2 acceptance: C1–C5 conformance runner + AdapterRegistry.

- passing adapter (DeterministicStubAdapter Tier B proxy) registered, all
  checks pass, certified_paths recorded
- a llama.cpp-like adapter passes (fingerprint stable, Tier A truthful)
- deliberately broken stub refused: ConformanceError raised, adapter NOT
  added (no silent fallback)
  * non-deterministic fingerprint -> C1 fails
  * hooks=True declared but register_hook returns None -> C3 fails
"""

from __future__ import annotations

import torch
import torch.nn as nn

from organforge.adapters.hf import HFAdapter
from organforge.adapters.stub import (
    DeterministicStubAdapter,
    NonDeterministicStubAdapter,
)
from organforge.bus.capabilities import CapabilitySet
from organforge.bus.conformance import (
    AdapterRegistry,
    ConformanceError,
    ConformanceRunner,
)
from organforge.bus.protocols import ModelAdapter


class _TinyHFModel(nn.Module):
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


_PROBES = [
    {"prompt": "conformance alpha", "cfg": {"seed": 1, "max_new": 8}},
    {"prompt": "conformance beta", "cfg": {"seed": 2, "max_new": 8}},
]


def _make_hf_adapter(id: str = "hf-tiny") -> HFAdapter:
    torch.manual_seed(0)
    return HFAdapter(id=id, model=_TinyHFModel(), seed=1)


def _make_passing_result_stub() -> DeterministicStubAdapter:
    return DeterministicStubAdapter(id="stub-tier-b")


class LlamaLikeAdapter:
    """A fake llama.cpp-like Tier A adapter (no real llama-cpp needed)."""

    family = "llama.cpp-like"
    capabilities = CapabilitySet(
        hidden=True, hooks=False, train=False, quant=True, tier="A",
    )
    degraded_perception = True

    def __init__(self, id: str = "llama-like-7b") -> None:
        self.id = id
        self.n_params = 7_000_000_000
        self.d_model = 4096
        self.n_layers = 32
        self._frozen = False

    def fingerprint(self) -> str:
        from hashlib import sha256

        return sha256(
            f"{self.id}:{self.n_params}:{self.d_model}:{self.n_layers}".encode()
        ).hexdigest()

    def generate(self, prompt: str, cfg: dict):
        max_new = int((cfg or {}).get("max_new", 8))
        from hashlib import sha256

        digest = sha256(f"{self.id}:{prompt}".encode()).digest()
        for i in range(max_new):
            yield f"tok_{digest[i % len(digest)] % 100}"

    def hidden_states(self, prompt: str):
        return [0.0] * self.d_model

    def register_hook(self, layer: int, fn: object) -> None:
        return None

    def freeze(self) -> None:
        self._frozen = True

    def reload(self) -> "LlamaLikeAdapter":
        return LlamaLikeAdapter(id=self.id)


class BrokenNondetAdapter:
    """Declares Tier B but has a time-varying fingerprint (C1 fails)."""

    family = "broken-nondet"
    capabilities = CapabilitySet(
        hidden=True, hooks=True, train=True, quant=True, tier="B",
    )

    def __init__(self, id: str = "broken-nondet") -> None:
        self.id = id

    def fingerprint(self) -> str:
        import time

        return str(time.time_ns())  # not a stable SHA-256

    def generate(self, prompt: str, cfg: dict):
        yield "tok_0"

    def hidden_states(self, prompt: str):
        return [0.0]

    def register_hook(self, layer: int, fn: object) -> object:
        return object()

    def freeze(self) -> None:
        pass


class HooksLieAdapter:
    """Declares hooks=True but register_hook returns None (C3 fails)."""

    family = "hooks-lie"
    capabilities = CapabilitySet(
        hidden=True, hooks=True, train=False, quant=True, tier="B",
    )

    def __init__(self, id: str = "hooks-lie") -> None:
        self.id = id

    def fingerprint(self) -> str:
        from hashlib import sha256

        return sha256(self.id.encode()).hexdigest()

    def generate(self, prompt: str, cfg: dict):
        yield "tok_0"

    def hidden_states(self, prompt: str):
        return [0.0]

    def register_hook(self, layer: int, fn: object) -> None:
        return None

    def freeze(self) -> None:
        pass


def test_deterministic_stub_registered_all_checks_pass():
    adapter = _make_passing_result_stub()
    registry = AdapterRegistry()
    result = registry.register(adapter, _PROBES)
    assert result.passed is True
    assert result.c1_fingerprint_stable is True
    assert result.c2_i0_determinism is True
    assert result.c3_capability_truthful is True
    assert result.c4_streaming_parity is True
    assert result.c5_freeze_correct is True
    assert result.certified_paths  # non-empty certified paths (C2)
    assert registry.is_registered("stub-tier-b")
    assert registry.get("stub-tier-b") is adapter


def test_llama_like_tier_a_registered():
    adapter = LlamaLikeAdapter()
    registry = AdapterRegistry()
    result = registry.register(adapter, _PROBES)
    assert result.passed is True, result.failures
    assert result.c1_fingerprint_stable is True
    assert result.c3_capability_truthful is True  # hooks=False -> register_hook None is truthful
    assert registry.is_registered("llama-like-7b")


def test_nondeterministic_adapter_refused():
    adapter = BrokenNondetAdapter()
    registry = AdapterRegistry()
    try:
        registry.register(adapter, _PROBES)
    except ConformanceError:
        pass
    else:
        raise AssertionError("non-deterministic adapter must be refused")
    assert registry.is_registered("broken-nondet") is False
    assert "broken-nondet" not in registry.list()


def test_hooks_lie_adapter_refused():
    adapter = HooksLieAdapter()
    registry = AdapterRegistry()
    try:
        registry.register(adapter, _PROBES)
    except ConformanceError:
        pass
    else:
        raise AssertionError("hooks=True with register_hook None must be refused (C3)")
    assert registry.is_registered("hooks-lie") is False


def test_no_silent_fallback_on_failure():
    """A failing adapter is never added to the registry."""
    registry = AdapterRegistry()
    for bad in (BrokenNondetAdapter(), HooksLieAdapter()):
        try:
            registry.register(bad, _PROBES)
        except ConformanceError:
            pass
    assert registry.list() == []


def test_conformance_result_records_failures():
    adapter = HooksLieAdapter()
    runner = ConformanceRunner(adapter, _PROBES)
    result = runner.run()
    assert result.passed is False
    assert result.failures  # at least one failure recorded
    assert "C3" in result.failures[0]


def test_hf_adapter_passes_conformance_registered():
    """M3-2: HF Tier B adapter passes C1-C5 and is registered."""
    adapter = _make_hf_adapter()
    registry = AdapterRegistry()
    result = registry.register(adapter, _PROBES)
    assert result.passed is True, result.failures
    assert result.c1_fingerprint_stable is True
    assert result.c2_i0_determinism is True
    assert result.c3_capability_truthful is True
    assert result.c4_streaming_parity is True
    assert result.c5_freeze_correct is True
    assert result.certified_paths  # I0 certified paths recorded
    assert registry.is_registered("hf-tiny")
    assert registry.result("hf-tiny").adapter_id == "hf-tiny"
