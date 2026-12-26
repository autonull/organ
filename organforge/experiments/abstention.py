"""Learned abstention probes (base-error detection on hidden states).

Pure torch helpers for building a small logistic probe that predicts whether
the frozen base host is likely to answer an item wrong. Probes are trained from
training-split hidden states and may be used to gate organ firing.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import torch


def extract_last_hidden_features(
    adapter: Any,
    prompts: list[str],
    use_chat_template: bool = False,
    bus_layer: int | None = None,
) -> torch.Tensor:
    """Return last-token hidden states at the bus layer: (n, d) fp32."""
    wrapper = adapter.model
    wrapper.eval()
    layer = int(bus_layer if bus_layer is not None else adapter.bus_layer)
    rows = []
    for prompt in prompts:
        ids = adapter._encode_ids(
            prompt, use_chat_template=use_chat_template
        )
        with torch.no_grad():
            hidden = wrapper.forward(
                torch.tensor([ids], dtype=torch.long),
                layer_override=layer,
            )
        rows.append(hidden[0, len(ids) - 1, :].detach().to(torch.float32).cpu())
    if not rows:
        return torch.empty((0, 0), dtype=torch.float32)
    return torch.stack(rows)


@dataclass
class LinearErrorProbe:
    """Standardized linear logistic probe for base-wrong probability."""

    mean: list[float]
    std: list[float]
    weights: list[float]
    bias: float
    l2: float = 1.0
    pos_weight: float = 1.0
    steps: int = 300
    lr: float = 0.1

    def score(self, features: torch.Tensor) -> torch.Tensor:
        device = features.device
        mean = torch.tensor(self.mean, dtype=torch.float32, device=device)
        std = torch.tensor(self.std, dtype=torch.float32, device=device)
        weights = torch.tensor(self.weights, dtype=torch.float32, device=device)
        x = (features.to(torch.float32) - mean) / std
        return x @ weights + self.bias

    def to_dict(self) -> dict[str, Any]:
        return {
            "mean": self.mean,
            "std": self.std,
            "weights": self.weights,
            "bias": self.bias,
            "l2": self.l2,
            "pos_weight": self.pos_weight,
            "steps": self.steps,
            "lr": self.lr,
        }

    @classmethod
    def from_dict(cls, payload: dict[str, Any]) -> "LinearErrorProbe":
        return cls(**payload)


def train_linear_error_probe(
    features: torch.Tensor,
    labels: list[int] | torch.Tensor,
    *,
    l2: float = 1.0,
    pos_weight: float = 1.0,
    steps: int = 300,
    lr: float = 0.1,
    seed: int = 0,
) -> LinearErrorProbe:
    """Train a deterministic full-batch logistic probe with L2 penalty."""
    x_raw = features.detach().to(torch.float32).cpu()
    y = torch.tensor(labels, dtype=torch.float32)
    if x_raw.ndim != 2 or x_raw.shape[0] != y.shape[0]:
        raise ValueError("features and labels must agree on n samples")
    if x_raw.shape[0] == 0:
        raise ValueError("cannot train probe on empty data")
    mean = x_raw.mean(dim=0)
    std = x_raw.std(dim=0, unbiased=False).clamp_min(1e-6)
    x = (x_raw - mean) / std
    torch.manual_seed(seed)
    d = x.shape[1]
    weights = torch.zeros(d, dtype=torch.float32, requires_grad=True)
    bias = torch.zeros(1, dtype=torch.float32, requires_grad=True)
    opt = torch.optim.Adam([weights, bias], lr=lr)
    pw = torch.tensor(float(pos_weight), dtype=torch.float32)
    for _ in range(steps):
        opt.zero_grad()
        logits = x @ weights + bias
        loss = torch.nn.functional.binary_cross_entropy_with_logits(
            logits, y, pos_weight=pw
        ) + float(l2) * (weights.pow(2).sum() / max(1, d))
        loss.backward()
        opt.step()
    return LinearErrorProbe(
        mean=mean.tolist(),
        std=std.tolist(),
        weights=weights.detach().tolist(),
        bias=float(bias.detach().item()),
        l2=float(l2),
        pos_weight=float(pos_weight),
        steps=int(steps),
        lr=float(lr),
    )


__all__ = [
    "LinearErrorProbe",
    "extract_last_hidden_features",
    "train_linear_error_probe",
]
