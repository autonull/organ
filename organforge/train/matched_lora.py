"""Matched LoRA comparison arm on a frozen HF host (TODO8 §2 / T1).

Trains PEFT LoRA adapters on exactly the same 512 prompt->answer items, 300
steps, and full-vocabulary answer-token CE objective as `train_socket_e2e`.
Base host weights stay frozen (BaseMut=0); only LoRA A/B tensors are updated.
The injected LoRA layers are removable so the canonical socket path is untouched.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import torch
import torch.nn.functional as F

from organforge.train.socket_train import TrainResult, host_fingerprint


def _base_fingerprint(model: torch.nn.Module) -> str:
    """Fingerprint of base host weights only (ignores injected lora_A / lora_B)."""
    import hashlib

    h = hashlib.sha256()
    for name, p in sorted(model.named_parameters()):
        if "lora_A" in name or "lora_B" in name:
            continue
        h.update(name.encode("utf-8"))
        h.update(b"=")
        h.update(p.detach().cpu().to(torch.float32).numpy().tobytes())
    return h.hexdigest()


def _auto_target_modules(model: torch.nn.Module) -> list[str]:
    """Select attention projection linear class names present in the host."""
    names = [name.rsplit(".", 1)[-1] for name, _ in model.named_modules()]
    for candidates in (
        ["q_proj", "k_proj", "v_proj", "o_proj"],
        ["q_attn", "k_attn", "v_attn", "c_proj"],
        ["c_attn", "c_proj"],
    ):
        if all(c in names for c in candidates):
            return candidates
    raise RuntimeError(f"Cannot auto-detect LoRA target modules for {type(model).__name__}")


def apply_lora(inner: torch.nn.Module, rank: int, seed: int) -> tuple[Any, Any]:
    """Inject LoRA in place into *inner*; return (peft_config, restore_fn)."""
    from peft import LoraConfig, TaskType, get_peft_model

    targets = [
        name for name, mod in inner.named_modules()
        if name.rsplit(".", 1)[-1] in set(_auto_target_modules(inner))
        and isinstance(mod, torch.nn.Linear)
    ]
    saved = {}
    for name in targets:
        mod = inner.get_submodule(name)
        saved[name] = (
            getattr(mod, "lora_A", None),
            getattr(mod, "lora_B", None),
            getattr(mod, "scaling", None),
        )
    torch.manual_seed(seed)
    config = LoraConfig(
        r=int(rank),
        lora_alpha=int(rank) * 2,
        target_modules=targets,
        lora_dropout=0.0,
        bias="none",
        task_type=TaskType.CAUSAL_LM,
    )

    def restore() -> None:
        for name, (a, b, scaling) in saved.items():
            mod = inner.get_submodule(name)
            mod.lora_A = a
            mod.lora_B = b
            mod.scaling = scaling

    peft_model = get_peft_model(inner, config)
    return peft_model, restore


@dataclass
class MatchedLoRAResult:
    train: TrainResult
    trainable_params: int
    host_params: int
    target_modules: list[str]
    lora_alpha: float


def train_matched_lora(
    wrapper: torch.nn.Module,
    adapter: Any,
    items: list[dict],
    *,
    bus_layer: int,
    use_chat_template: bool,
    steps: int,
    lr: float,
    rank: int,
    seed: int = 0,
    restore_fn: Any = None,
    target_mode: str = "first_token",
    minibatch: int = 16,
    answer_final_weight: float = 1.0,
    injection_mode: str = "prefill",
) -> MatchedLoRAResult:
    """Train a rank-`rank` LoRA adapter on the frozen host CE objective."""
    device = next(wrapper.parameters()).device
    fp_before = _base_fingerprint(wrapper)
    wrapper.eval()
    for p in wrapper.parameters():
        p.requires_grad = False
        p.grad = None

    # Precompute bus-layer cores with the frozen base host, exactly as in
    # train_socket_e2e (LoRA has no lower-layer advantage on core extraction).
    if target_mode not in ("first_token", "answer_sequence"):
        raise ValueError(f"Unknown target_mode: {target_mode!r}")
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

    torch.manual_seed(seed)
    lora_params = [
        p for name, p in wrapper.named_parameters()
        if "lora_A" in name or "lora_B" in name
    ]
    for p in lora_params:
        p.requires_grad = True
        p.data = p.data.to(device=device)
    host_params = sum(
        p.numel() for name, p in wrapper.named_parameters()
        if "lora_A" not in name and "lora_B" not in name
    )
    trainable_params = sum(p.numel() for p in lora_params)
    opt = torch.optim.Adam(lora_params, lr=float(lr))

    n_items = core_tensor.shape[0]
    chunk = 64
    loss_val = 0.0
    if target_mode == "first_token":
        for _ in range(int(steps)):
            opt.zero_grad()
            step_loss = 0.0
            for start in range(0, n_items, chunk):
                end = min(start + chunk, n_items)
                final = wrapper.continue_from_layer(
                    core_tensor[start:end].unsqueeze(1), start_layer=bus_layer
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
                final = wrapper.continue_from_layer(
                    seq_hidden, start_layer=bus_layer
                )
                pos = torch.arange(
                    prompt_len - 1, prompt_len - 1 + len(answer_ids),
                    dtype=torch.long, device=device,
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

    fp_after = _base_fingerprint(wrapper)
    host_grads_all_none = all(
        p.grad is None for name, p in wrapper.named_parameters()
        if "lora_A" not in name and "lora_B" not in name
    )
    lora_grad_nonzero = bool(
        lora_params
        and any(
            p.grad is not None and torch.isfinite(p.grad).all()
            and float(p.grad.abs().sum().item()) > 0.0
            for p in lora_params
        )
    )
    if restore_fn is not None:
        restore_fn()
    return MatchedLoRAResult(
        train=TrainResult(
            host_fingerprint_before=fp_before,
            host_fingerprint_after=fp_after,
            host_mutated=fp_after != fp_before,
            host_grads_all_none=host_grads_all_none,
            socket_grad_nonzero=lora_grad_nonzero,
            steps=int(steps),
            loss=loss_val,
        ),
        trainable_params=trainable_params,
        host_params=host_params,
        target_modules=_auto_target_modules(wrapper),
        lora_alpha=float(int(rank) * 2),
    )


__all__ = ["MatchedLoRAResult", "apply_lora", "train_matched_lora"]
