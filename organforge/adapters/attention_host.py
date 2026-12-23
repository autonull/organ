"""Offline attention transformer fixture (Tier B host).

A real multi-head causal transformer with a char-level vocabulary, ~1-2M
params (configurable), CPU-trainable in minutes. Used by P2-1 as the CI
host for organ-bus correctness and P3 training, and by P2-2 for Law-18
routing. No network, no transformers dependency — pure torch.

`SmallCausalHost` (torch_host.py) survives only as a labeled test fixture;
this module is the real token-level replacement.
"""

from __future__ import annotations

from typing import Iterator

import torch
import torch.nn as nn
import torch.nn.functional as F

from organforge.bus.capabilities import CapabilitySet
from organforge.bus.protocols import ModelAdapter, Token

__all__ = [
    "CharTokenizer",
    "SmallAttentionHost",
    "AttentionHostAdapter",
]


# ---------------------------------------------------------------------------
# HFAdapter has been moved to organforge/adapters/hf.py.  This module keeps
# only the offline attention fixture (CharTokenizer, SmallAttentionHost,
# AttentionHostAdapter).  AttentionHostAdapter is the concrete host used by
# P2-1/P2-2 CI; HFAdapter is the general HF-family adapter (pretrained path
# gated on a local model).
# ---------------------------------------------------------------------------


# Printable ASCII vocabulary (space through tilde) + special tokens.
_PAD = 0
_BOS = 1
_EOS = 2
_UNK = 3
_PRINTABLE_START = 32  # space
_PRINTABLE_END = 126  # tilde
_NUM_PRINTABLE = _PRINTABLE_END - _PRINTABLE_START + 1  # 95


class CharTokenizer:
    """Char-level tokenizer over printable ASCII.

    id(c) = special for PAD/BOS/EOS/UNK, else 4 + (ord(c) - 32).
    Round-trips exactly for printable ASCII text. Shared with P3 training.
    """

    def __init__(self) -> None:
        self._pad = _PAD
        self._bos = _BOS
        self._eos = _EOS
        self._unk = _UNK
        self._offset = 4
        self.vocab_size = 4 + _NUM_PRINTABLE  # 99

    def encode(self, text: str) -> list[int]:
        ids = [self._bos]
        for ch in text:
            code = ord(ch)
            if _PRINTABLE_START <= code <= _PRINTABLE_END:
                ids.append(self._offset + (code - _PRINTABLE_START))
            else:
                ids.append(self._unk)
        ids.append(self._eos)
        return ids

    def decode(self, ids: list[int]) -> str:
        chars: list[str] = []
        for tid in ids:
            if tid == self._bos or tid == self._pad:
                continue
            if tid == self._eos:
                break
            if tid == self._unk:
                chars.append("\ufffd")
            elif self._offset <= tid < self._offset + _NUM_PRINTABLE:
                chars.append(chr(_PRINTABLE_START + (tid - self._offset)))
            else:
                chars.append("\ufffd")
        return "".join(chars)


class MultiHeadAttention(nn.Module):
    """Causal multi-head self-attention (pre-norm)."""

    def __init__(self, d_model: int, n_heads: int) -> None:
        super().__init__()
        assert d_model % n_heads == 0, "d_model must be divisible by n_heads"
        self.d_model = d_model
        self.n_heads = n_heads
        self.head_dim = d_model // n_heads
        self.qkv = nn.Linear(d_model, 3 * d_model, bias=False)
        self.out = nn.Linear(d_model, d_model, bias=False)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        batch, seq, d_model = x.shape
        qkv = self.qkv(x)  # (batch, seq, 3 * d_model)
        q, k, v = qkv.chunk(3, dim=-1)
        q = q.view(batch, seq, self.n_heads, self.head_dim).transpose(1, 2)
        k = k.view(batch, seq, self.n_heads, self.head_dim).transpose(1, 2)
        v = v.view(batch, seq, self.n_heads, self.head_dim).transpose(1, 2)
        attn = q @ k.transpose(-2, -1) / (self.head_dim ** 0.5)
        # Causal mask: position i can only attend to positions <= i.
        mask = torch.triu(
            torch.ones(seq, seq, device=x.device, dtype=torch.bool), diagonal=1
        )
        attn = attn.masked_fill(mask.unsqueeze(0).unsqueeze(0), float("-inf"))
        attn = F.softmax(attn, dim=-1)
        out = attn @ v  # (batch, n_heads, seq, head_dim)
        out = out.transpose(1, 2).contiguous().view(batch, seq, d_model)
        return self.out(out)


class TransformerBlock(nn.Module):
    """Pre-norm transformer block: attention + MLP."""

    def __init__(self, d_model: int, n_heads: int, d_ff: int) -> None:
        super().__init__()
        self.attn = MultiHeadAttention(d_model, n_heads)
        self.mlp = nn.Sequential(
            nn.Linear(d_model, d_ff),
            nn.GELU(),
            nn.Linear(d_ff, d_model),
        )
        self.norm1 = nn.LayerNorm(d_model)
        self.norm2 = nn.LayerNorm(d_model)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.norm1(x)
        x = x + self.attn(h)
        h = self.norm2(x)
        x = x + self.mlp(h)
        return x


