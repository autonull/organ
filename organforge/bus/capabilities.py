"""Capability model (README §2.1).

CapabilitySet encodes, per backend, whether it exposes hidden states, hooks,
training, quantisation, and its Tier (A/B) — truthful flags only; no silent
fallbacks. The matrix is declarative data, consumed by the conformance
runner (C3) and UI tier badges.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Final


@dataclass(frozen=True)
class CapabilitySet:
    """Declared capabilities of a ModelAdapter implementation.

    All flags must be truthful: hooks=True requires register_hook to return a
    working Handle; hidden=True requires hidden_states to return pooled/full
    states; train=True requires freeze() + gradient isolation; tier=A is the
    inference floor, tier=B adds hooks + training.
    """
    hidden: bool  # hidden_states() returns usable states (pooled counts)
    hooks: bool   # register_hook returns a working Handle
    train: bool   # socket training / grads supported on this backend
    quant: bool   # quantised load supported (GGUF / bf16 / bnb-NF4 / AWQ / GPTQ / FP8)
    tier: str     # "A" or "B"

    def __post_init__(self) -> None:
        if self.tier not in ("A", "B"):
            raise ValueError(f"CapabilitySet.tier must be 'A' or 'B', got {self.tier!r}")


# Capability matrix per README §2.1.
# llama.cpp is Tier A inference-only (pooled embeddings degrade perception;
# UI shows the tier and never claims KL=0 on this backend).
# HF/PyTorch is Tier A+B: native hidden states + hooks + training.
CAPABILITY_MATRIX: dict[str, CapabilitySet] = {
    "hf": CapabilitySet(hidden=True, hooks=True, train=True, quant=True, tier="B"),
    "mamba": CapabilitySet(hidden=True, hooks=True, train=True, quant=True, tier="B"),
    "llama.cpp": CapabilitySet(hidden=True, hooks=False, train=False, quant=True, tier="A"),
    "ollama": CapabilitySet(hidden=True, hooks=False, train=False, quant=True, tier="A"),
    "vllm": CapabilitySet(hidden=True, hooks=True, train=False, quant=True, tier="A"),
    "cloud_byok": CapabilitySet(hidden=False, hooks=False, train=False, quant=False, tier="A"),
}

__all__ = ["CapabilitySet", "CAPABILITY_MATRIX"]
