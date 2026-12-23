#!/usr/bin/env python3
"""Run organ lift experiment on real HF model (v4 - using TaskTrainer with task loss)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from typing import Any, Callable

import torch
import torch.nn as nn

from organforge.adapters.hf import HFAdapter
from organforge.skills.hf_completion import get_hf_skill as get_hf_completion_skill
from organforge.skills.hf_skills import get_hf_skill as get_hf_arithmetic_skill
from organforge.skills.hf_simple import get_hf_simple_skill
from organforge.train.task_train import TaskTrainConfig, train_socket_on_task, TorchSocket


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
    checkpoint_dir: str | None = None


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


def get_skill(skill_id: str):
    """Get skill by ID from available skill registries."""
    for getter in [get_hf_completion_skill, get_hf_arithmetic_skill, get_hf_simple_skill]:
        skill = getter(skill_id)
        if skill is not None:
            return skill
    raise ValueError(f"Skill not found: {skill_id}")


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
        
        # Parse the completion using skill's parser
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
    """Run the full organ lift experiment using TaskTrainer."""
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
    skill = get_skill(config.skill_id)
    print(f"Skill: {skill.id}, train={len(skill.train_items)}, heldout={len(skill.heldout_items)}")
    
    # Check grounding panel
    panel = skill.panel()
    print(f"Grounding panel: passes_nn={panel.passes_nn}, passed={panel.passed}/{panel.total}")
    if not panel.passes_nn:
        print("WARNING: Grounding panel does not pass N/N!")
    
    # --- BASE CONDITION: Evaluate frozen host without organ ---
    print("\n=== BASE CONDITION (no organ) ===")
    base_results, base_acc = evaluate_model(
        adapter, skill, skill.heldout_items, config.max_new, config.seed
    )
    print(f"Base accuracy: {base_acc:.2%} ({sum(r.correct for r in base_results)}/{len(base_results)})")
    for r in base_results:
        print(f"  {r.item_id}: expected={r.expected!r}, parsed={r.parsed!r}, correct={r.correct}")
    
    # --- TRAIN SOCKET using TaskTrainer ---
    print(f"\n=== TRAINING SOCKET ({config.train_steps} steps) ===")
    
    # Get the wrapper (host model with layer_override support)
    wrapper = adapter.model if hasattr(adapter.model, '_is_hf_model') else None
    if wrapper is None:
        raise RuntimeError("HFAdapter wrapper not found - cannot train")
    
    # Create socket
    socket = TorchSocket(d_model=adapter.d_model, rank=config.rank)
    
    # Configure task training
    train_config = TaskTrainConfig(
        skill_id=config.skill_id,
        model_id=config.model_id,
        bus_layer=config.bus_layer,
        steps=config.train_steps,
        lr=config.lr,
        seed=config.seed,
        rank=config.rank,
        batch_size=config.batch_size,
        max_new=config.max_new,
        temperature=0.0,
        checkpoint_every=5,
        checkpoint_dir=config.checkpoint_dir,
    )
    
    # Create generate function for training
    generate_fn = make_generate_fn(adapter, config.max_new, config.seed)
    
    start_time = time.time()
    train_result = train_socket_on_task(
        host=wrapper,
        host_adapter=adapter,
        config=train_config,
        generate_fn=generate_fn,
    )
    train_time = time.time() - start_time
    
    print(f"Training complete in {train_time:.1f}s")
    print(f"  host_mutated: {train_result.host_mutated}")
    print(f"  host_grads_all_none: {train_result.host_grads_all_none}")
    print(f"  socket_grad_nonzero: {train_result.socket_grad_nonzero}")
    print(f"  steps_completed: {train_result.steps_completed}")
    print(f"  final_loss: {train_result.final_loss:.4f}")
    print(f"  host_fp_before: {train_result.host_fingerprint_before[:16]}...")
    print(f"  host_fp_after: {train_result.host_fingerprint_after[:16]}...")
    print(f"  fingerprint_match: {train_result.host_fingerprint_before == train_result.host_fingerprint_after}")
    
    # --- ORGAN CONDITION: Evaluate with trained organ ---
    print("\n=== ORGAN CONDITION (with trained organ) ===")
    
    # Register hook at bus layer to inject socket delta
    def organ_hook(module, input, output):
        # HF transformer blocks return tuple (hidden_states, present_key_value)
        if isinstance(output, tuple):
            hidden_states = output[0]
        else:
            hidden_states = output
        # hidden_states shape: (batch, seq, d_model)
        # Apply socket to last position
        core = hidden_states[:, -1, :].to(torch.float32)  # (batch, d_model)
        # Socket expects (d_model,) - squeeze batch dim
        delta = socket(core.squeeze(0)).to(hidden_states.dtype).to(hidden_states.device)
        # Add delta to last position (broadcast over batch)
        hidden_states[:, -1, :] += delta.unsqueeze(0)
        # Return modified output in same format
        if isinstance(output, tuple):
            return (hidden_states,) + output[1:]
        return hidden_states
    
    # Register hook on the wrapper's layers
    if wrapper._layers is not None and len(wrapper._layers) > config.bus_layer:
        target = wrapper._layers[config.bus_layer]
    else:
        raise RuntimeError(f"Cannot find layer {config.bus_layer} in wrapper")
    
    handle = target.register_forward_hook(organ_hook)
    
    # Ensure model is in eval mode and correct dtype for generation
    wrapper.eval()
    wrapper.to(torch.float32)
    
    try:
        organ_results, organ_acc = evaluate_model(
            adapter, skill, skill.heldout_items, config.max_new, config.seed
        )
        print(f"Organ accuracy: {organ_acc:.2%} ({sum(r.correct for r in organ_results)}/{len(organ_results)})")
        for r in organ_results:
            print(f"  {r.item_id}: expected={r.expected!r}, parsed={r.parsed!r}, correct={r.correct}")
    finally:
        handle.remove()
    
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
            "host_grads_all_none": train_result.host_grads_all_none,
            "socket_grad_nonzero": train_result.socket_grad_nonzero,
            "steps_completed": train_result.steps_completed,
            "final_loss": train_result.final_loss,
            "host_fingerprint_before": train_result.host_fingerprint_before,
            "host_fingerprint_after": train_result.host_fingerprint_after,
            "fingerprint_match": train_result.host_fingerprint_before == train_result.host_fingerprint_after,
            "loss_history": train_result.loss_history,
            "dataset_hash": train_result.dataset_hash,
            "checkpoint_path": train_result.checkpoint_path,
            "elapsed_s": train_result.elapsed_s,
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Run organ lift experiment (v4 - TaskTrainer)")
    parser.add_argument("--model-path", required=True, help="Path to HF model")
    parser.add_argument("--model-id", default="test-model", help="Model ID")
    parser.add_argument("--bus-layer", type=int, default=2, help="Bus layer")
    parser.add_argument("--skill-id", default="hf_completion", help="Skill ID")
    parser.add_argument("--train-steps", type=int, default=10, help="Training steps")
    parser.add_argument("--lr", type=float, default=0.01, help="Learning rate")
    parser.add_argument("--rank", type=int, default=8, help="LoRA rank")
    parser.add_argument("--batch-size", type=int, default=4, help="Batch size")
    parser.add_argument("--seed", type=int, default=0, help="Random seed")
    parser.add_argument("--max-new", type=int, default=32, help="Max new tokens")
    parser.add_argument("--checkpoint-dir", help="Checkpoint directory")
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
        checkpoint_dir=args.checkpoint_dir,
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