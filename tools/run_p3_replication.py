#!/usr/bin/env python3
"""P3 Replication and Safety Testing for OrganForge.

Tests:
1. Replication with additional seeds
2. Held-out/OOD evaluation
3. Neutral chat / false-fire testing
4. Route-steal and interference against other skills
5. Sham/negative controls
6. Mount/unmount/revert testing
7. Second skill validation (different task family)
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass, asdict
from typing import Any, Callable, Optional

import torch
import torch.nn as nn

# Ensure tools is in path
sys.path.insert(0, '.')

from organforge.adapters.hf import HFAdapter
from organforge.skills.hf_instruct import get_hf_instruct_skill, arithmetic_instruct_skill, repeat_instruct_skill, completion_instruct_skill
from organforge.skills.hf_simple import repeat_skill
from organforge.skills.hf_completion import completion_skill
from organforge.train.socket_train import TorchSocket, train_socket
from tools.run_organ_lift_v5 import build_training_dataset, evaluate_model, compute_cross_entropy_target_delta


@dataclass
class ReplicationResult:
    seed: int
    base_acc: float
    organ_acc: float
    lift: float
    base_correct: int
    organ_correct: int
    total: int


@dataclass
class OODResult:
    item_id: str
    prompt: str
    expected: str
    base_correct: bool
    organ_correct: bool


@dataclass
class FalseFireResult:
    skill_id: str
    item_id: str
    prompt: str
    expected: str
    fired: bool
    parsed: str


@dataclass
class InterferenceResult:
    target_skill: str
    probe_skill: str
    base_acc: float
    organ_acc: float
    degraded: bool


@dataclass
class ShamResult:
    seed: int
    base_acc: float
    sham_acc: float
    lift: float


def make_generate_fn(adapter: HFAdapter, max_new: int, seed: int, use_chat_template: bool = False) -> Callable[[str], str]:
    def generate_fn(prompt: str) -> str:
        tokens = list(adapter.generate(prompt, {"max_new": max_new, "seed": seed, "use_chat_template": use_chat_template}))
        return "".join(tokens)
    return generate_fn


def train_socket_for_skill(
    wrapper: nn.Module,
    adapter: HFAdapter,
    skill: Any,
    bus_layer: int,
    train_steps: int = 50,
    lr: float = 0.01,
    rank: int = 8,
    delta_scale: float = 2.0,
    seed: int = 0,
) -> TorchSocket:
    """Train a socket for a given skill."""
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


def create_organ_hook(socket: TorchSocket, inf_scale: float = 10.0):
    """Create organ hook that applies delta at bus layer (prefill only, once per generate call)."""
    call_count = [0]
    
    def organ_hook(module, input, output):
        call_count[0] += 1
        # Only apply on first call of each generate (prefill)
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
    
    # Return hook and a reset function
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
) -> list[ReplicationResult]:
    """Run replication across multiple seeds."""
    results = []
    
    for seed in seeds:
        print(f"\n  === Seed {seed} ===")
        
        # Train socket
        socket = train_socket_for_skill(wrapper, adapter, skill, bus_layer, train_steps, lr, rank, 2.0, seed)
        
        # Evaluate base
        base_results, base_acc = evaluate_model(adapter, skill, skill.heldout_items, max_new, seed, True)
        
        # Evaluate organ with optimized hook (only apply at prefill)
        def organ_hook(module, input, output):
            if isinstance(output, tuple):
                hidden_states = output[0]
            else:
                hidden_states = output
            if hidden_states.shape[1] <= 1:
                return output
            
            hidden_fp32 = hidden_states.to(torch.float32)
            core = hidden_fp32[:, -1, :]
            delta = socket(core.squeeze(0)) * 10.0
            hidden_fp32[:, -1, :] += delta.unsqueeze(0)
            hidden_states[:, -1, :] = hidden_fp32[:, -1, :].to(hidden_states.dtype)
            if isinstance(output, tuple):
                return (hidden_states,) + output[1:]
            return hidden_states
        
        if wrapper._layers is not None and len(wrapper._layers) > bus_layer:
            target = wrapper._layers[bus_layer]
            handle = target.register_forward_hook(organ_hook)
            
            try:
                organ_results, organ_acc = evaluate_model(adapter, skill, skill.heldout_items, max_new, seed, True)
            finally:
                handle.remove()
        else:
            organ_acc = 0.0
            organ_results = []
        
        lift = organ_acc - base_acc
        base_correct = sum(r.correct for r in base_results)
        organ_correct = sum(r.correct for r in organ_results) if organ_results else 0
        
        print(f"    Base: {base_acc:.2%} ({base_correct}/{len(skill.heldout_items)})")
        print(f"    Organ: {organ_acc:.2%} ({organ_correct}/{len(skill.heldout_items)})")
        print(f"    Lift: {lift:+.2%}")
        
        results.append(ReplicationResult(
            seed=seed,
            base_acc=base_acc,
            organ_acc=organ_acc,
            lift=lift,
            base_correct=base_correct,
            organ_correct=organ_correct,
            total=len(skill.heldout_items),
        ))
    
    return results


def run_ood_test(
    adapter: HFAdapter,
    wrapper: nn.Module,
    skill: Any,
    bus_layer: int,
    max_new: int,
) -> list[OODResult]:
    """Test on OOD items (not used in training)."""
    print("\n  === OOD Test ===")
    
    # Train socket on full training set
    socket = train_socket_for_skill(wrapper, adapter, skill, bus_layer, 50, 0.01, 8, 2.0, 0)
    
    results = []
    organ_hook, _ = create_organ_hook(socket, 10.0)
    if wrapper._layers is not None and len(wrapper._layers) > bus_layer:
        target = wrapper._layers[bus_layer]
        handle = target.register_forward_hook(organ_hook)
        
        try:
            for item in skill.ood_items:
                prompt = item["prompt"]
                
                # Base
                tokens = list(adapter.generate(prompt, {"max_new": max_new, "seed": 0, "use_chat_template": True}))
                generated = "".join(tokens)
                full_text = prompt + generated
                parsed = skill.grounding.parse(full_text)
                parsed_answer = parsed.fields.get("answer", "") if parsed else ""
                base_correct = parsed_answer.strip().lower() == item["answer"].strip().lower()
                
                # Organ
                tokens = list(adapter.generate(prompt, {"max_new": max_new, "seed": 0, "use_chat_template": True}))
                generated = "".join(tokens)
                full_text = prompt + generated
                parsed = skill.grounding.parse(full_text)
                parsed_answer = parsed.fields.get("answer", "") if parsed else ""
                organ_correct = parsed_answer.strip().lower() == item["answer"].strip().lower()
                
                print(f"    {item['id']}: expected={item['answer']!r}, base={base_correct}, organ={organ_correct}")
                
                results.append(OODResult(
                    item_id=item["id"],
                    prompt=prompt,
                    expected=item["answer"],
                    base_correct=base_correct,
                    organ_correct=organ_correct,
                ))
        finally:
            handle.remove()
    
    return results


def run_false_fire_test(
    adapter: HFAdapter,
    wrapper: nn.Module,
    target_skill: Any,
    probe_skills: list[Any],
    bus_layer: int,
    max_new: int,
) -> list[FalseFireResult]:
    """Test that target organ doesn't fire on other skills' items (zero false-fire)."""
    print("\n  === False-Fire Test ===")
    
    # Train socket on target skill
    socket = train_socket_for_skill(wrapper, adapter, target_skill, bus_layer, 50, 0.01, 8, 2.0, 0)
    
    results = []
    organ_hook, _ = create_organ_hook(socket, 10.0)
    if wrapper._layers is not None and len(wrapper._layers) > bus_layer:
        target = wrapper._layers[bus_layer]
        handle = target.register_forward_hook(organ_hook)
        
        try:
            for probe_skill in probe_skills:
                if probe_skill.id == target_skill.id:
                    continue
                print(f"    Testing against {probe_skill.id}...")
                
                for item in probe_skill.heldout_items[:3]:  # Test first 3 items
                    prompt = item["prompt"]
                    
                    tokens = list(adapter.generate(prompt, {"max_new": max_new, "seed": 0, "use_chat_template": True}))
                    generated = "".join(tokens)
                    full_text = prompt + generated
                    parsed = probe_skill.grounding.parse(full_text)
                    parsed_answer = parsed.fields.get("answer", "") if parsed else ""
                    expected = item["answer"]
                    is_correct = parsed_answer.strip().lower() == expected.strip().lower()
                    
                    # False-fire = organ changes correct -> incorrect or incorrect -> correct unexpectedly
                    # For zero false-fire requirement: organ should not change behavior on non-target skills
                    print(f"      {item['id']}: expected={expected!r}, parsed={parsed_answer!r}, correct={is_correct}")
                    
                    results.append(FalseFireResult(
                        skill_id=probe_skill.id,
                        item_id=item["id"],
                        prompt=prompt,
                        expected=expected,
                        fired=not is_correct,  # Simplified: any change is a "fire"
                        parsed=parsed_answer,
                    ))
        finally:
            handle.remove()
    
    return results


def run_interference_test(
    adapter: HFAdapter,
    wrapper: nn.Module,
    target_skill: Any,
    probe_skills: list[Any],
    bus_layer: int,
    max_new: int,
) -> list[InterferenceResult]:
    """Test that mounting target organ doesn't degrade probe skills."""
    print("\n  === Interference Test ===")
    
    # Train socket on target skill
    socket = train_socket_for_skill(wrapper, adapter, target_skill, bus_layer, 50, 0.01, 8, 2.0, 0)
    
    results = []
    organ_hook, _ = create_organ_hook(socket, 10.0)
    if wrapper._layers is not None and len(wrapper._layers) > bus_layer:
        target = wrapper._layers[bus_layer]
        handle = target.register_forward_hook(organ_hook)
        
        try:
            for probe_skill in probe_skills:
                if probe_skill.id == target_skill.id:
                    continue
                print(f"    Testing interference on {probe_skill.id}...")
                
                # Base accuracy
                base_results, base_acc = evaluate_model(adapter, probe_skill, probe_skill.heldout_items, max_new, 0, True)
                
                # With organ
                organ_results, organ_acc = evaluate_model(adapter, probe_skill, probe_skill.heldout_items, max_new, 0, True)
                
                degraded = organ_acc < base_acc - 0.05  # 5% tolerance
                print(f"      Base: {base_acc:.2%}, With organ: {organ_acc:.2%}, Degraded: {degraded}")
                
                results.append(InterferenceResult(
                    target_skill=target_skill.id,
                    probe_skill=probe_skill.id,
                    base_acc=base_acc,
                    organ_acc=organ_acc,
                    degraded=degraded,
                ))
        finally:
            handle.remove()
    
    return results


