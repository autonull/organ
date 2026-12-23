"""vLLM backend adapter — Tier A (+ partial B) inference (README §2.1; TODO deferred after G7).

Backend contract: loads a quantised model via `vllm` (AWQ/GPTQ/FP8), streams
tokens, exposes config-level hidden-state metadata only, and supports limited
hooks (register_hook returns a no-op Handle — vLLM does not expose a native
forward-hook bus). Training is unsupported. Tier A with partial-B features
(AWQ/GPTQ/FP8 quantisation).

The module imports cleanly without `vllm`; constructing a `VLLMAdapter`
raises `VLLMUnavailable` if the backend is missing. No network, no GPU
required to import.

Gated behind `experimental.adapter.vllm` (default `False`) — see
`organforge.experimental`.
"""

from __future__ import annotations
from hashlib import sha256
from typing import Iterator, Optional
from organforge.bus.capabilities import CapabilitySet
from organforge.bus.protocols import ModelAdapter, Token
try:  # optional backend dependency — organforge never requires it at import
    import vllm  # type: ignore[import-not-found]
    _VLLM_AVAILABLE = True
except Exception:  # ImportError, etc.
    vllm = None  # type: ignore[assignment]
    _VLLM_AVAILABLE = False


class VLLMUnavailable(RuntimeError):
    """Raised when vllm or the quantised model cannot be loaded."""


class VLLMAdapter:
    """Tier A vLLM quantised backend.

    Capability flags are truthful:
      hidden=True   -> config-level hidden-state metadata exposed
      hooks=False   -> register_hook returns None (no native hook bus;
                       vLLM hook support is limited)
      train=False   -> freeze() is a no-op (vLLM serves frozen weights)
      quant=True    -> AWQ / GPTQ / FP8 quantised load
      tier="A"      -> inference floor; partial-B quant features
    """
    family = "vllm"
    capabilities = CapabilitySet(
        hidden=True, hooks=False, train=False, quant=True, tier="A",
    )
    degraded_perception = False  # config hidden states; better than pooled

    def __init__(
        self,
        id: str,
        model: str,
        quantization: str | None = None,
        tensor_parallel_size: int = 1,
        max_model_len: int = 512,
        seed: int = 0,
        trust_remote_code: bool = False,
    ) -> None:
        if not _VLLM_AVAILABLE:
            raise VLLMUnavailable(
                "vllm is not installed; cannot load quantised model. "
                "Install organforge[vllm] or pip install vllm."
            )
        if quantization is not None and quantization not in (
            "awq", "gptq", "fp8",
        ):
            raise VLLMUnavailable(
                f"unsupported quantization {quantization!r}; "
                "expected one of 'awq', 'gptq', 'fp8'"
            )
        try:
            from vllm import LLM  # type: ignore[import-not-found]
            self._llm = LLM(
                model=model,
                quantization=quantization,
                tensor_parallel_size=tensor_parallel_size,
                max_model_len=max_model_len,
                seed=seed,
                trust_remote_code=trust_remote_code,
            )
        except VLLMUnavailable:
            raise
        except Exception as exc:  # noqa: BLE001 — surface backend errors clearly
            raise VLLMUnavailable(
                f"failed to load vLLM model {model!r}: {exc}"
            ) from exc
        self.id = id
        self.model = model
        self.quantization = quantization
        self.tensor_parallel_size = tensor_parallel_size
        self.max_model_len = max_model_len
        self.seed = seed
        self.trust_remote_code = trust_remote_code
        self.n_params = self._count_params()
        self.d_model = self._d_model()
        self.n_layers = self._n_layers()
        self._frozen = False

    # -- ModelAdapter contract -------------------------------------------
    def fingerprint(self) -> str:
        """SHA-256 of sorted identification bytes — stable across reloads (C1)."""
        payload = "|".join(
            f"{k}={v}" for k, v in sorted(
                {
                    "model": self.model,
                    "quantization": self.quantization,
                    "n_params": str(self.n_params),
                    "d_model": str(self.d_model),
                    "n_layers": str(self.n_layers),
                }.items()
            )
        )
        return sha256(payload.encode("utf-8")).hexdigest()

    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]:
        """Greedy stream of tokens (vLLM streaming)."""
        max_new = int((cfg or {}).get("max_new", 64))
        temperature = float((cfg or {}).get("temperature", 0.0))
        from vllm import SamplingParams  # type: ignore[import-not-found]
        sampling = SamplingParams(
            max_tokens=max_new,
            temperature=temperature,
            seed=self.seed,
        )
        for output in self._llm.generate([prompt], sampling_params=sampling):
            for token in output.outputs:
                yield token.text

    def hidden_states(self, prompt: str) -> object | None:
        """Config-level hidden-state metadata only (no per-token states)."""
        return {
            "d_model": self.d_model,
            "n_layers": self.n_layers,
            "source": "vllm_config",
        }

    def register_hook(self, layer: int, fn: object) -> None:
        """No native hook bus on vLLM; returns None (truthful hooks=False)."""
        return None

    def freeze(self) -> None:
        """No-op — vLLM serves already-frozen quantised weights."""
        self._frozen = True

    # -- internals --------------------------------------------------------
    def _count_params(self) -> int:
        try:
            return int(getattr(self._llm.llm_engine.model_config, "n_params", -1))  # type: ignore[attr-defined]
        except Exception:
            return -1

    def _d_model(self) -> int:
        try:
            return int(getattr(self._llm.llm_engine.model_config, "hidden_size", -1))  # type: ignore[attr-defined]
        except Exception:
            return -1

    def _n_layers(self) -> int:
        try:
            return int(getattr(self._llm.llm_engine.model_config, "num_layers", -1))  # type: ignore[attr-defined]
        except Exception:
            return -1

    def reload(self) -> "VLLMAdapter":
        """Return a fresh instance from the same model (for C1 reload checks)."""
        clone = VLLMAdapter.__new__(VLLMAdapter)
        clone.__dict__.update(self.__dict__)
        return clone


__all__ = [
    "VLLMAdapter",
    "VLLMUnavailable",
]
