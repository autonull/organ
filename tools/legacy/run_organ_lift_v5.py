#!/usr/bin/env python3
"""Run organ lift experiment on real HF model (v5 - proper task-loss training with cross-entropy gradients)."""

from __future__ import annotations

import argparse
import json
import sys
import time
from dataclasses import dataclass
from typing import Any, Callable

import torch
import torch.nn as nn
import torch.nn.functional as F

from organforge.adapters.hf import HFAdapter
from organforge.skills.hf_completion import get_hf_skill as get_hf_completion_skill
from organforge.skills.hf_skills import get_hf_skill as get_hf_arithmetic_skill
from organforge.skills.hf_simple import get_hf_simple_skill
from organforge.skills.hf_natural_completion import get_hf_natural_skill
from organforge.skills.hf_next_word import get_hf_next_word_skill
from organforge.skills.hf_completion_chat import get_hf_completion_chat_skill
from organforge.skills.hf_next_word_chat import get_hf_next_word_chat_skill
from organforge.skills.hf_repeat_chat import get_hf_repeat_chat_skill
from organforge.skills.hf_instruct import get_hf_instruct_skill
from organforge.train.socket_train import TorchSocket, train_socket, host_fingerprint


@dataclass
class ExperimentConfig:
    model_path: str
    model_id: str
    bus_layer: int = 28  # Default near end for memory efficiency
    skill_id: str = "hf_completion"
    train_steps: int = 10
    lr: float = 0.01
    rank: int = 8
    batch_size: int = 4
    seed: int = 0
    max_new: int = 32
    use_chat_template: bool = False


@dataclass
class EvalResult:
    item_id: str
    prompt: str
    expected: str
    generated: str
    parsed: str
    correct: bool


def make_generate_fn(adapter: HFAdapter, max_new: int, seed: int, use_chat_template: bool = False) -> Callable[[str], str]:
    """Create generate function for a given adapter."""
    def generate_fn(prompt: str) -> str:
        tokens = list(adapter.generate(prompt, {"max_new": max_new, "seed": seed, "use_chat_template": use_chat_template}))
        return "".join(tokens)
    return generate_fn


def get_skill(skill_id: str):
    """Get skill by ID from available skill registries."""
    for getter in [
        get_hf_completion_skill, 
        get_hf_arithmetic_skill, 
        get_hf_simple_skill, 
        get_hf_natural_skill, 
        get_hf_next_word_skill,
        get_hf_completion_chat_skill,
        get_hf_next_word_chat_skill,
        get_hf_repeat_chat_skill,
        get_hf_instruct_skill,
    ]:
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
    use_chat_template: bool = False,
) -> tuple[list[EvalResult], float]:
    """Evaluate model on items, return results and accuracy."""
    generate_fn = make_generate_fn(adapter, max_new, seed, use_chat_template)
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