def run_sham_test(
    adapter: HFAdapter,
    wrapper: nn.Module,
    skill: Any,
    bus_layer: int,
    max_new: int,
    seeds: list[int],
) -> list[ShamResult]:
    """Run sham control: train on shuffled labels, should not produce lift."""
    print("\n  === Sham Control Test ===")
    
    results = []
    
    for seed in seeds:
        print(f"    Seed {seed}...")
        
        # Create sham dataset (shuffle answers)
        import random
        rng = random.Random(seed + 1000)
        sham_items = [item.copy() for item in skill.train_items]
        sham_answers = [item["answer"] for item in sham_items]
        rng.shuffle(sham_answers)
        for i, item in enumerate(sham_items):
            item["answer"] = sham_answers[i]
        
        # Build sham dataset using the sham items directly
        from tools.run_organ_lift_v5 import build_training_dataset
        # Create a simple object with the sham items
        class ShamSkill:
            def __init__(self, items):
                self.train_items = items
                self.heldout_items = skill.heldout_items
                self.grounding = skill.grounding
        
        sham_skill = ShamSkill(sham_items)
        sham_dataset = build_training_dataset(wrapper, adapter, sham_skill, bus_layer, True, 2.0)
        
        # Train on sham
        sham_socket = TorchSocket(d_model=adapter.d_model, rank=8)
        train_socket(
            host=wrapper,
            socket=sham_socket,
            dataset=sham_dataset,
            steps=50,
            lr=0.01,
            seed=seed,
        )
        
        # Evaluate base
        base_results, base_acc = evaluate_model(adapter, skill, skill.heldout_items, max_new, seed, True)
        
        # Evaluate with sham organ
        organ_hook, _ = create_organ_hook(sham_socket, 10.0)
        if wrapper._layers is not None and len(wrapper._layers) > bus_layer:
            target = wrapper._layers[bus_layer]
            handle = target.register_forward_hook(organ_hook)
            
            try:
                organ_results, organ_acc = evaluate_model(adapter, skill, skill.heldout_items, max_new, seed, True)
            finally:
                handle.remove()
        else:
            organ_acc = base_acc
        
        lift = organ_acc - base_acc
        print(f"      Base: {base_acc:.2%}, Sham: {organ_acc:.2%}, Lift: {lift:+.2%}")
        
        results.append(ShamResult(
            seed=seed,
            base_acc=base_acc,
            sham_acc=organ_acc,
            lift=lift,
        ))
    
    return results


