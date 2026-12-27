#!/usr/bin/env python3
"""Canonical real-model experiment runner CLI (TODO4 F3)."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import torch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.experiments.runner import (
    ExperimentConfig,
    SeedConfig,
    resolve_hf_model_path,
    run_experiment,
)


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="Canonical OrganForge experiment runner")
    p.add_argument("--model-id", required=True)
    p.add_argument("--model-path", default="")
    p.add_argument("--skill-id", required=True)
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--train-steps", type=int, default=10)
    p.add_argument("--lr", type=float, default=0.01)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--max-new", type=int, default=32)
    p.add_argument("--max-train-items", type=int)
    p.add_argument("--max-eval-items", type=int)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--injection-rule", choices=["prefill_only", "per_step"], default="prefill_only")
    p.add_argument("--inference-delta-scale", type=float, default=10.0)
    p.add_argument("--train-delta-scale", type=float, default=2.0)
    p.add_argument(
        "--conditions", nargs="+", default=["controls"],
        help="conditions or presets: controls (base organ sham null), "
             "full (controls + prompt_only + matched_lora)",
    )
    p.add_argument("--purpose", default="exploratory")
    p.add_argument("--effect-floor", type=float, default=0.0)
    p.add_argument("--mcnemar-alpha", type=float)
    p.add_argument("--trainer", choices=["batched", "item", "ce_e2e"], default="batched")
    p.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    p.add_argument("--b-init", choices=["random", "fixed", "orthonormal"], default="random")
    p.add_argument("--answer-final-weight", type=float, default=1.0)
    p.add_argument("--prereg-path")
    p.add_argument(
        "--replicate-from",
        help="reuse deterministic non-sham conditions from a verified seed-0 "
             "receipt (requires b_init=fixed and identical item hashes)",
    )
    p.add_argument("--use-chat-template", action="store_true")
    p.add_argument(
        "--eval-split",
        choices=[
            "heldout", "ood", "confirmation", "fresh_ood",
            "full_test", "full_validation",
        ],
        default="heldout",
    )
    p.add_argument(
        "--target-mode",
        choices=["prefill", "multi_position", "answer_sequence"],
        default="prefill",
    )
    p.add_argument("--train-filter", choices=["all", "base_wrong"], default="all")
    p.add_argument("--gate-margin", type=float)
    p.add_argument("--right-zero-weight", type=float, default=0.0)
    p.add_argument("--error-probe-path")
    p.add_argument("--error-probe-threshold", type=float)
    p.add_argument("--parse-completion-only", action="store_true")
    p.add_argument("--output", required=True)
    p.add_argument("--socket-out", default=None)
    args = p.parse_args(argv)
    model_path = args.model_path or resolve_hf_model_path(args.model_id)
    device = (
        "cuda" if args.device == "auto" and torch.cuda.is_available()
        else "cpu" if args.device == "auto" else args.device
    )
    cfg = ExperimentConfig(
        model_id=args.model_id,
        model_path=model_path,
        skill_id=args.skill_id,
        bus_layer=args.bus_layer,
        train_steps=args.train_steps,
        lr=args.lr,
        rank=args.rank,
        seeds=SeedConfig(
            model_init_seed=args.seed,
            socket_init_seed=args.seed,
            dataset_order_seed=args.seed,
            generation_seed=args.seed,
            sham_seed=args.seed + 1,
        ),
        max_new=args.max_new,
        use_chat_template=args.use_chat_template,
        eval_split=args.eval_split,
        target_mode=args.target_mode,
        parse_completion_only=args.parse_completion_only,
        injection_rule=args.injection_rule,
        inference_delta_scale=args.inference_delta_scale,
        train_delta_scale=args.train_delta_scale,
        max_train_items=args.max_train_items,
        max_eval_items=args.max_eval_items,
        conditions=tuple(args.conditions),
        purpose=args.purpose,
        effect_floor=args.effect_floor,
        mcnemar_alpha=args.mcnemar_alpha,
        trainer=args.trainer,
        train_filter=args.train_filter,
        gate_margin=args.gate_margin,
        right_zero_weight=args.right_zero_weight,
        error_probe_path=args.error_probe_path,
        error_probe_threshold=args.error_probe_threshold,
        device=device,
        b_init=args.b_init,
        prereg_path=args.prereg_path,
        replicate_from=args.replicate_from,
        answer_final_weight=args.answer_final_weight,
    )
    result = run_experiment(cfg, args.output, socket_out=args.socket_out)
    print(json.dumps(result["summary"], indent=2, sort_keys=True))
    return 0 if result["summary"]["invariants_ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
