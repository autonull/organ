"""Ollama / LM Studio backend adapter — Tier A, embed-only inference (README §2.1; TODO deferred after G7).

Backend contract: talks to a local Ollama (or LM Studio) server over HTTP,
exposes embeddings as the primary hidden-state signal (embed-only — degraded
perception), does not support hooks or training, and loads GGUF models. Tier A
inference floor.

The module imports cleanly without the `ollama` Python client; constructing an
`OllamaAdapter` raises `OllamaUnavailable` if the client is missing. No
network, no GPU required to import. A live Ollama server is only needed for
integration tests.

Gated behind `experimental.adapter.ollama` (default `False`) — see
`organforge.experimental`.
"""

from __future__ import annotations
from hashlib import sha256
from typing import Iterator, Optional
from organforge.bus.capabilities import CapabilitySet
from organforge.bus.protocols import ModelAdapter, Token
try:  # optional backend dependency — organforge never requires it at import
    import ollama  # type: ignore[import-not-found]
    _OLLAMA_AVAILABLE = True
except Exception:  # ImportError, etc.
    ollama = None  # type: ignore[assignment]
    _OLLAMA_AVAILABLE = False


class OllamaUnavailable(RuntimeError):
    """Raised when the ollama client is missing or the server cannot be
    reached."""


class OllamaAdapter:
    """Tier A Ollama / LM Studio embed-only backend.

    Capability flags are truthful:
      hidden=True   -> embeddings exposed via hidden_states()
      hooks=False   -> register_hook returns None (no hook bus)
      train=False   -> freeze() is a no-op (server owns the weights)
      quant=True    -> GGUF quantised models
      tier="A"      -> inference floor; embed-only perception
    """
    family = "ollama"
    capabilities = CapabilitySet(
        hidden=True, hooks=False, train=False, quant=True, tier="A",
    )
    degraded_perception = True  # embed-only; UI never claims KL=0

    def __init__(
        self,
        id: str,
        model: str,
        host: str = "127.0.0.1",
        port: int = 11434,
        seed: int = 0,
    ) -> None:
        if not _OLLAMA_AVAILABLE:
            raise OllamaUnavailable(
                "ollama python client is not installed; cannot talk to "
                "Ollama/LM Studio. Install organforge[ollama] or "
                "pip install ollama."
            )
        self._host = host
        self._port = port
        self._base_url = f"http://{host}:{port}"
        try:
            self._client = ollama.Client(host=self._base_url)
        except OllamaUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 — surface client errors clearly
            raise OllamaUnavailable(
                f"failed to create ollama client for {self._base_url!r}: {exc}"
            ) from exc
        self.id = id
        self.model = model
        self.host = host
        self.port = port
        self.seed = seed
        self.n_params = -1  # embed-only; server does not expose param count
        self.d_model = -1
        self.n_layers = -1
        self._frozen = False

    # -- ModelAdapter contract -------------------------------------------
    def fingerprint(self) -> str:
        """SHA-256 of model + endpoint identification — stable across reloads
        (C1) for a fixed server+model."""
        payload = "|".join(
            f"{k}={v}" for k, v in sorted(
                {
                    "model": self.model,
                    "host": self.host,
                    "port": str(self.port),
                    "family": self.family,
                }.items()
            )
        )
        return sha256(payload.encode("utf-8")).hexdigest()

    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]:
        """Stream tokens via Ollama generate/chat (best-effort; embed-only
        backend — generation is not the primary path)."""
        max_new = int((cfg or {}).get("max_new", 64))
        temperature = float((cfg or {}).get("temperature", 0.0))
        stream = self._client.generate(
            model=self.model,
            prompt=prompt,
            stream=True,
            options={"seed": self.seed, "temperature": temperature,
                     "num_predict": max_new},
        )
        for chunk in stream:
            if isinstance(chunk, dict):
                text = chunk.get("response", "")
                if text:
                    yield text

    def hidden_states(self, prompt: str) -> object | None:
        """Embedding for the prompt — the primary hidden-state signal
        (embed-only backend)."""
        try:
            emb = self._client.embeddings(model=self.model, prompt=prompt)
        except Exception:  # noqa: BLE001 — server may be unreachable
            return None
        if isinstance(emb, dict):
            vec = emb.get("embedding")
        else:
            vec = getattr(emb, "embedding", None)
        if vec is None:
            return None
        return [float(v) for v in vec]

    def register_hook(self, layer: int, fn: object) -> None:
        """No hook bus on Ollama; returns None (truthful hooks=False)."""
        return None

    def freeze(self) -> None:
        """No-op — the server owns the weights; host is already frozen."""
        self._frozen = True

    # -- internals --------------------------------------------------------
    def reload(self) -> "OllamaAdapter":
        """Return a fresh instance pointed at the same server+model (C1)."""
        clone = OllamaAdapter.__new__(OllamaAdapter)
        clone.__dict__.update(self.__dict__)
        return clone


__all__ = [
    "OllamaAdapter",
    "OllamaUnavailable",
]
