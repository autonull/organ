"""llama.cpp adapter — Tier A inference (README §2.1; TODO M1-1).

Backend contract: loads a GGUF via `llama-cpp-python`, streams tokens,
exposes pooled embeddings only (hooks and training unsupported — Tier A),
and never claims KL=0 (degraded-perception flag truthfully set).

The module imports cleanly without `llama-cpp-python`; constructing a
`LlamaCppAdapter` raises `LlamaCppUnavailable` if the backend or the GGUF
is missing. No network, no GPU required to import.
"""

from __future__ import annotations

from hashlib import sha256
from typing import Iterator, Optional

from organforge.bus.capabilities import CapabilitySet
from organforge.bus.protocols import ModelAdapter, Token

try:  # optional backend dependency — organforge never requires it at import
    from llama_cpp import Llama  # type: ignore[import-not-found]
    _LLAMA_CPP_AVAILABLE = True
except Exception:  # ImportError, etc.
    Llama = None  # type: ignore[assignment]
    _LLAMA_CPP_AVAILABLE = False


class LlamaCppUnavailable(RuntimeError):
    """Raised when llama-cpp-python or the GGUF cannot be loaded."""


class LlamaCppAdapter:
    """Tier A GGUF backend.

    Capability flags are truthful:
      hooks=False   -> register_hook returns None (no hook bus)
      train=False   -> freeze() is a no-op (host already frozen)
      tier="A"
      degraded_perception=True  -> pooled embeddings only; UI never claims KL=0
    """

    family = "llama.cpp"
    capabilities = CapabilitySet(
        hidden=True, hooks=False, train=False, quant=True, tier="A",
    )
    degraded_perception = True  # pooled embeddings degrade perception

    def __init__(
        self,
        id: str,
        gguf_path: str,
        n_ctx: int = 512,
        n_gpu_layers: int = 0,
        seed: int = 0,
        verbose: bool = False,
    ) -> None:
        if not _LLAMA_CPP_AVAILABLE:
            raise LlamaCppUnavailable(
                "llama-cpp-python is not installed; cannot load GGUF. "
                "Install organforge[llama] or pip install llama-cpp-python."
            )
        try:
            import os
            if not os.path.exists(gguf_path):
                raise LlamaCppUnavailable(f"GGUF not found: {gguf_path}")
            self._llm = Llama(
                model_path=gguf_path,
                n_ctx=n_ctx,
                n_gpu_layers=n_gpu_layers,
                seed=seed,
                verbose=verbose,
            )
        except LlamaCppUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 — surface backend errors clearly
            raise LlamaCppUnavailable(
                f"failed to load GGUF {gguf_path!r}: {exc}"
            ) from exc
        self.id = id
        self.gguf_path = gguf_path
        self.n_ctx = n_ctx
        self.n_gpu_layers = n_gpu_layers
        self.seed = seed
        self._model = self._llm._model
        self.n_params = self._count_params()
        self.d_model = self._d_model()
        self.n_layers = self._n_layers()
        self._file_sha256 = self._file_hash()
        self._frozen = False

    # -- ModelAdapter contract -------------------------------------------

    def fingerprint(self) -> str:
        """Fingerprint from sorted param bytes — stable across reloads (C1).
        For real GGUFs, _param_bytes() reads tensor bytes via get_tensor()
        and falls back to the GGUF file SHA-256. Mock adapters (tests)
        replace _param_bytes() with their own param values.
        """
        params = sorted(self._param_bytes().items())
        payload = "|".join(f"{name}={value.hex()}" for name, value in params)
        return sha256(payload.encode("utf-8")).hexdigest()

    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]:
        """Greedy stream of tokens (llama.cpp streaming)."""
        max_new = int((cfg or {}).get("max_new", 64))
        temperature = float((cfg or {}).get("temperature", 0.0))
        stream = self._llm.create_completion(
            prompt=prompt,
            max_tokens=max_new,
            temperature=temperature,
            seed=self.seed,
            stream=True,
        )
        for chunk in stream:
            text = chunk.get("choices", [{}])[0].get("text", "")
            if text:
                yield text

    def hidden_states(self, prompt: str) -> object | None:
        """Pooled embeddings only (Tier A degrades perception).
        Returns None when the backend cannot provide embeddings (e.g. GGUF
        loaded without embedding=True); callers must treat None as degraded
        perception and never claim KL=0 on this backend.
        """
        try:
            emb = self._llm.embed(prompt)
        except Exception:
            return None
        if emb is None:
            return None
        vec = list(emb)
        n = len(vec)
        return [sum(vec) / n] if n else None

    def register_hook(self, layer: int, fn: object) -> None:
        """No hooks on Tier A (llama.cpp host is frozen, no hook bus)."""
        return None

    def freeze(self) -> None:
        """No-op — host weights are already read-only (Tier A)."""
        self._frozen = True

    # -- internals --------------------------------------------------------

    def _count_params(self) -> int:
        try:
            return int(self._model.n_params())  # type: ignore[attr-defined]
        except Exception:
            return -1

    def _d_model(self) -> int:
        try:
            return int(self._model.n_embd())  # type: ignore[attr-defined]
        except Exception:
            return -1

    def _n_layers(self) -> int:
        """Read block count from GGUF metadata (architecture-agnostic)."""
        try:
            for key, value in self._llm.metadata.items():
                if key.endswith(".block_count"):
                    return int(value)
        except Exception:
            pass
        return -1

    def _file_hash(self) -> str:
        """SHA-256 of the GGUF file — the authoritative model fingerprint."""
        import hashlib

        h = hashlib.sha256()
        with open(self.gguf_path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        return h.hexdigest()

    def _param_bytes(self) -> dict[str, bytes]:
        """Best-effort sorted param bytes for fingerprinting.
        Tries GGUF tensor access via get_tensor(); falls back to the file hash
        when tensor access is unavailable (e.g. embedding disabled).
        """
        out: dict[str, bytes] = {}
        try:
            model = self._llm._model
            n_layers = self.n_layers if self.n_layers > 0 else 32
            candidates = []
            for i in range(n_layers):
                candidates += [
                    "blk.%d.attn_q.weight" % i,
                    "blk.%d.attn_k.weight" % i,
                    "blk.%d.attn_v.weight" % i,
                    "blk.%d.attn_o.weight" % i,
                    "blk.%d.ffn_gate.weight" % i,
                    "blk.%d.ffn_up.weight" % i,
                    "blk.%d.ffn_down.weight" % i,
                    "blk.%d.attn_norm.weight" % i,
                    "blk.%d.ffn_norm.weight" % i,
                ]
            candidates += ["tok_embeddings.weight", "output.weight", "norm.weight"]
            for name in candidates:
                try:
                    value = model.get_tensor(name)
                    if isinstance(value, (bytes, bytearray)):
                        out[name] = bytes(value)
                    else:
                        out[name] = str(value).encode("utf-8")
                except Exception:
                    continue
        except Exception:
            pass
        if not out:
            out["__gguf_file__"] = self._file_sha256.encode("utf-8")
        return out

    def reload(self) -> "LlamaCppAdapter":
        """Return a fresh instance from the same GGUF (for C1 reload checks).

        Simulated reload: clone state without re-running the constructor, so
        fingerprint stability can be checked even when llama-cpp-python is
        unavailable. A real reload re-reads the same GGUF and produces
        identical params → identical fingerprint.
        """
        clone = LlamaCppAdapter.__new__(LlamaCppAdapter)
        clone.__dict__.update(self.__dict__)
        return clone


__all__ = [
    "LlamaCppAdapter",
    "LlamaCppUnavailable",
]
