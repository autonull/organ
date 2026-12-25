"""End-to-end socket training on a frozen HF host (TODO7 impact track).

Only socket parameters are updated; the host stays frozen (BaseMut=0, I1, I3).
Gradients flow from the answer-token cross-entropy through the frozen upper
layers and lm_head into the rank-8 socket. Injection scale equals the
inference scale so training and evaluation use the same operator.
"""
from __future__ import annotations

import torch
import torch.nn.functional as F

from organforge.train.socket_train import TrainResult, host_fingerprint


def train_socket_e2e(
    wrapper: torch.nn.Module,
    adapter: object,
    socket: torch.nn.Module,
    items: list[dict],
    *,
    bus_layer: int,
    use_chat_template: bool,
    scale: float,
    steps: int,
    lr: float,
    seed: int = 0,
) -> TrainResult:
    """Train socket end-to-end with full-vocabulary answer CE loss."""
    device = next(wrapper.parameters()).device
    fp_before = host_fingerprint(wrapper)
    wrapper.eval()
    for p in wrapper.parameters():
        p.requires_grad = False
        p.grad = None

    torch.manual_seed(seed)
    socket = socket.to(device=device, dtype=torch.float32).train()
    opt = torch.optim.Adam(socket.parameters(), lr=float(lr))

    cores = []
    targets = []
    for item in items:
        ids = adapter._encode_ids(item["prompt"], use_chat_template=use_chat_template)
        with torch.no_grad():
            hidden = wrapper.forward(
                torch.tensor([ids], dtype=torch.long, device=device),
                layer_override=bus_layer,
            )
        cores.append(hidden[0, len(ids) - 1, :].detach().to(torch.float32))
        answer_ids = adapter._encode_ids(str(item["answer"]), use_chat_template=False)
        if not answer_ids:
            raise ValueError(f"Empty answer token for {item['answer']!r}")
        targets.append(int(answer_ids[0]))
    core_tensor = torch.stack(cores)
    target_tensor = torch.tensor(targets, dtype=torch.long, device=device)

    loss_val = 0.0
    for _ in range(int(steps)):
        opt.zero_grad()
        delta = socket(core_tensor) * float(scale)
        hidden = (core_tensor + delta).unsqueeze(1)
        final = wrapper.continue_from_layer(hidden, start_layer=bus_layer)
        logits = wrapper.get_logits_from_hidden(final)[:, -1, :]
        loss = F.cross_entropy(logits, target_tensor)
        loss.backward()
        opt.step()
        loss_val = float(loss.item())

    host_grads_all_none = all(p.grad is None for p in wrapper.parameters())
    socket_grad_nonzero = bool(
        getattr(socket, "A", None) is not None
        and socket.A.grad is not None
        and torch.isfinite(socket.A.grad).all()
        and float(socket.A.grad.abs().sum().item()) > 0.0
    )
    fp_after = host_fingerprint(wrapper)
    return TrainResult(
        host_fingerprint_before=fp_before,
        host_fingerprint_after=fp_after,
        host_mutated=fp_after != fp_before,
        host_grads_all_none=host_grads_all_none,
        socket_grad_nonzero=socket_grad_nonzero,
        steps=int(steps),
        loss=loss_val,
    )


__all__ = ["train_socket_e2e"]
