#!/usr/bin/env python3
"""Simple P3 Replication Test for OrganForge."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, asdict
from typing import Any

import torch
import torch.nn as nn

sys.path.insert(0, '.')

from organforge.adapters.hf import HFAdapter
from organforge.skills.hf_instruct import get_hf_instruct_skill, arithmetic_instruct_skill, repeat_instruct_skill, completion_instruct_skill
from organforge.train.socket_train import TorchSocket, train_socket
from tools.run_organ_lift_v5 import build_training_dataset, evaluate_model


@dataclass
class Result:
    seed: int
    base_acc: float
    organ_acc: float
    lift: float


def train_socket_for_skill(
    wrapper: nn.Module,
    adapter: HFAdapter,
    skill: Any,
    bus_layer: int,
    train_steps: int = 30,
    lr: float = 0.01,
    rank: int = 8,
    delta_scale: float = 2.0,
    seed: int = 0,
) -> TorchSocket:
    dataset = build_training_dataset(wrapper, adapter, skill, bus_layer, True, delta_scale)
    socket = TorchSocket(d_model=adapter.d_model, rank=rank)
    train_socket(
        host=wrapper,
        socket=socket,
        dataset=dataset,
        steps=train_steps,
        lr=lr,
        seed=seed,
    )
    return socket


def make_organ_hook(socket: TorchSocket, inf_scale: float = 10.0):
    """Create organ hook that applies delta at bus layer (prefill only, once per generate call)."""
    call_count = [0]
    
    def organ_hook(module, input, output):
        call_count[0] += 1
        if call_count[0] > 1:
            return output
        
        if isinstance(output, tuple):
            hidden_states = output[0]
        else:
            hidden_states = output
        hidden_fp32 = hidden_states.to(torch.float32)
        core = hidden_fp32[:, -1, :]
        delta = socket(core.squeeze(0)) * inf_scale
        hidden_fp32[:, -1, :] += delta.unsqueeze(0)
        hidden_states[:, -1, :] = hidden_fp32[:, -1, :].to(hidden_states.dtype)
        if isinstance(output, tuple):
            return (hidden_states,) + output[1:]
        return hidden_states
    
    def reset():
        call_count[0] = 0
    
    return organ_hook, reset


def run_replication(
    adapter: HFAdapter,
    wrapper: nn.Module,
    skill: Any,
    bus_layer: int,
    seeds: list[int],
    max_new: int,
    train_steps: int,
    lr: float,
    rank: int,
) -> list[Result]:
    """Run replication across multiple seeds."""
    results = []
    
    for seed in seeds:
        print(f"\n  === Seed {seed} ===")
        
        # Train socket
        socket = train_socket_for_skill(wrapper, adapter, skill, bus_layer, train_steps, lr, rank, 2.0, seed)
        
        # Evaluate base
        base_results, base_acc = evaluate_model(adapter, skill, skill.heldout_items, max_new, seed, True)
        
        # Evaluate organ with optimized hook
        organ_hook, reset = make_organ_hook(socket, 10.0)
        if wrapper._layers is not None and len(wrapper._layers) > bus_layer:
            target = wrapper._layers[bus_layer]
            handle = target.register_forward_hook(organ_hook)
            
            try:
                organ_results, organ_acc = evaluate_model(adapter, skill, skill.heldout_items, max_new, seed, True)
            finally:
                handle.remove()
        else:
            organ_acc = 0.0
        
        lift = organ_acc - base_acc
        base_correct = sum(r.correct for r in base_results)
        organ_correct = sum(r.correct for r in organ_results) if organ_results else 0
        
        print(f"    Base: {base_acc:.2%} ({base_correct}/{len(skill.heldout_items)})")
        print(f"    Organ: {organ_acc:.2%} ({organ_correct}/{len(skill.heldout_items)})")
        print(f"    Lift: {lift:+.2%}")
        
        results.append(Result(
            seed=seed,
            base_acc=base_acc,
            organ_acc=organ_acc,
            lift=lift,
        ))
    
    return results


def run_second_skill(
    adapter: HFAdapter,
    wrapper: nn.Module,
    skill: Any,
    bus_layer: int,
    max_new: int,
    train_steps: int,
    lr: float,
    rank: int,
) -> Result:
    """Validate a second skill from a different task family."""
    print(f"\n  === Second Skill: {skill.id} ===")
    
    socket = train_socket_for_skill(wrapper, adapter, skill, bus_layer, train_steps, lr, rank, 2.0, 0)
    
    base_results, base_acc = evaluate_model(adapter, skill, skill.heldout_items, max_new, 0, True)
    
    organ_hook, reset = make_organ_hook(socket, 10.0)
    if wrapper._layers is not None and len(wrapper._layers) > bus_layer:
        target = wrapper._layers[bus_layer]
        handle = target.register_forward_hook(organ_hook)
        
        try:
            organ_results, organ_acc = evaluate_model(adapter, skill, skill.heldout_items, max_new, 0, True)
        finally:
            handle.remove()
    else:
        organ_acc = 0.0
    
    lift = organ_acc - base_acc
    base_correct = sum(r.correct for r in base_results)
    organ_correct = sum(r.correct for r in organ_results) if organ_results else 0
    
    print(f"    Base: {base_acc:.2%} ({base_correct}/{len(skill.heldout_items)})")
    print(f"    Organ: {organ_acc:.2%} ({organ_correct}/{len(skill.heldout_items)})")
    print(f"    Lift: {lift:+.2%}")
    
    return Result(
        seed=0,
        base_acc=base_acc,
        organ_acc=organ_acc,
        lift=lift,
    )


def main():
    parser = argparse.ArgumentParser(description="Simple P3 Replication Test")
    parser.add_argument("--model-path", required=True, help="Path to HF model")
    parser.add_argument("--model-id", default="test-model", help="Model ID")
    parser.add_argument("--bus-layer", type=int, default=28, help="Bus layer")
    parser.add_argument("--primary-skill", default="hf_arithmetic_instruct", help="Primary skill ID")
    parser.add_argument("--second-skill", default="hf_repeat_instruct", help="Second skill ID")
    parser.add_argument("--train-steps", type=int, default=30, help="Training steps")
    parser.add_argument("--lr", type=float, default=0.01, help="Learning rate")
    parser.add_argument("--rank", type=int, default=8, help="LoRA rank")
    parser.add_argument("--max-new", type=int, default=16, help="Max new tokens")
    parser.add_argument("--replication-seeds", nargs="+", type=int, default=[0, 1, 2], help="Seeds for replication")
    parser.add_argument("--output", help="Output JSON file")
    
    args = parser.parse_args()
    
    print(f"Loading model from {args.model_path}...")
    adapter = HFAdapter.from_pretrained(args.model_id, args.model_path, bus_layer=args.bus_layer, seed=0)
    adapter.freeze()
    adapter.set_chat_template(True)
    wrapper = adapter.model
    print(f"Model loaded: {adapter.n_params} params, d_model={adapter.d_model}, n_layers={adapter.n_layers}")
    
    primary_skill = get_hf_instruct_skill(args.primary_skill)
    if primary_skill is None:
        raise ValueError(f"Primary skill not found: {args.primary_skill}")
    
    second_skill = get_hf_instruct_skill(args.second_skill)
    if second_skill is None:
        raise ValueError(f"Second skill not found: {args.second_skill}")
    
    print(f"\nPrimary skill: {primary_skill.id} (domain: {primary_skill.domain})")
    print(f"Second skill: {second_skill.id} (domain: {second_skill.domain})")
    print(f"Replication seeds: {args.replication_seeds}")
    
    all_results = {}
    
    # 1. Replication
    print("\n" + "="*60)
    print("1. REPLICATION TEST")
    print("="*60)
    replication_results = run_replication(
        adapter, wrapper, primary_skill, args.bus_layer,
        args.replication_seeds, args.max_new, args.train_steps, args.lr, args.rank
    )
    all_results["replication"] = [asdict(r) for r in replication_results]
    
    lifts = [r.lift for r in replication_results]
    print(f"\n  Replication Summary:")
    print(f"    Mean lift: {sum(lifts)/len(lifts):.4f}")
    print(f"    Positive lifts: {sum(1 for l in lifts if l > 0)}/{len(lifts)}")
    
    # 2. Second Skill Validation
    print("\n" + "="*60)
    print("2. SECOND SKILL VALIDATION")
    print("="*60)
    second_skill_result = run_second_skill(
        adapter, wrapper, second_skill, args.bus_layer,
        args.max_new, args.train_steps, args.lr, args.rank
    )
    all_results["second_skill"] = asdict(second_skill_result)
    
    # Save results
    output = {
        "model_id": args.model_id,
        "model_path": args.model_path,
        "bus_layer": args.bus_layer,
        "primary_skill": args.primary_skill,
        "second_skill": args.second_skill,
        "train_steps": args.train_steps,
        "lr": args.lr,
        "rank": args.rank,
        "max_new": args.max_new,
        "replication_seeds": args.replication_seeds,
        "results": all_results,
    }
    
    if args.output:
        with open(args.output, "w") as f:
            json.dump(output, f, indent=2)
        print(f"\nResults saved to {args.output}")
    
    # Print summary
    print("\n" + "="*60)
    print("P3 SIMPLE SUMMARY")
    print("="*60)
    
    replication = all_results["replication"]
    mean_lift = sum(r["lift"] for r in replication) / len(replication)
    positive_lifts = sum(1 for r in replication if r["lift"] > 0)
    print(f"Replication: {positive_lifts}/{len(replication)} positive lifts, mean={mean_lift:+.4f}")
    
    second = all_results["second_skill"]
    print(f"Second skill ({second_skill.id}): lift={second['lift']:+.4f}")
    
    # Overall P3 gate
    p3_pass = (
        positive_lifts == len(replication) and  # All replications positive
        second["lift"] > 0  # Second skill positive lift
    )
    
    print(f"\nP3 GATE: {'PASS' if p3_pass else 'HOLD/FAIL'}")
    
    return 0 if p3_pass else 1


if __name__ == "__main__":
    sys.exit(main())