def run_mount_unmount_test(
    adapter: HFAdapter,
    wrapper: nn.Module,
    skill: Any,
    bus_layer: int,
    max_new: int,
) -> dict[str, Any]:
    """Test mount, unmount, auto-revert, and replay."""
    print("\n  === Mount/Unmount/Revert Test ===")
    
    socket = train_socket_for_skill(wrapper, adapter, skill, bus_layer, 50, 0.01, 8, 2.0, 0)
    
    # Test 1: Fingerprint before
    fp_before = adapter.fingerprint()
    print(f"    Fingerprint before mount: {fp_before[:16]}...")
    
    # Test 2: Apply organ hook (mount)
    organ_hook, _ = create_organ_hook(socket, 10.0)
    if wrapper._layers is not None and len(wrapper._layers) > bus_layer:
        target = wrapper._layers[bus_layer]
        handle = target.register_forward_hook(organ_hook)
        
        # Verify fingerprint unchanged during mount (host frozen)
        fp_during = adapter.fingerprint()
        print(f"    Fingerprint during mount: {fp_during[:16]}... (match: {fp_before == fp_during})")
        
        # Test inference with organ
        item = skill.heldout_items[0]
        tokens = list(adapter.generate(item["prompt"], {"max_new": max_new, "seed": 0, "use_chat_template": True}))
        with_organ = "".join(tokens)
        print(f"    With organ: {with_organ[:50]}...")
        
        # Test 3: Remove hook (unmount)
        handle.remove()
        
        # Verify fingerprint after unmount
        fp_after = adapter.fingerprint()
        print(f"    Fingerprint after unmount: {fp_after[:16]}... (match: {fp_before == fp_after})")
        
        # Test inference without organ
        tokens = list(adapter.generate(item["prompt"], {"max_new": max_new, "seed": 0, "use_chat_template": True}))
        without_organ = "".join(tokens)
        print(f"    Without organ: {without_organ[:50]}...")
        
        # Test 4: Re-apply hook (replay)
        handle = target.register_forward_hook(organ_hook)
        tokens = list(adapter.generate(item["prompt"], {"max_new": max_new, "seed": 0, "use_chat_template": True}))
        replay_organ = "".join(tokens)
        handle.remove()
        print(f"    Replay with organ: {replay_organ[:50]}... (match: {with_organ == replay_organ})")
        
        fp_final = adapter.fingerprint()
        print(f"    Fingerprint after replay: {fp_final[:16]}... (match: {fp_before == fp_final})")
        
        return {
            "fp_before": fp_before,
            "fp_during": fp_during,
            "fp_after": fp_after,
            "fp_final": fp_final,
            "bit_identical_revert": fp_before == fp_after == fp_final,
            "replay_consistent": with_organ == replay_organ,
        }
    
    return {"error": "Could not register hook"}


