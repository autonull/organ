#!/usr/bin/env python3
"""Run organ lift experiment on Qwen3.5 GGUF models using llama.cpp LoRA training."""

from __future__ import annotations

import json
import sys
import time
from dataclasses import dataclass
from typing import Any, Callable

import torch

from organforge.adapters.hf import HFAdapter
from organforge.adapters.llama_cpp import LlamaCppAdapter, LlamaCppUnavailable
from organforge.skills.hf_next_word import get_hf_next_word_skill
from organforge.train.llama_cpp_lora import LoRATrainConfig, train_lora_on_gguf, create_training_data_file
from organforge.train.socket_train import TorchSocket, train_socket, host_fingerprint


@dataclass
class ExperimentConfig:
    model_path: str
    model_id: str
    skill_id: str
    train_steps: int = 10
    lr: float = 0.01
    rank: int = 8
    batch_size: int = 4
    seed: int = 0
    max_new: int = 32
    ctx_size: int = 512


@dataclass
class EvalResult:
    item_id: str
    prompt: str
    expected: str
    generated: str
    parsed: str
    correct: bool


def make_generate_fn(adapter: Any, max_new: int, seed: int) -> Callable[[str], str]:
    """Create generate function for a given adapter."""
    def generate_fn(prompt: str) -> str:
        tokens = list(adapter.generate(prompt, {"max_new": max_new, "seed": seed}))
        return "".join(tokens)
    return generate_fn


def get_skill(skill_id: str):
    """Get skill by ID from available skill registries."""
    if skill_id == "hf_next_word":
        from organforge.skills.hf_next_word import get_hf_next_word_skill
        return get_hf_next_word_skill(skill_id)
    raise ValueError(f"Skill not found: {skill_id}")


def evaluate_model(
    adapter: Any,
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


def run_qwen_organ_lift(config: ExperimentConfig) -> dict[str, Any]:
    """Run the full organ lift experiment on Qwen GGUF model."""
    print(f"Loading model from {config.model_path}...")
    
    # Load GGUF model via llama.cpp adapter
    try:
        adapter = LlamaCppAdapter(
            id=config.model_id,
            gguf_path=config.model_path,
            n_ctx=512,
            n_gpu_layers=0,
            seed=config.seed,
        )
    except LlamaCppUnavailable as e:
        print(f"llama.cpp not available: {e}")
        return {"error": "llama.cpp not available", "status": "HOLD"}
    except Exception as e:
        print(f"Failed to load GGUF: {e}")
        return {"error": str(e), "status": "HOLD"}
    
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
    
    # --- TRAIN LoRA using llama-finetune ---
    print(f"\n=== TRAINING LoRA ({config.train_steps} epochs) ===")
    
    # Prepare training data
    training_texts = []
    for item in skill.train_items:
        # Format: "prefix next_word" - the model should learn to predict the next word
        training_texts.append(f"{item['prompt']} {item['answer']}")
    
    print(f"Training texts: {len(training_texts)}")
    
    # Save training data
    train_file = f"/tmp/qwen_training_{config.model_id}.txt"
    create_training_data_file(training_texts, train_file)
    
    # Configure LoRA training
    lora_config = LoRATrainConfig(
        rank=config.rank,
        alpha=16.0,
        epochs=config.train_steps,
        learning_rate=config.lr,
        weight_decay=0.0,
        batch_size=config.batch_size,
        val_split=0.1,
        n_ctx=config.ctx_size,
        seed=config.seed,
        optimizer="adamw",
        n_threads=4,
        n_gpu_layers=0,
    )
    
    # Output merged model path (with LoRA baked in)
    merged_output = f"/tmp/qwen_{config.model_id}_merged.gguf"
    
    start_time = time.time()
    try:
        train_result = train_lora_on_gguf(
            model_path=config.model_path,
            training_data=training_texts,
            config=lora_config,
            output_adapter_path=merged_output,
        )
        train_time = time.time() - start_time
        
        print(f"Training complete in {train_time:.1f}s")
        print(f"  Merged model: {train_result.adapter_path}")
        print(f"  Model size: {train_result.adapter_size_bytes} bytes")
        print(f"  Base fingerprint match: {not train_result.base_mutated}")
        
    except Exception as e:
        print(f"Training failed: {e}")
        return {"error": f"Training failed: {e}", "status": "HOLD"}
    
    # --- ORGAN CONDITION: Evaluate with trained LoRA (merged model) ---
    print("\n=== ORGAN CONDITION (with trained LoRA) ===")
    
    # Load the merged model (base + LoRA)
    try:
        adapter_with_lora = LlamaCppAdapter(
            id=f"{config.model_id}_with_lora",
            gguf_path=train_result.adapter_path,
            n_ctx=512,
            n_gpu_layers=0,
            seed=config.seed,
        )
        adapter_with_lora.freeze()
        
    except Exception as e:
        print(f"Failed to load model with LoRA: {e}")
        return {"error": f"Failed to load model with LoRA: {e}", "status": "HOLD"}
    
    organ_results, organ_acc = evaluate_model(
        adapter_with_lora, skill, skill.heldout_items, config.max_new, config.seed
    )
    print(f"Organ accuracy: {organ_acc:.2%} ({sum(r.correct for r in organ_results)}/{len(organ_results)})")
    for r in organ_results:
        print(f"  {r.item_id}: expected={r.expected!r}, parsed={r.parsed!r}, correct={r.correct}")
    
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
            "lora_adapter_path": train_result.lora_adapter_path,
            "merged_model_path": train_result.adapter_path,
            "adapter_size_bytes": train_result.adapter_size_bytes,
            "base_fingerprint_before": train_result.base_fingerprint_before,
            "base_fingerprint_after": train_result.base_fingerprint_after,
            "base_mutated": train_result.base_mutated,
        },
    }


def main():
    import argparse
    parser = argparse.ArgumentParser(description="Run organ lift experiment on Qwen GGUF")
    parser.add_argument("--model-path", required=True, help="Path to Qwen GGUF model")
    parser.add_argument("--model-id", default="qwen", help="Model ID")
    parser.add_argument("--skill-id", default="hf_next_word", help="Skill ID")
    parser.add_argument("--train-steps", type=int, default=1, help="Training epochs")
    parser.add_argument("--lr", type=float, default=1e-4, help="Learning rate")
    parser.add_argument("--rank", type=int, default=8, help="LoRA rank")
    parser.add_argument("--batch-size", type=int, default=2, help="Batch size")
    parser.add_argument("--seed", type=int, default=0, help="Random seed")
    parser.add_argument("--max-new", type=int, default=16, help="Max new tokens")
    parser.add_argument("-c", "--ctx-size", type=int, default=512, help="Context size")
    parser.add_argument("--output", help="Output JSON file")
    
    args = parser.parse_args()
    
    config = ExperimentConfig(
        model_path=args.model_path,
        model_id=args.model_id,
        skill_id=args.skill_id,
        train_steps=args.train_steps,
        lr=args.lr,
        rank=args.rank,
        batch_size=args.batch_size,
        seed=args.seed,
        max_new=args.max_new,
        ctx_size=args.ctx_size,
    )
    
    result = run_qwen_organ_lift(config)
    
    if args.output:
        with open(args.output, "w") as f:
            json.dump(result, f, indent=2)
        print(f"Results saved to {args.output}")
    
    # Exit code based on lift
    if result.get("lift", 0) > 0:
        print("SUCCESS: Positive organ lift!")
        return 0
    else:
        print("HOLD: No positive lift")
        return 1


if __name__ == "__main__":
    import json
    import os
    sys.exit(main())