class SmallAttentionHost(nn.Module):
    """Small causal transformer host.

    Embedding -> N transformer blocks -> LayerNorm -> unembed logits.
    Exposes hidden states at every layer via ``layer_override`` so the router
    bus hook can read h_last at the bus layer.
    """

    def __init__(
        self,
        vocab_size: int = 99,
        d_model: int = 64,
        n_layers: int = 4,
        n_heads: int = 4,
        d_ff: int = 256,
        seed: int = 0,
    ) -> None:
        super().__init__()
        torch.manual_seed(seed)
        self.vocab_size = vocab_size
        self.d_model = d_model
        self.n_layers = n_layers
        self.n_heads = n_heads
        self.embed = nn.Embedding(vocab_size, d_model)
        self.blocks = nn.ModuleList(
            TransformerBlock(d_model, n_heads, d_ff) for _ in range(n_layers)
        )
        self.norm = nn.LayerNorm(d_model)
        self.unembed = nn.Linear(d_model, vocab_size, bias=False)

    def forward(
        self, input_ids: torch.Tensor, layer_override: int | None = None
    ) -> torch.Tensor:
        """Run forward.

        If ``layer_override`` is set, return hidden states at that layer
        (for h_last / bus-hook reads). Otherwise return full logits.
        """
        h = self.embed(input_ids)  # (batch, seq, d_model)
        for i, block in enumerate(self.blocks):
            h = block(h)
            if layer_override is not None and i == layer_override:
                return h
        h = self.norm(h)
        if layer_override is not None:
            return h
        logits = self.unembed(h)  # (batch, seq, vocab)
        return logits

    def generate(
        self,
        input_ids: torch.Tensor,
        max_new: int = 8,
        temperature: float = 0.0,
        seed: int = 0,
    ) -> torch.Tensor:
        """Greedy (or temperature-sampled) token-by-token generation."""
        torch.manual_seed(seed)
        ids = input_ids.clone()
        for _ in range(max_new):
            logits = self.forward(ids)[:, -1, :]  # last position
            if temperature == 0.0:
                next_id = logits.argmax(dim=-1, keepdim=True)
            else:
                probs = F.softmax(logits / temperature, dim=-1)
                next_id = torch.multinomial(probs, num_samples=1)
            ids = torch.cat([ids, next_id], dim=-1)
        return ids


class AttentionHostAdapter:
    """Tier B ModelAdapter over ``SmallAttentionHost`` (real causal-LM interface).

    tokenizer: char-level encode/decode (round-trips printable ASCII).
    generate: seeded greedy token stream through the host.
    hidden_states: full hidden states at the bus layer.
    register_hook: true torch forward hook at any layer.
    freeze: BaseMut=0 (host weights read-only).
    fingerprint: SHA-256 of sorted param bytes — stable across reloads.
    """

    family = "hf"
    capabilities = CapabilitySet(
        hidden=True, hooks=True, train=True, quant=False, tier="B",
    )

    def __init__(
        self,
        id: str,
        host: SmallAttentionHost | None = None,
        tokenizer: CharTokenizer | None = None,
        bus_layer: int = 2,
        seed: int = 0,
    ) -> None:
        if host is None:
            host = SmallAttentionHost(seed=seed)
        if tokenizer is None:
            tokenizer = CharTokenizer()
        self.id = id
        self._host = host
        self._tokenizer = tokenizer
        self.bus_layer = bus_layer
        self.seed = seed
        self._frozen = False
        self._hooks: list = []
        self.n_params = sum(p.numel() for p in host.parameters())
        self.d_model = getattr(host, "d_model", 0)
        self.n_layers = getattr(host, "n_layers", 0)

    # -- ModelAdapter contract -----------------------------------------

    def fingerprint(self) -> str:
        """SHA-256 of sorted host param bytes — BaseMut=0 check (I1)."""
        import hashlib

        params = sorted(
            (
                name,
                p.detach().cpu().to(torch.float32).numpy().tobytes(),
            )
            for name, p in self._host.named_parameters()
        )
        payload = "|".join(f"{name}={value.hex()}" for name, value in params)
        return hashlib.sha256(payload.encode("utf-8")).hexdigest()

    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]:
        """Seeded greedy token stream through the frozen host.

        Tokenizes the prompt, generates new token IDs, decodes them to text.
        Forward hooks registered via register_hook fire on each forward pass.
        """
        cfg = cfg or {}
        max_new = int(cfg.get("max_new", 8))
        temperature = float(cfg.get("temperature", 0.0))
        seed = int(cfg.get("seed", self.seed))

        input_ids = torch.tensor(
            [self._tokenizer.encode(prompt)], dtype=torch.long
        )
        out = self._host.generate(
            input_ids,
            max_new=max_new,
            temperature=temperature,
            seed=seed,
        )
        # Skip the BOS + prompt tokens; yield only newly generated tokens.
        n_prompt = input_ids.shape[1]
        for tid in out[0, n_prompt:].tolist():
            yield self._tokenizer.decode([tid])

    def hidden_states(self, prompt: str) -> object:
        """Return hidden states at the bus layer (Tier B full states)."""
        input_ids = torch.tensor(
            [self._tokenizer.encode(prompt)], dtype=torch.long
        )
        with torch.no_grad():
            h = self._host.forward(input_ids, layer_override=self.bus_layer)
        return h.detach().cpu().to(torch.float32).numpy().tolist()

    def register_hook(self, layer: int, fn: object):
        """Register a forward hook at *layer*; returns a removable Handle.
        The hook calls ``fn(output_hidden_states)`` and returns the result.
        """

        def _hook_fn(_module, _input, output: torch.Tensor) -> torch.Tensor:
            return fn(output)

        handle = self._host.blocks[layer].register_forward_hook(_hook_fn)
        self._hooks.append(handle)
        return handle

    def freeze(self) -> None:
        """Freeze all host weights (requires_grad = False). BaseMut=0."""
        for p in self._host.parameters():
            p.requires_grad = False
        self._host.eval()
        self._frozen = True

    # -- helpers ------------------------------------------------------

    def _encode(self, prompt: str) -> list[int]:
        return self._tokenizer.encode(prompt)

    def _decode_id(self, tid: int) -> Token:
        return self._tokenizer.decode([tid])
