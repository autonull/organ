"""Deferred Cloud BYOK adapter conformance (C1-C5) — stdlib only, no backend
or network required.
A cloud-BYOK-like Tier A adapter passes conformance and is registered;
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
    {"prompt": "cloud byok conformance alpha", "cfg": {"seed": 1, "max_new": 8}},
    {"prompt": "cloud byok conformance beta", "cfg": {"seed": 2, "max_new": 8}},
]


class CloudBYOKLikeAdapter:
    """A fake cloud BYOK Tier A adapter (no real endpoint needed)."""
    family = "cloud-byok-like"
    capabilities = CapabilitySet(
        hidden=False, hooks=False, train=False, quant=False, tier="A",
    )
    degraded_perception = True

    def __init__(self, id: str = "cloud-byok-like") -> None:
        self.id = id
        self.endpoint = "http://cloud.example.com/v1"
        self.model = "cloud-model"
        self._frozen = False

    def fingerprint(self) -> str:
        from hashlib import sha256
        return sha256(
            f"{self.id}:{self.endpoint}:{self.model}".encode()
        ).hexdigest()

    def generate(self, prompt: str, cfg: dict):
        max_new = int((cfg or {}).get("max_new", 8))
        from hashlib import sha256
        digest = sha256(f"{self.id}:{prompt}".encode()).digest()
        for i in range(max_new):
            yield f"tok_{digest[i % len(digest)] % 100}"

    def hidden_states(self, prompt: str):
        return None  # hidden=False

    def register_hook(self, layer: int, fn: object) -> None:
        return None

    def freeze(self) -> None:
        self._frozen = True

    def reload(self) -> "CloudBYOKLikeAdapter":
        return CloudBYOKLikeAdapter(id=self.id)


class BrokenNondetCloudBYOK:
    """Declares Tier A but has a time-varying fingerprint (C1 fails)."""
    family = "broken-nondet-cloud-byok"
    capabilities = CapabilitySet(
        hidden=False, hooks=False, train=False, quant=False, tier="A",
    )
    def __init__(self, id: str = "broken-nondet-cloud-byok") -> None:
        self.id = id
    def fingerprint(self) -> str:
        import time
        return str(time.time_ns())
    def generate(self, prompt: str, cfg: dict):
        yield "tok_0"
    def hidden_states(self, prompt: str):
        return None
    def register_hook(self, layer: int, fn: object) -> None:
        return None
    def freeze(self) -> None:
        pass


def test_cloud_byok_like_tier_a_registered():
    adapter = CloudBYOKLikeAdapter()
    registry = AdapterRegistry()
    result = registry.register(adapter, _PROBES)
    assert result.passed is True, result.failures
    assert result.c1_fingerprint_stable is True
    assert result.c3_capability_truthful is True
    assert registry.is_registered("cloud-byok-like")


def test_nondeterministic_cloud_byok_adapter_refused():
    adapter = BrokenNondetCloudBYOK()
    registry = AdapterRegistry()
    try:
        registry.register(adapter, _PROBES)
    except ConformanceError:
        pass
    else:
        raise AssertionError("non-deterministic cloud BYOK adapter must be refused")
    assert registry.is_registered("broken-nondet-cloud-byok") is False
    assert "broken-nondet-cloud-byok" not in registry.list()


def test_cloud_byok_conformance_result_records_failures():
    adapter = BrokenNondetCloudBYOK()
    runner = ConformanceRunner(adapter, _PROBES)
    result = runner.run()
    assert result.passed is False
    assert result.c1_fingerprint_stable is False
    assert result.c3_capability_truthful is True
    assert result.c4_streaming_parity is True
    assert result.c5_freeze_correct is True
