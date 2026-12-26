#!/usr/bin/env python3
"""Efficiency and portability sweep (TODO8 T6).

Dev-only rank and bus-layer sweeps, plus locked-recipe host portability across
SmolLM2-135M-Instruct, Qwen2.5-0.5B-Instruct and Qwen2.5-1.5B-Instruct. All
arms emit canonical sealed `run.db` receipts via `run_experiment`.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.experiments.runner import (
    ExperimentConfig,
    SeedConfig,
    resolve_hf_model_path,
    run_experiment,
)

HOSTS = {
    "SmolLM2-135M-Instruct": 28,
    "Qwen2.5-0.5B-Instruct": 18,
    "Qwen2.5-1.5B-Instruct": 21,
}


def bus_layer_from_config(model_id: str) -> tuple[int, dict]:
    cfg_path = Path(resolve_hf_model_path(model_id)) / "config.json"
    cfg = json.loads(cfg_path.read_text())
    n_layers = int(cfg["num_hidden_layers"])
    if "SmolLM2" in model_id:
        layer = n_layers - 2
    else:
        layer = round(n_layers * 0.75)
    return layer, {
        "num_hidden_layers": n_layers,
        "hidden_size": int(cfg["hidden_size"]),
        "vocab_size": int(cfg["vocab_size"]),
        "derived_bus_layer": layer,
        "locked_bus_layer": HOSTS.get(model_id),
    }


def _run(model_id, bus_layer, rank, eval_split, seed, output, max_eval_items=None):
    cfg = ExperimentConfig(
        model_id=model_id,
        model_path=model_id,
        skill_id="hf_public_agnews_instruct",
        bus_layer=bus_layer,
        train_steps=300,
        lr=0.02,
        rank=rank,
        seeds=SeedConfig(model_init_seed=seed, socket_init_seed=seed,
                         dataset_order_seed=seed, generation_seed=seed,
                         sham_seed=seed + 1),
        max_new=2,
        use_chat_template=True,
        inference_delta_scale=10.0,
        train_delta_scale=10.0,
        max_train_items=512,
        max_eval_items=max_eval_items,
        conditions=("controls",),
        purpose="exploratory",
        eval_split=eval_split,
        parse_completion_only=True,
        trainer="ce_e2e",
        device="cuda",
        b_init="fixed",
    )
    summary = run_experiment(cfg, output)["summary"]
    return {
        "model_id": model_id,
        "bus_layer": bus_layer,
        "rank": rank,
        "eval_split": eval_split,
        "seed": seed,
        "accuracy": summary["accuracy"],
        "lift": summary["lift"]["organ"],
        "mcnemar_p": summary["paired_stats"]["organ"]["mcnemar_exact_p"],
        "wall_time_s": summary["wall_time_s"],
        "invariants_ok": summary["invariants_ok"],
        "bundle": str(Path(output) / "run.db"),
    }


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--mode", choices=["dev_sweeps", "host_compare"], required=True)
    p.add_argument("--output", default="artifacts/todo8/t6_portability")
    args = p.parse_args(argv)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    results = []
    host_info = {}

    if args.mode == "dev_sweeps":
        for host in ("SmolLM2-135M-Instruct", "Qwen2.5-0.5B-Instruct"):
            layer, info = bus_layer_from_config(host)
            host_info[host] = info
            for rank in (2, 4, 8, 16):
                results.append(_run(
                    host, layer, rank, "heldout", 0,
                    out / f"rank_{host.replace('.', 'p')}_r{rank}",
                ))
                print(f"rank {host} r={rank}: lift={results[-1]['lift']:.4f}", flush=True)
            for candidate in (layer - 4, layer - 2, layer, layer + 1):
                if candidate <= 0:
                    continue
                results.append(_run(
                    host, candidate, 8, "heldout", 0,
                    out / f"layer_{host.replace('.', 'p')}_L{candidate}",
                ))
                print(f"layer {host} L={candidate}: lift={results[-1]['lift']:.4f}", flush=True)
    else:
        for host in HOSTS:
            layer, info = bus_layer_from_config(host)
            host_info[host] = info
            results.append(_run(
                host, layer, 8, "confirmation", 0,
                out / f"host_{host.replace('.', 'p')}",
            ))
            print(f"host {host}: organ={results[-1]['accuracy'].get('organ'):.4f}", flush=True)

    report = {
        "mode": args.mode, "host_info": host_info, "runs": results,
        "wall_time_s": time.time() - t0,
    }
    (out / f"{args.mode}.json").write_text(json.dumps(report, indent=2, sort_keys=True))
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
