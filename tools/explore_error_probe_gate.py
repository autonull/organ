#!/usr/bin/env python3
"""Dev-only exploration of a learned base-error probe as organ abstention gate.

Trains a small linear logistic probe on training-split hidden states to predict
base-wrong items, sweeps probe/threshold configurations on held-out dev, and
reports the best configuration that preserves base-right items. OOD is not
touched unless explicitly selected.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch

from organforge.adapters.hf import HFAdapter
from organforge.experiments.abstention import (
    extract_last_hidden_features,
    train_linear_error_probe,
)
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.experiments.runner import (
    build_training_dataset,
    get_skill,
    ordered_items,
    prompt_answer_margin,
    resolve_hf_model_path,
)
from organforge.train.socket_train import TorchSocket, host_fingerprint, train_socket


def _generate(adapter, skill, item, max_new, seed):
    tokens = list(adapter.generate(item["prompt"], {
        "max_new": max_new, "temperature": 0.0, "seed": seed,
        "use_chat_template": True,
    }))
    raw = "".join(tokens)
    parsed = skill.grounding.parse(raw)
    ans = parsed.fields.get("answer", "") if parsed else ""
    ok = ans.strip().lower() == str(item["answer"]).strip().lower()
    return ok


def _sweep_gate(scores, base_ok, organ_ok):
    thresholds = sorted(set(scores))
    rows = []
    for threshold in thresholds:
        fired = [s >= threshold for s in scores]
        wrong = [i for i, ok in enumerate(base_ok) if not ok]
        right = [i for i, ok in enumerate(base_ok) if ok]
        chosen = [organ_ok[i] if fired[i] else base_ok[i]
                  for i in range(len(base_ok))]
        rows.append({
            "threshold": threshold,
            "fired_n": sum(fired),
            "routed_accuracy": sum(chosen) / len(chosen),
            "base_wrong_subset": (
                sum(chosen[i] for i in wrong) / len(wrong) if wrong else 0.0
            ),
            "base_right_subset": (
                sum(chosen[i] for i in right) / len(right) if right else 0.0
            ),
        })
    return rows


def _choose(rows):
    valid = [
        r for r in rows
        if r["base_right_subset"] >= 1.0 and r["base_wrong_subset"] > 0.0
    ]
    if valid:
        chosen = max(
            valid,
            key=lambda r: (r["routed_accuracy"], r["base_wrong_subset"], -r["fired_n"]),
        )
        chosen["selection"] = "best_accuracy_preserving_base_right"
    else:
        chosen = max(rows, key=lambda r: r["routed_accuracy"])
        chosen["selection"] = "best_accuracy_fallback"
    return chosen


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
    train_labels = []
    wrong_items = []
    for item in pool:
        ok = _generate(adapter, skill, item, args.max_new, args.seed)
        train_labels.append(0 if ok else 1)
        if not ok:
            wrong_items.append(item)
    train_prompts = [it["prompt"] for it in pool]
    train_hidden = extract_last_hidden_features(
        adapter, train_prompts, True, args.bus_layer
    )
    train_margins = torch.tensor(
        [prompt_answer_margin(adapter, pr, True) for pr in train_prompts],
        dtype=torch.float32,
    )
    feature_sets = {
        "hidden": train_hidden,
        "hidden_plus_margin": torch.cat(
            [train_hidden, train_margins.unsqueeze(1)], dim=1
        ),
    }

    dataset, _ = build_training_dataset(
        wrapper, adapter, replace(skill, train_items=wrong_items),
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
    eval_items = ordered_items(split_items, args.seed)[: args.max_eval_items]
    base_ok, organ_ok = [], []
    for item in eval_items:
        base_ok.append(_generate(adapter, skill, item, args.max_new, args.seed))
        hook = OrganHook(socket, scale=1000.0, rule="prefill_only")
        handle = register_organ_hook(adapter, args.bus_layer, hook)
        try:
            hook.reset()
            organ_ok.append(
                _generate(adapter, skill, item, args.max_new, args.seed)
            )
        finally:
            handle.remove()
    eval_prompts = [it["prompt"] for it in eval_items]
    eval_hidden = extract_last_hidden_features(
        adapter, eval_prompts, True, args.bus_layer
    )
    eval_margins = torch.tensor(
        [prompt_answer_margin(adapter, pr, True) for pr in eval_prompts],
        dtype=torch.float32,
    )
    eval_feature_sets = {
        "hidden": eval_hidden,
        "hidden_plus_margin": torch.cat(
            [eval_hidden, eval_margins.unsqueeze(1)], dim=1
        ),
    }

    probes = []
    for feature_name, train_x in feature_sets.items():
        eval_x = eval_feature_sets[feature_name]
        for l2 in (0.1, 1.0, 10.0, 100.0):
            for pos_weight in (1.0, 3.0):
                probe = train_linear_error_probe(
                    train_x, train_labels, l2=l2,
                    pos_weight=pos_weight, seed=args.seed,
                )
                scores = probe.score(eval_x).tolist()
                sweep = _sweep_gate(scores, base_ok, organ_ok)
                chosen = _choose(sweep)
                probes.append({
                    "feature_set": feature_name,
                    "l2": l2,
                    "pos_weight": pos_weight,
                    "chosen": chosen,
                    "probe": probe.to_dict(),
                    "scores": scores,
                })

    def _rank(p):
        c = p["chosen"]
        return (
            c["base_right_subset"] >= 1.0,
            c["routed_accuracy"],
            c["base_wrong_subset"],
            -c["fired_n"],
        )
    best = max(probes, key=_rank)

    # Baseline: base-margin threshold gate (no learned probe).
    margin_scores = [float(x) for x in eval_margins.tolist()]
    margin_sweep = _sweep_gate(margin_scores, base_ok, organ_ok)
    margin_best = _choose(margin_sweep)

    report = {
        "args": vars(args),
        "model_fingerprint": fp,
        "train_n": len(pool),
        "train_wrong_n": sum(train_labels),
        "base_accuracy": sum(base_ok) / len(base_ok),
        "organ_always_accuracy": sum(organ_ok) / len(organ_ok),
        "base_ok": base_ok,
        "organ_ok": organ_ok,
        "eval_margins": margin_scores,
        "probes": [
            {k: v for k, v in p.items() if k != "probe"} for p in probes
        ],
        "best": {k: v for k, v in best.items() if k != "probe"},
        "best_probe": best["probe"],
        "margin_baseline": margin_best,
        "invariants": invariants,
        "wall_time_s": time.time() - t0,
    }
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    (out / "error_probe_sweep.json").write_text(
        json.dumps(report, indent=2, sort_keys=True)
    )
    (out / "best_probe.json").write_text(
        json.dumps(best["probe"], indent=2, sort_keys=True)
    )
    print(json.dumps({
        "base_accuracy": report["base_accuracy"],
        "organ_always_accuracy": report["organ_always_accuracy"],
        "train_wrong_n": report["train_wrong_n"],
        "best": report["best"],
        "margin_baseline": report["margin_baseline"],
        "invariants": invariants,
        "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
