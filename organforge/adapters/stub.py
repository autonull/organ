"""Deterministic stub adapters implementing `ModelAdapter` (TODO M0-3).

Used only by the conformance test suite and as fixtures. No model weights,
no third-party deps, fully seeded — bit-identical across runs.
"""

from __future__ import annotations

from hashlib import sha256
from typing import Iterator

from organforge.bus.capabilities import CapabilitySet
from organforge.bus.protocols import ModelAdapter, Token


class DeterministicStubAdapter:
    """A fully deterministic, bit-identical stub model.

    Generates the same token sequence for a given prompt+seed every run
    (run-vs-run, cached-vs-uncached, bs1-vs-padded all agree) — suitable for
    I0 determinism harness and conformance C1–C4.
    """

    family = "stub"
    n_params = 1_000_000
    d_model = 512
    n_layers = 12

    def __init__(self, id: str = "stub-1m", deterministic: bool = True,
                 capabilities: CapabilitySet | None = None) -> None:
        self.id = id
        self._deterministic = deterministic
        self.capabilities = capabilities or CapabilitySet(
            hidden=True, hooks=True, train=True, quant=True, tier="B",
        )
        self._frozen = False

    def fingerprint(self) -> str:
        """SHA-256 of sorted param bytes — stable across reloads (C1)."""
        params = sorted(
            (name, float(value)) for name, value in self._params().items()
        )
        payload = "|".join(f"{n}={v}" for n, v in params)
        return sha256(payload.encode("utf-8")).hexdigest()

    def _params(self) -> dict[str, float]:
        return {f"layer.{i}.w": float(i * 7 + 1) for i in range(self.n_layers)}

    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]:
        """Greedy stream; identical output stream vs batch (C4)."""
        seed = int(cfg.get("seed", 0)) if cfg else 0
        max_new = int(cfg.get("max_new", 8)) if cfg else 8
        # Deterministic token ids derived from prompt + seed; no RNG.
        digest = sha256(f"{self.id}:{prompt}:{seed}".encode("utf-8")).digest()
        for i in range(max_new):
            byte = digest[i % len(digest)]
            yield f"tok_{byte % 100}"

    def hidden_states(self, prompt: str) -> object:
        """Pooled embedding — deterministic."""
        digest = sha256(f"{self.id}:{prompt}".encode("utf-8")).digest()
        return [b / 255.0 for b in digest[: self.d_model]]

    def register_hook(self, layer: int, fn: object) -> object:
        """Returns a no-op Handle; hook body never fires on stub (C3 truthful)."""
        return _StubHandle(active=False)

    def freeze(self) -> None:
        """No-op for Tier B stub (host weights are read-only by construction)."""
        self._frozen = True


class _StubHandle:
    def __init__(self, active: bool) -> None:
        self.active = active

    def close(self) -> None:
        self.active = False


class NonDeterministicStubAdapter:
    """Adapter that deliberately violates determinism — used to assert the
    conformance harness rejects unstable adapters (no silent fallback)."""

    family = "stub-nondet"
    n_params = 1_000_000
    d_model = 512
    n_layers = 12

    def __init__(self, id: str = "stub-nondet-1m") -> None:
        self.id = id
        self.capabilities = CapabilitySet(
            hidden=True, hooks=True, train=True, quant=True, tier="B",
        )

    def fingerprint(self) -> str:
        import time  # local import: stdlib only, makes fingerprint time-varying
        return sha256(str(time.time_ns()).encode("utf-8")).hexdigest()

    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]:
        import random
        rng = random.Random()
        for _ in range(int(cfg.get("max_new", 8)) if cfg else 8):
            yield f"tok_{rng.randint(0, 99)}"

    def hidden_states(self, prompt: str) -> object:
        import random
        return [random.random() for _ in range(self.d_model)]

    def register_hook(self, layer: int, fn: object) -> object:
        return _StubHandle(active=False)

    def freeze(self) -> None:
        pass


__all__ = ["DeterministicStubAdapter", "NonDeterministicStubAdapter"]
