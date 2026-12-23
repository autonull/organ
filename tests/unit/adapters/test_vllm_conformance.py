"""Deferred vLLM adapter conformance (C1-C5) — no real vllm or model required.
A vLLM-like Tier A proxy adapter passes conformance and is registered;
deliberately broken variants are refused with no silent fallback.
"""

from __future__ import annotations

from organforge.adapters.vllm import VLLMUnavailable  # noqa: F401  (ensures import path)
from organforge.bus.capabilities import CapabilitySet
from organforge.bus.conformance import (
    AdapterRegistry,
    ConformanceError,
    ConformanceRunner,
)
from organforge.bus.protocols import ModelAdapter

_PROBES = [
    {"prompt": "vllm conformance alpha", "cfg": {"seed": 1, "max_new": 8}},
    {"prompt": "vllm conformance beta", "cfg": {"seed": 2, "max_new": 8}},
]


class VLLMLikeAdapter:
    """A fake vLLM-like Tier A adapter (no real vllm needed)."""
    family = "vllm-like"
    capabilities = CapabilitySet(
        hidden=True, hooks=False, train=False, quant=True, tier="A",
    )
    degraded_perception = False

    def __init__(self, id: str = "vllm-like-7b") -> None:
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
        return {"d_model": self.d_model, "n_layers": self.n_layers}

    def register_hook(self, layer: int, fn: object) -> None:
        return None

    def freeze(self) -> None:
        self._frozen = True

    def reload(self) -> "VLLMLikeAdapter":
        return VLLMLikeAdapter(id=self.id)


class BrokenNondetVLLM:
    """Declares Tier A but has a time-varying fingerprint (C1 fails)."""
    family = "broken-nondet-vllm"
    capabilities = CapabilitySet(
        hidden=True, hooks=False, train=False, quant=True, tier="A",
    )
    def __init__(self, id: str = "broken-nondet-vllm") -> None:
        self.id = id
    def fingerprint(self) -> str:
        import time
        return str(time.time_ns())
    def generate(self, prompt: str, cfg: dict):
        yield "tok_0"
    def hidden_states(self, prompt: str):
        return {"d_model": 4096}
    def register_hook(self, layer: int, fn: object) -> None:
        return None
    def freeze(self) -> None:
        pass


def test_vllm_like_tier_a_registered():
    adapter = VLLMLikeAdapter()
    registry = AdapterRegistry()
    result = registry.register(adapter, _PROBES)
    assert result.passed is True, result.failures
    assert result.c1_fingerprint_stable is True
    assert result.c3_capability_truthful is True
    assert registry.is_registered("vllm-like-7b")


def test_nondeterministic_vllm_adapter_refused():
    adapter = BrokenNondetVLLM()
    registry = AdapterRegistry()
    try:
        registry.register(adapter, _PROBES)
    except ConformanceError:
        pass
    else:
        raise AssertionError("non-deterministic vLLM adapter must be refused")
    assert registry.is_registered("broken-nondet-vllm") is False
    assert "broken-nondet-vllm" not in registry.list()


def test_vllm_conformance_result_records_failures():
    adapter = BrokenNondetVLLM()
    runner = ConformanceRunner(adapter, _PROBES)
    result = runner.run()
    assert result.passed is False
    assert result.c1_fingerprint_stable is False  # nondeterministic fingerprint
    assert result.c3_capability_truthful is True
    assert result.c4_streaming_parity is True
    assert result.c5_freeze_correct is True
