"""Torch host adapter — Tier B (hooks + hidden states + training).
Wraps a small torch ``nn.Module`` so organs can fire through the router bus:
the host exposes hidden states at the bus layer, and a forward hook injects
the socket delta ``alpha * socket(core_state)`` at that layer.

This is the backend that makes organ mount/infer/revert real (not stub
bookkeeping). llama.cpp (Tier A) remains inference-only; organ-bus training
and firing live here on native torch hosts.
"""
from __future__ import annotations

from typing import Iterator, Optional

import torch
import torch.nn as nn

from organforge.bus.capabilities import CapabilitySet
from organforge.bus.protocols import ModelAdapter, Token

__all__ = ["TorchHostAdapter", "SmallCausalHost"]


class SmallCausalHost(nn.Module):
    """Tiny causal host for demonstrable organ-bus firing.

    Embeds token ids, processes through a small stack of linear layers
    (one per "layer"), projects to vocab logits. Exposes hidden states at
    every layer so the router bus hook can inject socket deltas at the bus
    layer. Host weights are frozen during socket training (BaseMut=0).
    """

    def __init__(self, vocab_size: int = 64, d_model: int = 32,
                 n_layers: int = 4, seed: int = 0) -> None:
        super().__init__()
        torch.manual_seed(seed)
        self.vocab_size = vocab_size
        self.d_model = d_model
        self.n_layers = n_layers
        self.embed = nn.Embedding(vocab_size, d_model)
        self.layers = nn.ModuleList(
            nn.Linear(d_model, d_model) for _ in range(n_layers)
        )
        self.unembed = nn.Linear(d_model, vocab_size, bias=False)
        self.activation = nn.GELU()

    def forward(self, input_ids: torch.Tensor,
                layer_override: Optional[int] = None) -> torch.Tensor:
        """Run forward.
        
        Two modes:
        - 2D long tensor of token ids: embed → layers → logits (generation).
        - 1D float tensor of shape (d_model,): treated as a pre-embedded
          core_state → layers → hidden states (socket training).
        If *layer_override* is set, return hidden states at that layer.
        """
        if input_ids.dim() == 1 and input_ids.is_floating_point():
            # core_state vector (socket training path): skip embedding.
            h = input_ids.unsqueeze(0).unsqueeze(0)  # (1, 1, d_model)
        else:
            h = self.embed(input_ids)  # (batch, seq, d_model)
        for i, layer in enumerate(self.layers):
            h = self.activation(layer(h))
            if layer_override is not None and i == layer_override:
                return h
        if input_ids.dim() == 1 and input_ids.is_floating_point():
            return h[0, 0, :]  # (d_model,) hidden state
        logits = self.unembed(h)  # (batch, seq, vocab)
        return logits

    def generate(self, input_ids: torch.Tensor, max_new: int = 8,
                 temperature: float = 0.0, seed: int = 0) -> torch.Tensor:
        """Greedy token-by-token generation."""
        torch.manual_seed(seed)
        ids = input_ids.clone()
        for _ in range(max_new):
            logits = self.forward(ids)[:, -1, :]  # last position
            if temperature == 0.0:
                next_id = logits.argmax(dim=-1, keepdim=True)
            else:
                probs = torch.softmax(logits / temperature, dim=-1)
                next_id = torch.multinomial(probs, num_samples=1)
            ids = torch.cat([ids, next_id], dim=-1)
        return ids


class TorchHostAdapter:
    """Tier B ModelAdapter over a torch ``nn.Module`` host.

    Capability flags truthful: hidden=True, hooks=True, train=True, tier="B".
    `register_hook(layer, fn)` returns a removable torch forward hook; the
    router bus uses this to inject socket deltas at the bus layer.
    """

    family = "torch"
    capabilities = CapabilitySet(
        hidden=True, hooks=True, train=True, quant=False, tier="B",
    )
    degraded_perception = False

    def __init__(self, id: str, host: Optional[nn.Module] = None,
                 bus_layer: int = 2, seed: int = 0) -> None:
        if host is None:
            host = SmallCausalHost(seed=seed)
        self.id = id
        self._host = host
        self.bus_layer = bus_layer
        self.seed = seed
        self._frozen = False
        # Registered forward hooks (torch RemovableHandle instances).
        self._hooks: list = []
        # n_params / d_model / n_layers from the host.
        self.n_params = sum(p.numel() for p in host.parameters())
        self.d_model = getattr(host, "d_model", 0)
        self.n_layers = getattr(host, "n_layers", 0)

    # -- ModelAdapter contract -------------------------------------------
    def fingerprint(self) -> str:
        """SHA-256 of sorted host param bytes — BaseMut=0 check (I1)."""
        import hashlib
        params = sorted(
            (name, p.detach().cpu().to(torch.float32).numpy().tobytes())
            for name, p in self._host.named_parameters()
        )
        payload = "|".join(f"{name}={value.hex()}" for name, value in params)
        return hashlib.sha256(payload.encode()).hexdigest()

    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]:
        """Generate tokens through the frozen host.
        Forward hooks registered via register_hook fire automatically on each
        forward pass, injecting organ deltas at the bus layer (organ firing).
        """
        cfg = cfg or {}
        max_new = int(cfg.get("max_new", 8))
        temperature = float(cfg.get("temperature", 0.0))
        seed = int(cfg.get("seed", self.seed))

        input_ids = self._encode(prompt)
        out = self._host.generate(
            input_ids, max_new=max_new,
            temperature=temperature, seed=seed,
        )
        for tid in out[0].tolist():
            yield self._decode_id(tid)

    def hidden_states(self, prompt: str) -> object:
        """Return hidden states at the bus layer (Tier B full states)."""
        input_ids = self._encode(prompt)
        with torch.no_grad():
            h = self._host.forward(input_ids, layer_override=self.bus_layer)
        return h.detach().cpu().to(torch.float32).numpy().tolist()

    def register_hook(self, layer: int, fn: object):
        """Register a forward hook at *layer*; returns removable Handle.
        The hook calls ``fn(output_hidden_states)`` and returns the result,
        so the router can inject ``alpha * socket(core_state)`` deltas.
        """

        def _hook_fn(_module, _input, output: torch.Tensor) -> torch.Tensor:
            return fn(output)

        handle = self._host.layers[layer].register_forward_hook(_hook_fn)
        self._hooks.append(handle)
        return handle

    def freeze(self) -> None:
        """Freeze all host weights (requires_grad = False). BaseMut=0."""
        for p in self._host.parameters():
            p.requires_grad = False
        self._host.eval()
        self._frozen = True

    # -- helpers ----------------------------------------------------------
    def _encode(self, prompt: str) -> torch.Tensor:
        """Deterministic char-level token id encoding."""
        ids = [(ord(c) % self._host.vocab_size) for c in prompt]
        if not ids:
            ids = [0]
        return torch.tensor([ids], dtype=torch.long)

    def _decode_id(self, tid: int) -> Token:
        """Decode a token id back to a printable char."""
        return chr(32 + (tid % 95))  # printable ASCII
