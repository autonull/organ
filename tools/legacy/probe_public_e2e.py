#!/usr/bin/env python3
"""Dev-only GPU probe: end-to-end rank-8 socket training on public slices.

Trains TorchSocket parameters only, with gradients flowing through the frozen
host's upper layers and lm_head. Does not touch OOD or confirmation splits.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch
import torch.nn.functional as F

from organforge.adapters.hf import HFAdapter
from organforge.experiments.runner import (
    get_skill,
    ordered_items,
    resolve_hf_model_path,
)
from organforge.train.socket_train import TorchSocket


def _cores(adapter, wrapper, prompts, bus_layer, device):
    rows = []
    for p in prompts:
        ids = adapter._encode_ids(p, use_chat_template=True)
        with torch.no_grad():
            h = wrapper.forward(
                torch.tensor([ids], dtype=torch.long, device=device),
                layer_override=bus_layer,
            )
        rows.append(h[0, len(ids) - 1, :].to(torch.float32))
    return torch.stack(rows)


def _class_logits(wrapper, cores, socket, scale, bus_layer, class_ids):
    if socket is None:
        h = cores.unsqueeze(1)
        final = wrapper.continue_from_layer(h, start_layer=bus_layer)
        return wrapper.get_logits_from_hidden(final)[:, -1, class_ids]
    delta = socket(cores.to(torch.float32)) * float(scale)
    h = (cores.to(delta.dtype) + delta).unsqueeze(1)
    final = wrapper.continue_from_layer(h, start_layer=bus_layer)
    logits = wrapper.get_logits_from_hidden(final)[:, -1, :]
    return logits[:, class_ids]


@torch.no_grad()
def _evaluate(adapter, wrapper, items, socket, scale, bus_layer, class_ids, device):
    correct_base = correct_organ = 0
    for it in items:
        ids = adapter._encode_ids(it["prompt"], use_chat_template=True)
        t = torch.tensor([ids], dtype=torch.long, device=device)
        with torch.no_grad():
            h = wrapper.forward(t, layer_override=bus_layer)
        core = h[0, len(ids) - 1, :].to(torch.float32)
        b_logits = wrapper.get_logits_from_hidden(
            wrapper.continue_from_layer(core.unsqueeze(0).unsqueeze(1), start_layer=bus_layer)
        )[0, -1, class_ids]
        o_logits = _class_logits(wrapper, core.unsqueeze(0), socket, scale, bus_layer, class_ids)[0]
        b_pred = class_ids[int(b_logits.argmax().item())]
        o_pred = class_ids[int(o_logits.argmax().item())]
        correct_base += int(b_pred == it["answer_id"])
        correct_organ += int(o_pred == it["answer_id"])
    n = len(items)
    return correct_base / n, correct_organ / n


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--skill-id", required=True)
    p.add_argument("--scale", type=float, default=5.0)
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--steps", type=int, default=200)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--max-train-items", type=int, default=64)
    p.add_argument("--max-dev-items", type=int, default=64)
    p.add_argument("--output", required=True)
    args = p.parse_args(argv)
    t0 = time.time()
    torch.manual_seed(args.seed)
    device = torch.device("cuda" if torch.cuda.is_available() else "cpu")
    adapter = HFAdapter.from_pretrained(
        args.model_id, resolve_hf_model_path(args.model_id),
        bus_layer=args.bus_layer, seed=args.seed,
    )
    adapter.set_chat_template(True)
    adapter.freeze()
    wrapper = adapter.model.to(device)
    wrapper.eval()
    fp = adapter.fingerprint()
    skill = get_skill(args.skill_id)
    labels = sorted({it["answer"] for it in skill.train_items})
    class_ids = torch.tensor(
        [adapter._encode_ids(a, use_chat_template=False)[0] for a in labels],
        dtype=torch.long, device=device,
    )
    label_to_id = dict(zip(labels, class_ids.tolist()))
    label_to_idx = {lab: i for i, lab in enumerate(labels)}
    train = ordered_items(list(skill.train_items), args.seed)[: args.max_train_items]
    dev = ordered_items(list(skill.heldout_items), args.seed)[: args.max_dev_items]
    for it in train + dev:
        it["answer_id"] = label_to_id[it["answer"]]

    train_cores = _cores(adapter, wrapper, [it["prompt"] for it in train], args.bus_layer, device)
    train_y = torch.tensor([label_to_idx[it["answer"]] for it in train], dtype=torch.long, device=device)
    dev_cores = _cores(adapter, wrapper, [it["prompt"] for it in dev], args.bus_layer, device)
    base_dev, _ = _evaluate(
        adapter, wrapper, dev, None, 0.0, args.bus_layer, class_ids, device
    )
    socket = TorchSocket(adapter.d_model, args.rank).to(device)
    opt = torch.optim.Adam(socket.parameters(), lr=args.lr)
    history = []
    for step in range(args.steps):
        opt.zero_grad()
        logits = _class_logits(wrapper, train_cores, socket, args.scale, args.bus_layer, class_ids)
        loss = F.cross_entropy(logits, train_y)
        loss.backward()
        opt.step()
        if step % 25 == 0 or step == args.steps - 1:
            socket.eval()
            dev_base, dev_organ = _evaluate(
                adapter, wrapper, dev, socket, args.scale, args.bus_layer, class_ids, device
            )
            socket.train()
            history.append({
                "step": step, "loss": round(float(loss.item()), 4),
                "dev_base": round(dev_base, 4), "dev_organ": round(dev_organ, 4),
            })
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "skill_id": args.skill_id, "model_id": args.model_id,
        "device": str(device), "bus_layer": args.bus_layer,
        "scale": args.scale, "lr": args.lr, "steps": args.steps,
        "rank": args.rank, "seed": args.seed,
        "labels": labels, "class_ids": class_ids.tolist(),
        "host_fingerprint": fp,
        "base_mut_zero": adapter.fingerprint() == fp,
        "dev_base": round(base_dev, 4),
        "history": history,
        "wall_time_s": round(time.time() - t0, 1),
    }
    (out / "probe.json").write_text(json.dumps(report, indent=2, sort_keys=True))
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
