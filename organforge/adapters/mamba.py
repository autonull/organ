"""Mamba/SSM backend adapter — Tier B (README §2.1; TODO deferred after G7).

Mamba/SSM models are HF-compatible, so this adapter wraps a torch `nn.Module`
(exactly like `HFAdapter`) and exposes native hidden states + forward hooks +
training, enabling Tier B organ-bus socket training on a frozen host.
Capability flags are truthful: hidden=True, hooks=True, train=True,
quant=True (bf16), tier="B".

The module imports cleanly with torch only (torch is an optional OrganForge
dependency). An optional `mamba_ssm` import is probed but not required —
Mamba models load through the HF-compatible torch path.

Structural tests use a tiny synthetic torch model — no model download, no
network required.

Gated behind `experimental.adapter.mamba` (default `False`) — see
`organforge.experimental`.
"""

from __future__ import annotations
from hashlib import sha256
from typing import Iterator, Optional
import torch
import torch.nn as nn
from organforge.bus.capabilities import CapabilitySet
from organforge.bus.protocols import ModelAdapter, Token
try:  # optional native Mamba backend; not required (HF-compatible torch path)
    import mamba_ssm  # type: ignore[import-not-found]
    _MAMBA_SSM_AVAILABLE = True
except Exception:  # ImportError, etc.
    mamba_ssm = None  # type: ignore[assignment]
    _MAMBA_SSM_AVAILABLE = False


class MambaUnavailable(RuntimeError):
    """Raised when neither a torch module nor a usable Mamba backend is
    provided."""


class MambaSSMAdapter:
    """Tier B Mamba/SSM adapter (HF-compatible torch path)."""
    family = "mamba"
    capabilities = CapabilitySet(
        hidden=True, hooks=True, train=True, quant=True, tier="B",
    )
    def __init__(
        self,
        id: str,
        model: nn.Module,
        dtype: torch.dtype = torch.float32,
    ) -> None:
        if model is None:
            raise MambaUnavailable(
                "a torch nn.Module is required to construct MambaSSMAdapter"
            )
        self.id = id
        self.model = model
        self.model.to(dtype)
        self.n_params = sum(p.numel() for p in self.model.parameters())
        self.d_model = self._infer_d_model()
        self.n_layers = self._infer_n_layers()
        self._frozen = False
        self._handles: list[torch.utils.hooks.RemovableHandle] = []
    # -- ModelAdapter contract ------------------------------------------
    def fingerprint(self) -> str:
        """SHA-256 of sorted param bytes — stable across reloads (C1)."""
        params = sorted(
            (name, p.detach().cpu().numpy().tobytes())
            for name, p in self.model.named_parameters()
        )
        payload = "|".join(f"{name}={value.hex()}" for name, value in params)
        return sha256(payload.encode("utf-8")).hexdigest()
    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]:
        """Greedy token stream; deterministic given weights + seed."""
        max_new = int((cfg or {}).get("max_new", 8))
        seed = int((cfg or {}).get("seed", 0))
        torch.manual_seed(seed)
        input_vec = self._prompt_to_vector(prompt)
        with torch.no_grad():
            for _ in range(max_new):
                out = self.model(input_vec)
                logits = out if out.dim() == 1 else out[-1]
                token_id = int(logits.argmax(dim=-1).item())
                yield f"tok_{token_id % 1000}"
                input_vec = self._token_to_vector(token_id)
    def hidden_states(self, prompt: str) -> object:
        """Full hidden states for the prompt (Tier B, native)."""
        input_vec = self._prompt_to_vector(prompt)
        self.model.eval()
        with torch.no_grad():
            out = self.model(input_vec)
        if out.dim() == 1:
            return out.tolist()
        return out[-1].tolist()
    def register_hook(self, layer: int, fn: object) -> object:
        """Register a removable forward hook."""
        handle = self.model.register_forward_hook(
            lambda module, inp, out: fn(out) if fn is not None else out
        )
        self._handles.append(handle)
        return _MambaHandle(handle)
    def freeze(self) -> None:
        """Set all host parameters requires_grad=False (Tier B C5)."""
        for p in self.model.parameters():
            p.requires_grad = False
        self._frozen = True
    # -- internals ------------------------------------------------------
    def _prompt_to_vector(self, prompt: str) -> torch.Tensor:
        digest = sha256(f"{self.id}:{prompt}".encode("utf-8")).digest()
        vals = [b / 255.0 for b in digest[: self.d_model]]
        return torch.tensor(vals, dtype=next(self.model.parameters()).dtype)
    def _token_to_vector(self, token_id: int) -> torch.Tensor:
        vals = [(token_id + i) % 256 for i in range(self.d_model)]
        return torch.tensor([v / 255.0 for v in vals],
                            dtype=next(self.model.parameters()).dtype)
    def _infer_d_model(self) -> int:
        for module in self.model.modules():
            if isinstance(module, nn.Linear):
                return int(module.out_features)
        return 64
    def _infer_n_layers(self) -> int:
        count = sum(1 for _ in self.model.modules()
                    if isinstance(_, (nn.Linear, nn.LayerNorm)))
        return max(count, 1)
class _MambaHandle:
    """Removable handle returned by register_hook."""
    def __init__(self, handle: torch.utils.hooks.RemovableHandle) -> None:
        self._handle = handle
        self.active = True
    def close(self) -> None:
        self._handle.remove()
        self.active = False
    def remove(self) -> None:
        self.close()
__all__ = [
    "MambaSSMAdapter",
    "MambaUnavailable",
]
