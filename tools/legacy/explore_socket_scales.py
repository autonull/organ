#!/usr/bin/env python3
"""Exploratory scale/rule sweep for a trained socket (EXPLORATORY only)."""
from __future__ import annotations
import argparse, hashlib, json, sys, time
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch
from organforge.adapters.hf import HFAdapter
from organforge.experiments.runner import (
    ExperimentConfig, SeedConfig, build_training_dataset, get_skill,
    ordered_items, resolve_hf_model_path, evaluate_condition, make_sham_socket,
    manifest_hash,
)
from organforge.train.socket_train import TorchSocket, train_socket, zero_init_socket_is_noop

def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", default="SmolLM2-135M-Instruct")
    p.add_argument("--skill-id", default="hf_arithmetic_instruct")
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--train-steps", type=int, default=50)
    p.add_argument("--max-train-items", type=int, default=16)
    p.add_argument("--max-new", type=int, default=16)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--item-ids", nargs="+", required=True)
    p.add_argument("--scales", nargs="+", type=float, default=[100,300,1000,3000,10000])
    p.add_argument("--rules", nargs="+", default=["prefill_only","per_step"])
    p.add_argument("--out", required=True)
    args = p.parse_args(argv)
    cfg = ExperimentConfig(
        model_id=args.model_id, model_path=args.model_id, skill_id=args.skill_id,
        bus_layer=args.bus_layer, train_steps=args.train_steps, max_new=args.max_new,
        use_chat_template=True,
        seeds=SeedConfig(model_init_seed=args.seed, socket_init_seed=args.seed,
                         dataset_order_seed=args.seed, generation_seed=args.seed,
                         sham_seed=args.seed+1),
    )
    torch.manual_seed(args.seed)
    adapter = HFAdapter.from_pretrained(cfg.model_id, resolve_hf_model_path(args.model_id), bus_layer=cfg.bus_layer, seed=args.seed)
    adapter.set_chat_template(True); adapter.freeze(); wrapper = adapter.model
    skill = get_skill(cfg.skill_id)
    ds, _ = build_training_dataset(wrapper, adapter, skill, cfg.bus_layer, True, cfg.train_delta_scale, args.seed, args.max_train_items)
    torch.manual_seed(args.seed)
    sock = TorchSocket(adapter.d_model, cfg.rank)
    tr = train_socket(wrapper, sock, ds, steps=cfg.train_steps, lr=cfg.lr, seed=args.seed)
    all_items = ordered_items(list(skill.heldout_items), args.seed)
    items = [it for it in all_items if str(it["id"]) in set(args.item_ids)]
    assert len(items) == len(args.item_ids), (len(items), args.item_ids)
    fp = adapter.fingerprint()
    cfg_hash = hashlib.sha256(json.dumps(cfg.to_dict(), sort_keys=True).encode()).hexdigest()[:16]
    out = {"exploratory": True, "manifest": {"model_id": args.model_id, "skill_id": cfg.skill_id,
           "seeds": cfg.seeds.to_dict(), "train_steps": cfg.train_steps,
           "max_train_items": args.max_train_items, "max_new": args.max_new,
           "item_ids": [str(it["id"]) for it in items],
           "injection_rule": "swept", "train_result": {"host_mutated": tr.host_mutated,
           "host_grads_all_none": tr.host_grads_all_none, "socket_grad_nonzero": tr.socket_grad_nonzero,
           "loss": tr.loss}}, "trials": []}
    out["manifest_hash"] = manifest_hash(out["manifest"])
    t0 = time.perf_counter()
    base_records, base_acc, _ = evaluate_condition(adapter, skill, items, cfg, "base", None, fp, cfg_hash)
    out["base_accuracy"] = base_acc
    out["base_items"] = [r.to_dict() for r in base_records]
    for rule in args.rules:
        for scale in args.scales:
            cfg2 = ExperimentConfig(**{**cfg.__dict__, "injection_rule": rule, "inference_delta_scale": scale})
            recs, acc, stats = evaluate_condition(adapter, skill, items, cfg2, "organ", sock, fp, cfg_hash)
            item_rows = []
            for r in recs:
                b = next(x for x in base_records if x.item_id == r.item_id)
                item_rows.append({"item_id": r.item_id, "base_correct": b.grader_result,
                                  "organ_correct": r.grader_result,
                                  "changed": r.raw_completion != b.raw_completion,
                                  "raw": r.raw_completion[:100], "parsed": r.parsed_answer})
            trial = {"rule": rule, "scale": scale, "accuracy": acc, "lift": acc - base_acc,
                     "injections": stats["injections"], "items": item_rows}
            out["trials"].append(trial)
            print(rule, scale, acc, acc-base_acc, sum(x["changed"] for x in item_rows), flush=True)
    out["wall_time_s"] = time.perf_counter() - t0
    Path(args.out).write_text(json.dumps(out, indent=2))
    return 0

if __name__ == "__main__":
    raise SystemExit(main())