def compute_cross_entropy_target_delta(
    wrapper: nn.Module,
    adapter: HFAdapter,
    prompt: str,
    answer: str,
    bus_layer: int,
    use_chat_template: bool = False,
) -> torch.Tensor:
    """
    Compute the target delta using cross-entropy gradient.
    
    This uses the wrapper's continue_from_layer method to compute gradients
    from the bus layer to the output, avoiding the full computation graph.
    
    Returns the NEGATIVE gradient (direction that decreases loss).
    """
    # Temporarily enable gradients on all model parameters
    original_requires_grad = {}
    for name, param in wrapper.named_parameters():
        original_requires_grad[name] = param.requires_grad
        param.requires_grad = True
    
    try:
        wrapper.train()
        
        if use_chat_template:
            # For instruction-tuned models: encode prompt with chat template, then append answer
            prompt_ids = adapter._encode_ids(prompt, use_chat_template=True)
            answer_ids = adapter._encode_ids(answer, use_chat_template=False)
            input_ids = prompt_ids + answer_ids
            prompt_len = len(prompt_ids)
        else:
            # Tokenize prompt + answer
            full_text = prompt + answer
            input_ids = adapter._encode_ids(full_text)
            input_tensor = torch.tensor([input_ids], dtype=torch.long)
            
            # Find the answer token position (first token of answer)
            prompt_ids = adapter._encode_ids(prompt)
            prompt_len = len(prompt_ids)
            answer_ids = adapter._encode_ids(answer)
        
        if not answer_ids:
            raise ValueError(f"Empty answer: {answer!r}")
        target_token_id = answer_ids[0]
        
        input_tensor = torch.tensor([input_ids], dtype=torch.long)
        
        # Get hidden states at bus layer (no grad needed for this part)
        wrapper.eval()
        with torch.no_grad():
            hidden_states = wrapper.forward(input_tensor, layer_override=bus_layer)
        
        # Make hidden_states a leaf tensor with gradients
        hidden_states.requires_grad_(True)
        
        # Continue from bus layer with gradients
        wrapper.train()
        final_hidden = wrapper.continue_from_layer(hidden_states, start_layer=bus_layer)
        
        # Get logits
        logits = wrapper.get_logits_from_hidden(final_hidden)  # (1, seq, vocab)
        logits = logits[0, prompt_len - 1, :]  # (vocab,)
        
        # Compute cross-entropy loss
        loss = F.cross_entropy(logits.unsqueeze(0), torch.tensor([target_token_id]))
        
        # Backprop
        loss.backward()
        
        # Get gradient w.r.t. hidden states at bus layer
        # Use NEGATIVE gradient (direction that decreases loss)
        target_delta = -hidden_states.grad[0, prompt_len - 1, :].clone().detach()
        
        return target_delta
    
    finally:
        # Restore original requires_grad
        for name, param in wrapper.named_parameters():
            param.requires_grad = original_requires_grad.get(name, False)
        wrapper.eval()


def build_training_dataset(
    wrapper: nn.Module,
    adapter: HFAdapter,
    skill: Any,
    bus_layer: int,
    use_chat_template: bool = False,
    delta_scale: float = 10.0,
) -> list[tuple[torch.Tensor, torch.Tensor]]:
    """Build training dataset with proper cross-entropy target deltas."""
    dataset = []
    
    for item in skill.train_items:
        prompt = item["prompt"]
        answer = item["answer"]
        
        # Get core state at bus layer (without gradients)
        wrapper.eval()
        with torch.no_grad():
            input_ids = adapter._encode_ids(prompt, use_chat_template=use_chat_template)
            input_tensor = torch.tensor([input_ids], dtype=torch.long)
            hidden_states = wrapper.forward(input_tensor, layer_override=bus_layer)
            prompt_len = len(input_ids)
            core_state = hidden_states[0, prompt_len - 1, :].to(torch.float32)
        
        # Compute target delta using cross-entropy gradient
        target_delta = compute_cross_entropy_target_delta(
            wrapper, adapter, prompt, answer, bus_layer, use_chat_template
        )
        
        # Scale target delta to overcome bfloat16 precision limits
        target_delta = target_delta * delta_scale
        
        dataset.append((core_state, target_delta))
    
    return dataset


