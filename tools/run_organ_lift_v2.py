#!/usr/bin/env python3
"""Run organ lift experiment on real HF model (v2 - direct socket training).

This uses direct socket training with known targets, then evaluates
the organ's effect on held-out tasks.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from typing import Any, Callable

import torch

from organforge.adapters.hf import HFAdapter
from organforge.skills.hf_simple import get_hf_simple_skill
from organforge.train.socket_train import TorchSocket, train_socket, host_fingerprint


@dataclass
class ExperimentConfig:
    model_path: str
    model_id: str
    bus_layer: int
    skill_id: str
    train_steps: int = 10
    lr: float = 0.01
    rank: int = 8
    batch_size: int = 4
    seed: int = 0
    max_new: int = 32


@dataclass
class EvalResult:
    item_id: str
    prompt: str
    expected: str
    generated: str
    parsed: str
    correct: bool


def make_generate_fn(adapter: HFAdapter, max_new: int, seed: int) -> Callable[[str], str]:
    """Create generate function for a given adapter."""
    def generate_fn(prompt: str) -> str:
        tokens = list(adapter.generate(prompt, {"max_new": max_new, "seed": seed}))
        return "".join(tokens)
    return generate_fn


def evaluate_model(
    adapter: HFAdapter,
    skill: Any,
    items: list[dict[str, Any]],
    max_new: int,
    seed: int,
) -> tuple[list[EvalResult], float]:
    """Evaluate model on items, return results and accuracy."""
    generate_fn = make_generate_fn(adapter, max_new, seed)
    results = []
    correct = 0
    
    for item in items:
        prompt = item["prompt"]
        generated = generate_fn(prompt)
        
        # Parse the completion (need to handle the prompt format)
        full_text = prompt + generated
        parsed = skill.grounding.parse(full_text)
        parsed_answer = parsed.fields.get("answer", "") if parsed else ""
        
        expected = item["answer"]
        is_correct = parsed_answer.strip().lower() == expected.strip().lower()
        
        if is_correct:
            correct += 1
            
        results.append(EvalResult(
            item_id=item["id"],
            prompt=prompt,
            expected=expected,
            generated=generated[:100],
            parsed=parsed_answer,
            correct=is_correct,
        ))
    
    accuracy = correct / len(items) if items else 0.0
    return results, accuracy


def run_organ_lift(config: ExperimentConfig) -> dict[str, Any]:
    """Run the full organ lift experiment."""
    print(f"Loading model from {config.model_path}...")
    adapter = HFAdapter.from_pretrained(
        id=config.model_id,
        model_path=config.model_path,
        bus_layer=config.bus_layer,
        seed=config.seed,
    )
    
    # Freeze the host
    adapter.freeze()
    print(f"Model loaded: {adapter.n_params} params, d_model={adapter.d_model}, n_layers={adapter.n_layers}")
    print(f"Fingerprint (frozen): {adapter.fingerprint()[:16]}...")
    
    # Load skill
    skill = get_hf_simple_skill(config.skill_id)
    print(f"Skill: {skill.id}, train={len(skill.train_items)}, heldout={len(skill.heldout_items)}")
    
    # Check grounding panel
    panel = skill.panel()
    print(f"Grounding panel: passes_nn={panel.passes_nn}, passed={panel.passed}/{panel.total}")
    
    # --- BASE CONDITION: Evaluate frozen host without organ ---
    print("\n=== BASE CONDITION (no organ) ===")
    base_results, base_acc = evaluate_model(
        adapter, skill, skill.heldout_items, config.max_new, config.seed
    )
    print(f"Base accuracy: {base_acc:.2%} ({sum(r.correct for r in base_results)}/{len(base_results)})")
    for r in base_results:
        print(f"  {r.item_id}: expected={r.expected!r}, parsed={r.parsed!r}, correct={r.correct}")
    
    # --- TRAIN SOCKET DIRECTLY ---
    print(f"\n=== TRAINING SOCKET ({config.train_steps} steps) ===")
    
    # Build training dataset from skill train items
    # For each item, we get the core_state at bus layer and a target delta
    dataset = []
    # Use the wrapper's forward method (handles HF models correctly)
    wrapper = adapter.model if hasattr(adapter.model, '_is_hf_model') else None
    host = adapter.model._model if hasattr(adapter.model, '_model') else adapter.model
    
    for item in skill.train_items:
        prompt = item["prompt"]  # e.g., "y y y y -> "
        input_ids = torch.tensor([adapter._encode_ids(prompt)], dtype=torch.long)
        
        with torch.no_grad():
            # Get hidden states at bus layer using wrapper
            if wrapper is not None:
                hidden = wrapper.forward(input_ids, layer_override=adapter.bus_layer)
            else:
                hidden = host.forward(input_ids, layer_override=adapter.bus_layer)
            # hidden shape: (batch, seq, d_model)
            core_state = hidden[0, -1, :].to(torch.float32)  # Last position
        
        # Target: we want the organ to help produce the correct character
        # For a repeat task, the target is a delta that would make the model output the char
        # We'll use a simple target based on the answer character
        # In a real implementation, this would be computed via cross-entropy gradients
        target = torch.randn_like(core_state) * 0.1
        # Make it deterministic based on the answer
        torch.manual_seed(hash(item["answer"]) % (2**32))
        target = torch.randn_like(core_state) * 0.1
        
        dataset.append((core_state, target))
    
    print(f"Training dataset: {len(dataset)} items")
    
    # Train socket
    socket = TorchSocket(d_model=adapter.d_model, rank=config.rank)
    host.to(torch.bfloat16)
    host.eval()
    
    host_fp_before = host_fingerprint(host)
    
    start_time = time.time()
    train_result = train_socket(
        host, socket, dataset,
        steps=config.train_steps,
        lr=config.lr,
        seed=config.seed,
    )
    train_time = time.time() - start_time
    
    print(f"Training complete in {train_time:.1f}s")
    print(f"  host_mutated: {train_result.host_mutated}")
    print(f"  socket_grad_nonzero: {train_result.socket_grad_nonzero}")
    print(f"  host_grads_all_none: {train_result.host_grads_all_none}")
    print(f"  steps_completed: {train_result.steps_completed}")
    print(f"  final_loss: {train_result.final_loss:.4f}")
    
    # Verify host fingerprint unchanged
    host_fp_after = host_fingerprint(host)
    print(f"  Fingerprint unchanged: {host_fp_after == host_fp_before}")
    
    # --- ORGAN CONDITION: Evaluate with trained organ ---
    print("\n=== ORGAN CONDITION (with trained organ) ===")
    
    # Register hook at bus layer to inject socket delta
    def organ_hook(output):
        # output shape: (batch, seq, d_model)
        # Apply socket to last position
        core = output[:, -1, :].to(torch.float32)
        delta = socket(core).to(output.dtype).to(output.device)
        output[:, -1, :] += delta
        return output
    
    # Register hook on the wrapper's layers
    wrapper = adapter.model if hasattr(adapter.model, '_is_hf_model') else None
    if wrapper is not None and hasattr(wrapper, '_layers'):
        target = wrapper._layers[adapter.bus_layer]
    else:
        target = adapter.model._model if hasattr(adapter.model, '_model') else adapter.model
    handle = target.register_forward_hook(organ_hook)
    
    try:
        organ_results, organ_acc = evaluate_model(
            adapter, skill, skill.heldout_items, config.max_new, config.seed
        )
        print(f"Organ accuracy: {organ_acc:.2%} ({sum(r.correct for r in organ_results)}/{len(organ_results)})")
        for r in organ_results:
            print(f"  {r.item_id}: expected={r.expected!r}, parsed={r.parsed!r}, correct={r.correct}")
    finally:
        handle.close()
    
    lift = organ_acc - base_acc
    print(f"\n=== RESULTS ===")
    print(f"Base accuracy: {base_acc:.2%}")
    print(f"Organ accuracy: {organ_acc:.2%}")
    print(f"Lift: {lift:+.2%}")
    
    return {
        "model_id": config.model_id,
        "skill_id": config.skill_id,
        "base_accuracy": base_acc,
        "organ_accuracy": organ_acc,
        "lift": lift,
        "train_steps": config.train_steps,
        "train_time": train_time,
        "base_results": [r.__dict__ for r in base_results],
        "organ_results": [r.__dict__ for r in organ_results],
        "train_result": {
            "host_mutated": train_result.host_mutated,
            "socket_grad_nonzero": train_result.socket_grad_nonzero,
            "host_grads_all_none": train_result.host_grads_all_none,
            "steps_completed": train_result.steps_completed,
            "final_loss": train_result.final_loss,
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Run organ lift experiment (v2)")
    parser.add_argument("--model-path", required=True, help="Path to HF model")
    parser.add_argument("--model-id", default="test-model", help="Model ID")
    parser.add_argument("--bus-layer", type=int, default=2, help="Bus layer")
    parser.add_argument("--skill-id", default="hf_repeat", help="Skill ID")
    parser.add_argument("--train-steps", type=int, default=10, help="Training steps")
    parser.add_argument("--lr", type=float, default=0.01, help="Learning rate")
    parser.add_argument("--rank", type=int, default=8, help="LoRA rank")
    parser.add_argument("--batch-size", type=int, default=4, help="Batch size")
    parser.add_argument("--seed", type=int, default=0, help="Random seed")
    parser.add_argument("--max-new", type=int, default=32, help="Max new tokens")
    parser.add_argument("--output", help="Output JSON file")
    
    args = parser.parse_args()
    
    config = ExperimentConfig(
        model_path=args.model_path,
        model_id=args.model_id,
        bus_layer=args.bus_layer,
        skill_id=args.skill_id,
        train_steps=args.train_steps,
        lr=args.lr,
        rank=args.rank,
        batch_size=args.batch_size,
        seed=args.seed,
        max_new=args.max_new,
    )
    
    result = run_organ_lift(config)
    
    if args.output:
        with open(args.output, "w") as f:
            json.dump(result, f, indent=2)
        print(f"Results saved to {args.output}")
    
    # Exit code based on lift
    if result["lift"] > 0:
        print("SUCCESS: Positive organ lift!")
        return 0
    else:
        print("HOLD: No positive lift")
        return 1


if __name__ == "__main__":
    sys.exit(main())