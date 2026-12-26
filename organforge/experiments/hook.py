"""Single canonical socket injection hook (TODO4 F1).

Injection rule: prefill-only, once per routed request.

A request begins when the runner calls :meth:`OrganHook.reset` (one call per
item). The first forward call of that request is the prefill and receives the
socket delta at the last prompt position. All subsequent forward calls in the
same request (decode steps) pass through unchanged. A second item requires a
new ``reset()``; without it, no injection occurs for that item.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import torch


@dataclass
class InjectionStats:
    requests: int = 0
    forward_calls: int = 0
    injections: int = 0
    skipped_calls: int = 0


class OrganHook:
    """Prefill-only socket hook with explicit per-request reset."""

    def __init__(
        self,
        socket: Any,
        scale: float = 10.0,
        rule: str = "prefill_only",
        active: bool = True,
    ) -> None:
        if rule not in ("prefill_only", "per_step"):
            raise ValueError(f"Unknown injection rule: {rule!r}")
        self.socket = socket
        self.scale = float(scale)
        self.rule = rule
        self.active = bool(active)
        self.stats = InjectionStats()
        self._injected_this_request = False

    def set_active(self, active: bool) -> None:
        self.active = bool(active)

    def reset(self) -> None:
        """Start a new routed request (call once per item)."""
        self.stats.requests += 1
        self._injected_this_request = False

    def __call__(self, module: Any, inputs: Any, output: Any) -> Any:
        self.stats.forward_calls += 1
        if not self.active:
            self.stats.skipped_calls += 1
            return output
        if self.rule == "prefill_only" and self._injected_this_request:
            self.stats.skipped_calls += 1
            return output

        self._injected_this_request = True
        self.stats.injections += 1

        if isinstance(output, tuple):
            hidden_states = output[0]
        else:
            hidden_states = output

        with torch.no_grad():
            hidden_fp32 = hidden_states.to(torch.float32)
            core = hidden_fp32[:, -1, :]
            if core.shape[0] == 1:
                delta = self.socket(core.squeeze(0))
            else:
                delta = torch.stack([self.socket(row) for row in core], dim=0)
            delta = delta.to(torch.float32) * self.scale
            hidden_fp32[:, -1, :] = core + delta
            hidden_states[:, -1, :] = hidden_fp32[:, -1, :].to(hidden_states.dtype)
        if isinstance(output, tuple):
            return (hidden_states,) + output[1:]
        return hidden_states


def resolve_layer_target(adapter: Any, layer: int) -> Any:
    """Resolve the torch module for a bus layer across HF and fixture hosts."""
    wrapper = getattr(adapter, "model", adapter)
    layers = getattr(wrapper, "_layers", None)
    if layers is not None and len(layers) > layer:
        return layers[layer]

    inner = getattr(wrapper, "_model", wrapper)
    for attr in ("blocks", "layers", "h"):
        seq = getattr(inner, attr, None)
        if seq is not None and hasattr(seq, "__len__") and len(seq) > layer:
            return seq[layer]
    raise RuntimeError(f"Cannot locate bus layer {layer} on host")


def register_organ_hook(adapter: Any, layer: int, hook: OrganHook) -> Any:
    """Register *hook* on the bus layer; returns a torch removable handle."""
    target = resolve_layer_target(adapter, layer)
    return target.register_forward_hook(hook)


__all__ = [
    "InjectionStats",
    "OrganHook",
    "resolve_layer_target",
    "register_organ_hook",
]
