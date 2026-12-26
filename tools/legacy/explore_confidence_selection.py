#!/usr/bin/env python3
"""Dev-only exploration of a two-pass margin-confidence selection gate.

Trains one residual socket on base-wrong training items, then measures base and
organ outputs/margins on held-out dev. Selection rules are swept analytically
on dev only; OOD is not touched.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch

from organforge.adapters.hf import HFAdapter
from organforge.bus.schemas import canonical
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.experiments.runner import (
    ExperimentConfig,
    SeedConfig,
    build_training_dataset,
    get_skill,
    ordered_items,
    prompt_answer_margin,
    resolve_hf_model_path,
)
from organforge.train.socket_train import (
    TorchSocket,
    host_fingerprint,
    train_socket,
)


def _eval_item(adapter, skill, item, max_new, seed, cfg):
    tokens = list(adapter.generate(item["prompt"], cfg))
    raw = "".join(tokens)
    parsed = skill.grounding.parse(raw)
    ans = parsed.fields.get("answer", "") if parsed else ""
    ok = ans.strip().lower() == str(item["answer"]).strip().lower()
    return raw, ok


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", default="Qwen2.5-0.5B-Instruct")
    p.add_argument("--skill-id", default="hf_semantic_label_instruct")
    p.add_argument("--bus-layer", type=int, default=22)
    p.add_argument("--max-train-items", type=int, default=64)
    p.add_argument("--max-eval-items", type=int, default=32)
    p.add_argument("--train-steps", type=int, default=50)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--max-new", type=int, default=2)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--eval-split", choices=["heldout", "ood"], default="heldout")
    p.add_argument("--output", required=True)
    args = p.parse_args(argv)
    t0 = time.time()

    cfg = ExperimentConfig(
        model_id=args.model_id, model_path=args.model_id,
        skill_id=args.skill_id, bus_layer=args.bus_layer,
        train_steps=args.train_steps, lr=0.01, rank=args.rank,
        max_new=args.max_new, use_chat_template=True,
        parse_completion_only=True, inference_delta_scale=1000.0,
        train_delta_scale=2.0, train_filter="base_wrong",
        seeds=SeedConfig(
            model_init_seed=args.seed, socket_init_seed=args.seed,
            dataset_order_seed=args.seed, generation_seed=args.seed,
            sham_seed=args.seed + 1,
        ),
        conditions=("base", "organ"),
    )
    torch.manual_seed(args.seed)
    adapter = HFAdapter.from_pretrained(
        args.model_id, resolve_hf_model_path(args.model_id),
        bus_layer=args.bus_layer, seed=args.seed,
    )
    adapter.set_chat_template(True)
    adapter.freeze()
    wrapper = adapter.model
    fp = adapter.fingerprint()
    skill = get_skill(args.skill_id)

    pool = ordered_items(skill.train_items, args.seed)[: args.max_train_items]
    wrong = []
    for item in pool:
        tokens = list(adapter.generate(item["prompt"], {
            "max_new": args.max_new, "temperature": 0.0,
            "seed": args.seed, "use_chat_template": True,
        }))
        parsed = skill.grounding.parse("".join(tokens))
        ans = parsed.fields.get("answer", "") if parsed else ""
        if ans.strip().lower() != str(item["answer"]).strip().lower():
            wrong.append(item)
    dataset, train_ids = build_training_dataset(
        wrapper, adapter, replace(skill, train_items=wrong),
        args.bus_layer, True, 2.0, args.seed, None, "prefill",
    )
    torch.manual_seed(args.seed)
    socket = TorchSocket(adapter.d_model, args.rank)
    tr = train_socket(wrapper, socket, dataset, steps=args.train_steps,
                      lr=0.01, seed=args.seed, mode="batched")
    invariants = {
        "base_mut_zero": (
            not tr.host_mutated and adapter.fingerprint() == fp
            and host_fingerprint(wrapper) == fp
        ),
        "gradient_isolation": tr.host_grads_all_none and tr.socket_grad_nonzero,
    }

    split_items = list(
        skill.heldout_items if args.eval_split == "heldout"
        else getattr(skill, "ood_items", [])
    )
    dev = ordered_items(split_items, args.seed)[: args.max_eval_items]
    gen_cfg = {
        "max_new": args.max_new, "temperature": 0.0,
        "seed": args.seed, "use_chat_template": True,
    }
    rows = []
    for item in dev:
        base_margin = prompt_answer_margin(adapter, item["prompt"], True)
        base_raw, base_ok = _eval_item(adapter, skill, item, args.max_new, args.seed, gen_cfg)
        hook = OrganHook(socket, scale=1000.0, rule="prefill_only")
        handle = register_organ_hook(adapter, args.bus_layer, hook)
        try:
            hook.reset()
            organ_raw, organ_ok = _eval_item(
                adapter, skill, item, args.max_new, args.seed, gen_cfg
            )
            ids = adapter._encode_ids(item["prompt"], use_chat_template=True)
            hook.reset()
            with torch.no_grad():
                logits = wrapper.forward(torch.tensor([ids], dtype=torch.long))
            top2 = torch.topk(logits[0, -1, :].float(), 2).values
            organ_margin = float((top2[0] - top2[1]).item())
        finally:
            handle.remove()
        rows.append({
            "id": str(item["id"]),
            "base_ok": bool(base_ok),
            "organ_ok": bool(organ_ok),
            "base_margin": base_margin,
            "organ_margin": organ_margin,
            "base_raw": base_raw,
            "organ_raw": organ_raw,
        })

    rules = []
    deltas = [-0.5, -0.25, 0.0, 0.25, 0.5, 1.0, 1.5]
    thresholds = sorted({r["base_margin"] for r in rows})
    for delta in deltas:
        for use_base_gate in (False, True):
            gate_options = thresholds if use_base_gate else [None]
            for threshold in gate_options:
                def fire_for(r):
                    fire = r["organ_margin"] >= r["base_margin"] + delta
                    if use_base_gate:
                        fire = fire and r["base_margin"] < threshold
                    return fire

                def ok_for(r):
                    return r["organ_ok"] if fire_for(r) else r["base_ok"]

                wrong_set = [r for r in rows if not r["base_ok"]]
                right_set = [r for r in rows if r["base_ok"]]
                rules.append({
                    "delta": delta,
                    "base_gate": bool(use_base_gate),
                    "base_threshold": threshold,
                    "fired_n": sum(fire_for(r) for r in rows),
                    "routed_accuracy": sum(ok_for(r) for r in rows) / len(rows),
                    "base_wrong_subset": (
                        sum(ok_for(r) for r in wrong_set) / len(wrong_set)
                        if wrong_set else 0.0
                    ),
                    "base_right_subset": (
                        sum(ok_for(r) for r in right_set) / len(right_set)
                        if right_set else 0.0
                    ),
                })

    valid = [
        r for r in rules
        if r["base_right_subset"] >= 1.0 and r["base_wrong_subset"] > 0.0
    ]
    chosen_rule = max(
        valid, key=lambda r: (r["routed_accuracy"], r["base_wrong_subset"], -r["fired_n"])
    ) if valid else max(rules, key=lambda r: r["routed_accuracy"])

    report = {
        "args": vars(args),
        "model_fingerprint": fp,
        "train_residual_n": len(train_ids),
        "base_accuracy": sum(r["base_ok"] for r in rows) / len(rows),
        "organ_always_accuracy": sum(r["organ_ok"] for r in rows) / len(rows),
        "rows": rows,
        "rules": rules,
        "chosen_rule": chosen_rule,
        "invariants": invariants,
        "wall_time_s": time.time() - t0,
    }
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    (out / "confidence_sweep.json").write_text(
        json.dumps(report, indent=2, sort_keys=True)
    )
    print(json.dumps({
        "base_accuracy": report["base_accuracy"],
        "organ_always_accuracy": report["organ_always_accuracy"],
        "train_residual_n": len(train_ids),
        "chosen_rule": chosen_rule,
        "invariants": invariants,
        "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
