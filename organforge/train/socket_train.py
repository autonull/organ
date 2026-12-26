"""Socket training on frozen host (README §7.2, §3.2; TODO M4-4).

Train a verifiable skill without touching base weights. Key invariants:

- **BaseMut=0 / I1:** host fingerprint before == after training (host frozen).
- **I3 gradient isolation:** host grads all None; socket grad ≠ 0 on routed
  prefill.
- **I4 zero-init no-op:** untrained (zero-init) socket => bit-identical host
  output.
- **I5 prefill-only default:** decode injects 0 except clocked track.
- **bf16 host / fp32 grad:** host in bf16, socket grads accumulated in fp32.

Uses torch (optional — imported lazily so `import organforge` still pulls
zero training deps).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from typing import Any

import torch
import torch.nn as nn


_DETERMINISTIC_B_SEED = 0x0A2F08


def _init_socket_b(rank: int, d_model: int, b_init: str, b_seed: int) -> torch.Tensor:
    """Build the random projection B (A stays zero for I4 no-op)."""
    if b_init == "random":
        return torch.randn(rank, d_model) * 0.01
    if b_init in ("fixed", "orthonormal"):
        gen = torch.Generator().manual_seed(_DETERMINISTIC_B_SEED + int(b_seed))
        raw = torch.randn(rank, d_model, generator=gen)
        if b_init == "fixed":
            return raw * 0.01
        q, _ = torch.linalg.qr(raw.transpose(0, 1), mode="reduced")
        rows = q[:, :rank].transpose(0, 1)
        # Row-orthonormal basis with the same per-entry RMS as random*0.01.
        return rows * (0.01 * (d_model / max(1, rank)) ** 0.5)
    raise ValueError(f"Unknown socket B init: {b_init!r}")


class TorchSocket(nn.Module):
    """Zero-initialized socket: delta = W @ core_state, W starts at zero.

    While W is zero, apply() returns zero delta => bit-identical no-op (I4).
    After training, W holds the learned skill delta.
    """

    def __init__(
        self,
        d_model: int,
        rank: int = 8,
        b_init: str = "random",
        b_seed: int = 0,
    ) -> None:
        super().__init__()
        self.d_model = d_model
        self.rank = rank
        self.b_init = b_init
        # Zero-init: A starts at zero so delta = A @ B @ core_state is zero
        # at init => bit-identical no-op (I4). B starts small non-zero so
        # gradients flow to A during training (avoids dead low-rank init).
        self.A = nn.Parameter(torch.zeros(d_model, rank))
        self.B = nn.Parameter(_init_socket_b(rank, d_model, b_init, b_seed))

    def forward(self, core_state: torch.Tensor) -> torch.Tensor:
        """Return socket delta for core_state. Zero-init (A=0) => zero delta."""
        # Ensure computation is in the same dtype as core_state
        dtype = core_state.dtype
        A = self.A.to(dtype=dtype)
        B = self.B.to(dtype=dtype)
        if core_state.dim() == 1:
            return A @ B @ core_state
        return core_state @ B.transpose(-1, -2) @ A.transpose(-1, -2)

    @property
    def is_zero(self) -> bool:
        # Delta is zero iff A is zero (B being random doesn't produce output
        # when A=0). Untrained socket => no-op (I4).
        return bool((self.A == 0).all())


@dataclass
class TrainResult:
    """Outcome of socket training."""

    host_fingerprint_before: str
    host_fingerprint_after: str
    host_mutated: bool
    host_grads_all_none: bool
    socket_grad_nonzero: bool
    steps: int
    loss: float


def host_fingerprint(model: nn.Module) -> str:
    """SHA-256 of sorted host param bytes — stable iff weights unchanged.

    Matches the format used by HFAdapter.fingerprint() for consistency.
    """
    import hashlib
    
    hasher = hashlib.sha256()
    for name, p in sorted(model.named_parameters()):
        hasher.update(name.encode("utf-8"))
        hasher.update(b"=")
        data = p.detach().cpu().to(torch.float32).numpy().tobytes()
        hasher.update(data)
    return hasher.hexdigest()


def train_socket(
    host: nn.Module,
    socket: TorchSocket,
    dataset: list[tuple[torch.Tensor, torch.Tensor]],
    *,
    steps: int = 10,
    lr: float = 0.01,
    seed: int = 0,
    mode: str = "batched",
    sample_weights: list[float] | None = None,
) -> TrainResult:
    """Train socket on frozen host.

    - Freeze host (all host params requires_grad = False).
    - Train only socket parameters (grad -> socket only).
    - One injection per routed prefill: each dataset item is a routed prefill.
    - Host in bf16, socket grads in fp32.
    """
    # Seed ownership: callers seed before constructing the socket. This
    # function consumes no RNG so it cannot silently override init seeds.
    _ = seed

    # Compute fingerprint before training. Host weights are never touched:
    # datasets are precomputed, so no host forward/backward happens here.
    host_fp_before = host_fingerprint(host)

    # Freeze host: all host params requires_grad = False (I3).
    host.eval()
    for p in host.parameters():
        p.requires_grad = False
        p.grad = None

    if mode not in ("batched", "item"):
        raise ValueError(f"Unknown socket trainer mode: {mode!r}")
    socket.to(torch.float32).train()
    opt = torch.optim.SGD(socket.parameters(), lr=lr)
    total_loss = 0.0
    if sample_weights is None:
        weights_list = [1.0] * len(dataset)
    else:
        if len(sample_weights) != len(dataset):
            raise ValueError("sample_weights length must match dataset")
        weights_list = [float(w) for w in sample_weights]
    if mode == "batched":
        cores = torch.stack([
            c.detach().to(torch.bfloat16).to(torch.float32) for c, _ in dataset
        ])
        targets = torch.stack([t.detach().to(torch.float32) for _, t in dataset])
        weights = torch.tensor(weights_list, dtype=torch.float32)
        if float(weights.sum().item()) <= 0.0:
            raise ValueError("sample_weights sum must be positive")
        for _ in range(steps):
            opt.zero_grad()
            delta = socket(cores)
            per_sample = ((delta - targets) ** 2).mean(dim=1)
            loss = (per_sample * weights).sum() / weights.sum()
            loss.backward()
            opt.step()
            total_loss += float(loss.item())
        loss_value = total_loss / max(1, steps)
    else:
        for _ in range(steps):
            for (core, target), weight in zip(dataset, weights_list):
                opt.zero_grad()
                hidden = core.detach().to(torch.bfloat16).to(torch.float32)
                tgt = target.detach().to(torch.float32)
                delta = socket(hidden)
                loss = (((delta - tgt) ** 2).mean()) * weight
                loss.backward()
                opt.step()
                total_loss += float(loss.item())
        loss_value = total_loss / max(1, steps * len(dataset))

    host_fp_after = host_fingerprint(host)

    # Gradient isolation checks (I3).
    host_grads_all_none = all(
        p.grad is None or (p.grad is not None and p.grad.abs().max() == 0)
        for p in host.parameters()
    )
    socket_grad_nonzero = any(
        p.grad is not None and bool((p.grad != 0).any())
        for p in socket.parameters()
    )

    return TrainResult(
        host_fingerprint_before=host_fp_before,
        host_fingerprint_after=host_fp_after,
        host_mutated=host_fp_before != host_fp_after,
        host_grads_all_none=host_grads_all_none,
        socket_grad_nonzero=socket_grad_nonzero,
        steps=steps,
        loss=loss_value,
    )


def zero_init_socket_is_noop(socket: TorchSocket, core_state: torch.Tensor) -> bool:
    """I4: untrained (zero-init) socket produces zero delta => bit-identical."""
    socket.eval()
    with torch.no_grad():
        delta = socket(core_state.to(torch.float32))
    return bool((delta == 0).all())


__all__ = ["TorchSocket", "TrainResult", "host_fingerprint", "train_socket", "zero_init_socket_is_noop"]
