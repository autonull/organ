#!/usr/bin/env python3
"""Run organ lift experiment on real HF model (v3 - custom training for HF models)."""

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
from organforge.skills.hf_simple import get_hf_simple_skill
from organforge.train.socket_train import TorchSocket, host_fingerprint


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


def train_socket_on_wrapper(
    wrapper: nn.Module,
    socket: TorchSocket,
    dataset: list[tuple[torch.Tensor, torch.Tensor]],
    *,
    steps: int = 10,
    lr: float = 0.01,
    seed: int = 0,
) -> tuple[bool, bool, int, float]:
    """Train socket on frozen wrapper host (for HF models)."""
    import torch
    import torch.nn as nn
    
    torch.manual_seed(seed)
    
    # Freeze host: all host params requires_grad = False, then bf16
    wrapper.eval()
    for p in wrapper.parameters():
        p.requires_grad = False
    wrapper.to(torch.bfloat16)
    
    # Fingerprint after host is in its final (frozen, bf16) state
    host_fp_before = host_fingerprint(wrapper)
    
    # Socket in fp32 for grad accumulation
    socket.to(torch.float32).train()
    opt = torch.optim.SGD(socket.parameters(), lr=lr)
    
    total_loss = 0.0
    steps_completed = 0
    
    for _ in range(steps):
        for core_state, target in dataset:
            core_state = core_state.to(torch.bfloat16)
            target = target.to(torch.float32)
            opt.zero_grad()
            
            with torch.no_grad():
                # Wrapper forward (frozen) -> core state at bus layer
                # The dataset already contains core_states, so we don't need forward here
                pass
            
            # Socket delta (one injection per routed prefill)
            delta = socket(core_state.to(torch.float32))
            
            # Train socket to reduce delta toward target (MSE)
            loss = ((delta - target) ** 2).mean()
            loss.backward()
            opt.step()
            total_loss += float(loss.item())
        
        steps_completed += 1
        
        # Verify host fingerprint after each stage
        current_fp = host_fingerprint(wrapper)
        if current_fp != host_fp_before:
            raise RuntimeError(f"Host fingerprint changed: {host_fp_before[:16]}... -> {current_fp[:16]}...")
    
    host_fp_after = host_fingerprint(wrapper)
    
    # Gradient isolation checks
    host_grads_all_none = all(
        p.grad is None for p in wrapper.parameters()
    )
    socket_grad_nonzero = any(
        p.grad is not None and bool((p.grad != 0).any())
        for p in socket.parameters()
    )
    
    wrapper.to(torch.float32)
    
    return host_fp_before == host_fp_after, host_grads_all_none, socket_grad_nonzero, steps_completed, total_loss / max(1, steps_completed * len(dataset))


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
    
    # --- TRAIN SOCKET ---
    print(f"\n=== TRAINING SOCKET ({config.train_steps} steps) ===")
    
    # Build training dataset from skill train items
    dataset = []
    wrapper = adapter.model if hasattr(adapter.model, '_is_hf_model') else None
    
    for item in skill.train_items:
        prompt = item["prompt"]  # e.g., "y y y y -> "
        input_ids = torch.tensor([adapter._encode_ids(prompt)], dtype=torch.long)
        
        with torch.no_grad():
            # Get hidden states at bus layer using wrapper
            if wrapper is not None:
                hidden = wrapper.forward(input_ids, layer_override=adapter.bus_layer)
            else:
                host = adapter.model._model if hasattr(adapter.model, '_model') else adapter.model
                hidden = host.forward(input_ids, layer_override=adapter.bus_layer)
            # hidden shape: (batch, seq, d_model)
            core_state = hidden[0, -1, :].to(torch.float32)  # Last position
        
        # Target: deterministic based on answer character
        torch.manual_seed(hash(item["answer"]) % (2**32))
        target = torch.randn_like(core_state) * 0.1
        
        dataset.append((core_state, target))
    
    print(f"Training dataset: {len(dataset)} items")
    
    # Train socket
    socket = TorchSocket(d_model=adapter.d_model, rank=config.rank)
    
    start_time = time.time()
    host_mutated, host_grads_all_none, socket_grad_nonzero, steps_completed, final_loss = train_socket_on_wrapper(
        wrapper, socket, dataset,
        steps=config.train_steps,
        lr=config.lr,
        seed=config.seed,
    )
    train_time = time.time() - start_time
    
    print(f"Training complete in {train_time:.1f}s")
    print(f"  host_mutated: {host_mutated}")
    print(f"  host_grads_all_none: {host_grads_all_none}")
    print(f"  socket_grad_nonzero: {socket_grad_nonzero}")
    print(f"  steps_completed: {steps_completed}")
    print(f"  final_loss: {final_loss:.4f}")
    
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
    if wrapper is not None and hasattr(wrapper, '_layers') and wrapper._layers is not None:
        target = wrapper._layers[adapter.bus_layer]
    else:
        host = adapter.model._model if hasattr(adapter.model, '_model') else adapter.model
        target = host
    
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
    
    handle = target.register_forward_hook(organ_hook)
    
    # Ensure model is in eval mode and correct dtype for generation
    adapter.model.eval()
    adapter.model.to(torch.float32)
    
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
            "host_mutated": host_mutated,
            "host_grads_all_none": host_grads_all_none,
            "socket_grad_nonzero": socket_grad_nonzero,
            "steps_completed": steps_completed,
            "final_loss": final_loss,
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Run organ lift experiment (v3)")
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