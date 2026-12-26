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
    target_mode: str = "first_token",
    minibatch: int = 16,
    answer_final_weight: float = 1.0,
    injection_mode: str = "prefill",
) -> TrainResult:
    """Train socket end-to-end with full-vocabulary answer CE loss.

    `first_token`: CE on the first answer token (single-token classification).
    `answer_sequence`: prefill-only delta injected at the last prompt position,
    CE over every teacher-forced answer token through the frozen upper layers.
    """
    device = next(wrapper.parameters()).device
    fp_before = host_fingerprint(wrapper)
    wrapper.eval()
    for p in wrapper.parameters():
        p.requires_grad = False
        p.grad = None

    torch.manual_seed(seed)
    socket = socket.to(device=device, dtype=torch.float32).train()
    opt = torch.optim.Adam(socket.parameters(), lr=float(lr))

    if target_mode not in ("first_token", "answer_sequence"):
        raise ValueError(f"Unknown target_mode: {target_mode!r}")
    if injection_mode not in ("prefill", "per_step"):
        raise ValueError(f"Unknown injection_mode: {injection_mode!r}")

    cores = []
    targets = []
    sequences = []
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
        if target_mode == "first_token":
            targets.append(int(answer_ids[0]))
        else:
            seq = ids + answer_ids
            with torch.no_grad():
                seq_hidden = wrapper.forward(
                    torch.tensor([seq], dtype=torch.long, device=device),
                    layer_override=bus_layer,
                )
            sequences.append((len(ids), seq_hidden.detach().clone(), answer_ids))
    core_tensor = torch.stack(cores)
    target_tensor = (
        torch.tensor(targets, dtype=torch.long, device=device)
        if target_mode == "first_token" else None
    )

    n_items = core_tensor.shape[0]
    chunk = 64
    loss_val = 0.0
    if target_mode == "first_token":
        for _ in range(int(steps)):
            opt.zero_grad()
            step_loss = 0.0
            for start in range(0, n_items, chunk):
                end = min(start + chunk, n_items)
                delta = socket(core_tensor[start:end]) * float(scale)
                hidden = (core_tensor[start:end] + delta).unsqueeze(1)
                final = wrapper.continue_from_layer(
                    hidden, start_layer=bus_layer
                )
                logits = wrapper.get_logits_from_hidden(final)[:, -1, :]
                part = F.cross_entropy(
                    logits, target_tensor[start:end], reduction="sum"
                )
                (part / n_items).backward()
                step_loss += float(part.item()) / n_items
            opt.step()
            loss_val = step_loss
    else:
        gen = torch.Generator().manual_seed(int(seed))
        mb = max(1, min(int(minibatch), n_items))
        for _ in range(int(steps)):
            opt.zero_grad()
            indices = torch.randint(0, n_items, (mb,), generator=gen).tolist()
            step_loss = 0.0
            for idx in indices:
                prompt_len, seq_hidden, answer_ids = sequences[idx]
                pos = torch.arange(
                    prompt_len - 1, prompt_len - 1 + len(answer_ids),
                    dtype=torch.long, device=device,
                )
                modified = seq_hidden.clone()
                if injection_mode == "prefill":
                    core = cores[idx]
                    delta = socket(core) * float(scale)
                    modified[0, prompt_len - 1, :] = (
                        core + delta
                    ).to(seq_hidden.dtype)
                else:
                    step_cores = seq_hidden[0, pos, :].detach().to(torch.float32)
                    deltas = socket(step_cores) * float(scale)
                    modified[0, pos, :] = (
                        step_cores + deltas
                    ).to(seq_hidden.dtype)
                final = wrapper.continue_from_layer(
                    modified, start_layer=bus_layer
                )
                logits = wrapper.get_logits_from_hidden(final)[0, pos, :]
                tgt = torch.tensor(answer_ids, dtype=torch.long, device=device)
                weights = torch.ones(len(answer_ids), dtype=torch.float32, device=device)
                weights[-1] = float(answer_final_weight)
                part = (
                    F.cross_entropy(logits, tgt, reduction="none") * weights
                ).sum()
                denom = mb * float(len(answer_ids) - 1 + answer_final_weight)
                (part / denom).backward()
                step_loss += float(part.item()) / denom
            opt.step()
            loss_val = step_loss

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