def run_organ_lift(config: ExperimentConfig) -> dict[str, Any]:
    """Run the full organ lift experiment using task-loss training."""
    print(f"Loading model from {config.model_path}...")
    # Use a bus layer near the end to reduce gradient computation memory
    # For SmolLM2-135M (30 layers), use layer 28 (only 2 layers after)
    effective_bus_layer = config.bus_layer
    adapter = HFAdapter.from_pretrained(
        id=config.model_id,
        model_path=config.model_path,
        bus_layer=effective_bus_layer,
        seed=config.seed,
    )
    
    # Enable chat template for instruction-tuned models
    if config.use_chat_template:
        adapter.set_chat_template(True)
        print("Chat template enabled for instruction-tuned model")
    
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
        adapter, skill, skill.heldout_items, config.max_new, config.seed, config.use_chat_template
    )
    print(f"Base accuracy: {base_acc:.2%} ({sum(r.correct for r in base_results)}/{len(base_results)})")
    for r in base_results:
        print(f"  {r.item_id}: expected={r.expected!r}, parsed={r.parsed!r}, correct={r.correct}")
    
    # --- TRAIN SOCKET using task-loss (cross-entropy gradients) ---
    print(f"\n=== TRAINING SOCKET ({config.train_steps} steps) ===")
    
    # Get the wrapper (host model with layer_override support)
    wrapper = adapter.model if hasattr(adapter.model, '_is_hf_model') else None
    if wrapper is None:
        raise RuntimeError("HFAdapter wrapper not found - cannot train")
    
    # Build training dataset with proper targets
    print("Building training dataset with cross-entropy targets...")
    delta_scale = 2.0  # Scale to overcome bfloat16 precision limits (2-5 works best)
    dataset = build_training_dataset(wrapper, adapter, skill, config.bus_layer, config.use_chat_template, delta_scale)
    print(f"Training dataset: {len(dataset)} items (delta_scale={delta_scale})")
    
    # Train socket
    socket = TorchSocket(d_model=adapter.d_model, rank=config.rank)
    
    start_time = time.time()
    train_result = train_socket(
        host=wrapper,
        socket=socket,
        dataset=dataset,
        steps=config.train_steps,
        lr=config.lr,
        seed=config.seed,
    )
    train_time = time.time() - start_time
    
    print(f"Training complete in {train_time:.1f}s")
    print(f"  host_mutated: {train_result.host_mutated}")
    print(f"  host_grads_all_none: {train_result.host_grads_all_none}")
    print(f"  socket_grad_nonzero: {train_result.socket_grad_nonzero}")
    print(f"  steps_completed: {train_result.steps}")
    print(f"  final_loss: {train_result.loss:.4f}")
    print(f"  fingerprint_match: {train_result.host_fingerprint_before == train_result.host_fingerprint_after}")
    
    # --- ORGAN CONDITION: Evaluate with trained organ ---
    print("\n=== ORGAN CONDITION (with trained organ) ===")
    
    # Register hook at bus layer to inject socket delta
    # Apply delta in float32 to avoid bfloat16 precision loss
    # Training delta_scale=2.0, but inference needs larger scale to overcome bfloat16 precision
    delta_scale = 10.0  # Inference scale (tuned for this model/skill)
    def organ_hook(module, input, output):
        if isinstance(output, tuple):
            hidden_states = output[0]
        else:
            hidden_states = output
        # Convert to float32 for precise addition
        hidden_fp32 = hidden_states.to(torch.float32)
        core = hidden_fp32[:, -1, :]
        delta = socket(core.squeeze(0)) * delta_scale
        hidden_fp32[:, -1, :] += delta.unsqueeze(0)
        # Convert back to original dtype
        hidden_states[:, -1, :] = hidden_fp32[:, -1, :].to(hidden_states.dtype)
        if isinstance(output, tuple):
            return (hidden_states,) + output[1:]
        return hidden_states
    
    # Register hook on the wrapper's layers
    if wrapper._layers is not None and len(wrapper._layers) > config.bus_layer:
        target = wrapper._layers[config.bus_layer]
    else:
        raise RuntimeError(f"Cannot find layer {config.bus_layer} in wrapper")
    
    handle = target.register_forward_hook(organ_hook)
    
    # Ensure model is in eval mode
    wrapper.eval()
    
    try:
        organ_results, organ_acc = evaluate_model(
            adapter, skill, skill.heldout_items, config.max_new, config.seed, config.use_chat_template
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
            "steps_completed": train_result.steps,
            "final_loss": train_result.loss,
            "host_fingerprint_before": train_result.host_fingerprint_before,
            "host_fingerprint_after": train_result.host_fingerprint_after,
            "fingerprint_match": train_result.host_fingerprint_before == train_result.host_fingerprint_after,
        },
    }


def main():
    parser = argparse.ArgumentParser(description="Run organ lift experiment (v5 - cross-entropy task loss)")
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
    parser.add_argument("--use-chat-template", action="store_true", help="Use chat template for instruction-tuned models")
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
        use_chat_template=args.use_chat_template,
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