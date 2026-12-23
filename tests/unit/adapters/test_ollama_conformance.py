"""Deferred Ollama adapter conformance (C1-C5) — no real ollama client or
server required.
An Ollama-like Tier A proxy adapter passes conformance and is registered;
deliberately broken variants are refused with no silent fallback.
"""

from __future__ import annotations

from organforge.bus.capabilities import CapabilitySet
from organforge.bus.conformance import (
    AdapterRegistry,
    ConformanceError,
    ConformanceRunner,
)

_PROBES = [
    {"prompt": "ollama conformance alpha", "cfg": {"seed": 1, "max_new": 8}},
    {"prompt": "ollama conformance beta", "cfg": {"seed": 2, "max_new": 8}},
]


class OllamaLikeAdapter:
    """A fake Ollama-like Tier A embed-only adapter (no real ollama needed)."""
    family = "ollama-like"
    capabilities = CapabilitySet(
        hidden=True, hooks=False, train=False, quant=True, tier="A",
    )
    degraded_perception = True

    def __init__(self, id: str = "ollama-like-7b") -> None:
        self.id = id
        self.n_params = -1
        self.d_model = -1
        self.n_layers = -1
        self._frozen = False

    def fingerprint(self) -> str:
        from hashlib import sha256
        return sha256(self.id.encode()).hexdigest()

    def generate(self, prompt: str, cfg: dict):
        max_new = int((cfg or {}).get("max_new", 8))
        from hashlib import sha256
        digest = sha256(f"{self.id}:{prompt}".encode()).digest()
        for i in range(max_new):
            yield f"tok_{digest[i % len(digest)] % 100}"

    def hidden_states(self, prompt: str):
        from hashlib import sha256
        digest = sha256(f"{self.id}:{prompt}".encode()).digest()
        return [b / 255.0 for b in digest[:64]]

    def register_hook(self, layer: int, fn: object) -> None:
        return None

    def freeze(self) -> None:
        self._frozen = True

    def reload(self) -> "OllamaLikeAdapter":
        return OllamaLikeAdapter(id=self.id)


class BrokenNondetOllama:
    """Declares Tier A but has a time-varying fingerprint (C1 fails)."""
    family = "broken-nondet-ollama"
    capabilities = CapabilitySet(
        hidden=True, hooks=False, train=False, quant=True, tier="A",
    )
    def __init__(self, id: str = "broken-nondet-ollama") -> None:
        self.id = id
    def fingerprint(self) -> str:
        import time
        return str(time.time_ns())
    def generate(self, prompt: str, cfg: dict):
        yield "tok_0"
    def hidden_states(self, prompt: str):
        return [0.0]
    def register_hook(self, layer: int, fn: object) -> None:
        return None
    def freeze(self) -> None:
        pass


def test_ollama_like_tier_a_registered():
    adapter = OllamaLikeAdapter()
    registry = AdapterRegistry()
    result = registry.register(adapter, _PROBES)
    assert result.passed is True, result.failures
    assert result.c1_fingerprint_stable is True
    assert result.c3_capability_truthful is True
    assert registry.is_registered("ollama-like-7b")


def test_nondeterministic_ollama_adapter_refused():
    adapter = BrokenNondetOllama()
    registry = AdapterRegistry()
    try:
        registry.register(adapter, _PROBES)
    except ConformanceError:
        pass
    else:
        raise AssertionError("non-deterministic Ollama adapter must be refused")
    assert registry.is_registered("broken-nondet-ollama") is False
    assert "broken-nondet-ollama" not in registry.list()


def test_ollama_conformance_result_records_failures():
    adapter = BrokenNondetOllama()
    runner = ConformanceRunner(adapter, _PROBES)
    result = runner.run()
    assert result.passed is False
    assert result.c1_fingerprint_stable is False
    assert result.c3_capability_truthful is True
    assert result.c4_streaming_parity is True
    assert result.c5_freeze_correct is True