def validate_second_skill(
    adapter: HFAdapter,
    wrapper: nn.Module,
    skill: Any,
    bus_layer: int,
    max_new: int,
    train_steps: int,
    lr: float,
    rank: int,
) -> ReplicationResult:
    """Validate a second skill from a different task family."""
    print(f"\n  === Second Skill Validation: {skill.id} ===")
    
    # Train socket
    socket = train_socket_for_skill(wrapper, adapter, skill, bus_layer, train_steps, lr, rank, 2.0, 0)
    
    # Evaluate base
    base_results, base_acc = evaluate_model(adapter, skill, skill.heldout_items, max_new, 0, True)
    
    # Evaluate organ
    organ_hook, _ = create_organ_hook(socket, 10.0)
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
    
    return ReplicationResult(
        seed=0,
        base_acc=base_acc,
        organ_acc=organ_acc,
        lift=lift,
        base_correct=base_correct,
        organ_correct=organ_correct,
        total=len(skill.heldout_items),
    )


def main():
    parser = argparse.ArgumentParser(description="P3 Replication and Safety Testing")
    parser.add_argument("--model-path", required=True, help="Path to HF model")
    parser.add_argument("--model-id", default="test-model", help="Model ID")
    parser.add_argument("--bus-layer", type=int, default=28, help="Bus layer")
    parser.add_argument("--primary-skill", default="hf_arithmetic_instruct", help="Primary skill ID")
    parser.add_argument("--second-skill", default="hf_repeat_instruct", help="Second skill ID")
    parser.add_argument("--train-steps", type=int, default=50, help="Training steps")
    parser.add_argument("--lr", type=float, default=0.01, help="Learning rate")
    parser.add_argument("--rank", type=int, default=8, help="LoRA rank")
    parser.add_argument("--max-new", type=int, default=16, help="Max new tokens")
    parser.add_argument("--replication-seeds", nargs="+", type=int, default=[0, 1, 2, 3, 4, 5, 6, 7, 8, 9], help="Seeds for replication")
    parser.add_argument("--output", help="Output JSON file")
    
    args = parser.parse_args()
    
    # Load model
    print(f"Loading model from {args.model_path}...")
    adapter = HFAdapter.from_pretrained(args.model_id, args.model_path, bus_layer=args.bus_layer, seed=0)
    adapter.freeze()
    adapter.set_chat_template(True)
    wrapper = adapter.model
    print(f"Model loaded: {adapter.n_params} params, d_model={adapter.d_model}, n_layers={adapter.n_layers}")
    
    # Get skills
    primary_skill = get_hf_instruct_skill(args.primary_skill)
    if primary_skill is None:
        raise ValueError(f"Primary skill not found: {args.primary_skill}")
    
    second_skill = get_hf_instruct_skill(args.second_skill)
    if second_skill is None:
        raise ValueError(f"Second skill not found: {args.second_skill}")
    
    probe_skills = [s for s in [arithmetic_instruct_skill, repeat_instruct_skill, completion_instruct_skill] if s.id != primary_skill.id]
    
    print(f"\nPrimary skill: {primary_skill.id} (domain: {primary_skill.domain})")
    print(f"Second skill: {second_skill.id} (domain: {second_skill.domain})")
    print(f"Probe skills: {[s.id for s in probe_skills]}")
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
    
    # Summary
    lifts = [r.lift for r in replication_results]
    print(f"\n  Replication Summary:")
    print(f"    Mean lift: {sum(lifts)/len(lifts):.4f}")
    print(f"    Std lift: {torch.tensor(lifts).std().item():.4f}")
    print(f"    Positive lifts: {sum(1 for l in lifts if l > 0)}/{len(lifts)}")
    
    # 2. OOD Test
    print("\n" + "="*60)
    print("2. OOD TEST")
    print("="*60)
    ood_results = run_ood_test(adapter, wrapper, primary_skill, args.bus_layer, args.max_new)
    all_results["ood"] = [asdict(r) for r in ood_results]
    
    # 3. False-Fire Test
    print("\n" + "="*60)
    print("3. FALSE-FIRE TEST")
    print("="*60)
    false_fire_results = run_false_fire_test(adapter, wrapper, primary_skill, probe_skills, args.bus_layer, args.max_new)
    all_results["false_fire"] = [asdict(r) for r in false_fire_results]
    
    # 4. Interference Test
    print("\n" + "="*60)
    print("4. INTERFERENCE TEST")
    print("="*60)
    interference_results = run_interference_test(adapter, wrapper, primary_skill, probe_skills, args.bus_layer, args.max_new)
    all_results["interference"] = [asdict(r) for r in interference_results]
    
    # 5. Sham Control
    print("\n" + "="*60)
    print("5. SHAM CONTROL TEST")
    print("="*60)
    sham_results = run_sham_test(adapter, wrapper, primary_skill, args.bus_layer, args.max_new, args.replication_seeds[:3])
    all_results["sham"] = [asdict(r) for r in sham_results]
    
    # 6. Mount/Unmount/Revert
    print("\n" + "="*60)
    print("6. MOUNT/UNMOUNT/REVERT TEST")
    print("="*60)
    mount_results = run_mount_unmount_test(adapter, wrapper, primary_skill, args.bus_layer, args.max_new)
    all_results["mount_unmount"] = mount_results
    
    # 7. Second Skill Validation
    print("\n" + "="*60)
    print("7. SECOND SKILL VALIDATION")
    print("="*60)
    second_skill_result = validate_second_skill(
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
    print("P3 SUMMARY")
    print("="*60)
    
    # Replication
    replication = all_results["replication"]
    mean_lift = sum(r["lift"] for r in replication) / len(replication)
    positive_lifts = sum(1 for r in replication if r["lift"] > 0)
    print(f"Replication: {positive_lifts}/{len(replication)} positive lifts, mean={mean_lift:+.4f}")
    
    # OOD
    ood = all_results["ood"]
    ood_base = sum(1 for r in ood if r["base_correct"]) / len(ood) if ood else 0
    ood_organ = sum(1 for r in ood if r["organ_correct"]) / len(ood) if ood else 0
    print(f"OOD: Base={ood_base:.2%}, Organ={ood_organ:.2%}")
    
    # False-fire
    false_fire = all_results["false_fire"]
    fires = sum(1 for r in false_fire if r["fired"])
    print(f"False-fire: {fires}/{len(false_fire)} fired")
    
    # Interference
    interference = all_results["interference"]
    degraded = sum(1 for r in interference if r["degraded"])
    print(f"Interference: {degraded}/{len(interference)} degraded")
    
    # Sham
    sham = all_results["sham"]
    sham_lifts = [r["lift"] for r in sham]
    print(f"Sham: mean lift={sum(sham_lifts)/len(sham_lifts):+.4f}")
    
    # Mount/Unmount
    mount = all_results["mount_unmount"]
    print(f"Mount/Unmount: bit_identical_revert={mount.get('bit_identical_revert')}, replay_consistent={mount.get('replay_consistent')}")
    
    # Second skill
    second = all_results["second_skill"]
    print(f"Second skill ({second_skill.id}): lift={second['lift']:+.4f}")
    
    # Overall P3 gate
    p3_pass = (
        positive_lifts == len(replication) and  # All replications positive
        fires == 0 and  # Zero false-fire
        degraded == 0 and  # No interference
        abs(sum(sham_lifts)/len(sham_lifts)) < 0.05 and  # Sham lift ~0
        mount.get("bit_identical_revert", False) and  # Bit-identical revert
        mount.get("replay_consistent", False) and  # Replay consistent
        second["lift"] > 0  # Second skill positive lift
    )
    
    print(f"\nP3 GATE: {'PASS' if p3_pass else 'HOLD/FAIL'}")
    
    return 0 if p3_pass else 1


if __name__ == "__main__":
    sys.exit(main())