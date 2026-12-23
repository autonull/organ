#!/usr/bin/env python3
"""Dev-only exploration for Candidate A (preserve-capability).

Trains one residual socket on base-wrong training items, evaluates base and
always-on organ on the held-out dev split, then sweeps confidence-gate
thresholds analytically from the per-item base margins. Does not touch OOD.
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
from organforge.experiments.runner import (
    ExperimentConfig,
    SeedConfig,
    build_training_dataset,
    evaluate_condition,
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


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", default="Qwen2.5-0.5B-Instruct")
    p.add_argument("--skill-id", default="hf_semantic_label_instruct")
    p.add_argument("--bus-layer", type=int, default=22)
    p.add_argument("--max-train-items", type=int, default=32)
    p.add_argument("--max-eval-items", type=int, default=16)
    p.add_argument("--train-steps", type=int, default=50)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--max-new", type=int, default=2)
    p.add_argument("--seed", type=int, default=0)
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

    model_path = resolve_hf_model_path(args.model_id)
    torch.manual_seed(args.seed)
    adapter = HFAdapter.from_pretrained(
        args.model_id, model_path, bus_layer=args.bus_layer, seed=args.seed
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
        raw = "".join(tokens)
        parsed = skill.grounding.parse(raw)
        ans = parsed.fields.get("answer", "") if parsed else ""
        if ans.strip().lower() != str(item["answer"]).strip().lower():
            wrong.append(item)
    training_skill = replace(skill, train_items=wrong)
    dataset, train_ids = build_training_dataset(
        wrapper, adapter, training_skill, args.bus_layer, True, 2.0,
        args.seed, None, "prefill",
    )
    torch.manual_seed(args.seed)
    socket = TorchSocket(adapter.d_model, args.rank)
    train_result = train_socket(
        wrapper, socket, dataset, steps=args.train_steps, lr=0.01,
        seed=args.seed, mode="batched",
    )
    invariants = {
        "base_mut_zero": (
            not train_result.host_mutated
            and adapter.fingerprint() == fp
            and host_fingerprint(wrapper) == fp
        ),
        "gradient_isolation": (
            train_result.host_grads_all_none and train_result.socket_grad_nonzero
        ),
    }

    dev = ordered_items(skill.heldout_items, args.seed)[: args.max_eval_items]
    cfg_hash = hashlib.sha256(canonical(cfg.to_dict()).encode()).hexdigest()[:16]
    base_recs, base_acc, _ = evaluate_condition(
        adapter, skill, dev, cfg, "base", None, fp, cfg_hash
    )
    organ_recs, organ_acc, _ = evaluate_condition(
        adapter, skill, dev, cfg, "organ", socket, fp, cfg_hash
    )
    base_map = {r.item_id: r.grader_result for r in base_recs}
    organ_map = {r.item_id: r.grader_result for r in organ_recs}
    margins = {
        str(item["id"]): prompt_answer_margin(adapter, item["prompt"], True)
        for item in dev
    }

    thresholds = sorted({0.0, *margins.values()})
    sweep = []
    for threshold in thresholds:
        fired = [iid for iid in base_map if margins[iid] < threshold]
        fired_set = set(fired)
        cond_map = {
            iid: (organ_map[iid] if iid in fired_set else base_map[iid])
            for iid in base_map
        }
        wrong_ids = [i for i, ok in base_map.items() if not ok]
        right_ids = [i for i, ok in base_map.items() if ok]
        sweep.append({
            "threshold": threshold,
            "routed_accuracy": (
                sum(cond_map.values()) / len(cond_map) if cond_map else 0.0
            ),
            "fired_n": len(fired),
            "base_wrong_subset": (
                sum(cond_map[i] for i in wrong_ids) / len(wrong_ids)
                if wrong_ids else 0.0
            ),
            "base_right_subset": (
                sum(cond_map[i] for i in right_ids) / len(right_ids)
                if right_ids else 0.0
            ),
        })

    valid = [
        row for row in sweep
        if row["base_right_subset"] >= 1.0
        and row["base_wrong_subset"] > 0.0
        and row["routed_accuracy"] >= base_acc
    ]
    if valid:
        chosen = max(
            valid,
            key=lambda r: (
                r["routed_accuracy"], r["base_wrong_subset"], -r["threshold"]
            ),
        )
        chosen["selection"] = "best_accuracy_preserving_base_right"
    else:
        chosen = max(sweep, key=lambda r: r["routed_accuracy"])
        chosen["selection"] = "best_accuracy_fallback"

    report = {
        "args": vars(args),
        "model_fingerprint": fp,
        "dev_items": [str(it["id"]) for it in dev],
        "train_residual_items": train_ids,
        "train_candidates": len(pool),
        "base_accuracy": base_acc,
        "organ_always_accuracy": organ_acc,
        "margins": margins,
        "invariants": invariants,
        "sweep": sweep,
        "chosen": chosen,
        "wall_time_s": time.time() - t0,
    }
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    (out / "gate_sweep.json").write_text(
        json.dumps(report, indent=2, sort_keys=True)
    )
    print(json.dumps({
        "base_accuracy": base_acc,
        "organ_always_accuracy": organ_acc,
        "train_residual_n": len(train_ids),
        "chosen": chosen,
        "invariants": invariants,
        "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
