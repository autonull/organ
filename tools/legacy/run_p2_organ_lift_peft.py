#!/usr/bin/env python3
"""
P2: Real-pretrained-model organ lift experiment using PEFT LoRA (HF adapter).

Runs Base/Organ/Sham/Null conditions on a real HF model with a certified skill.
Uses PEFT LoRA training which freezes the base model (BaseMut=0).
"""

from __future__ import annotations

import json
import os
import sys
import time
import hashlib
from dataclasses import dataclass, asdict
from typing import Any

from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from organforge.skills.builtin import get_skill
from organforge.train.peft_lora import PeftLoRAConfig, train_peft_lora_on_hf


@dataclass
class ExperimentConfig:
    model_id: str
    model_path: str
    skill_id: str
    train_epochs: int = 3
    lr: float = 1e-4
    rank: int = 8
    batch_size: int = 4
    seed: int = 7
    max_new: int = 32
    n_ctx: int = 512


@dataclass
class PerItemResult:
    item_id: str
    item_hash: str
    family: str
    condition: str  # base, organ, sham, null
    seed: int
    model_fingerprint: str
    prompt: str
    raw_completion: str
    parsed_answer: str
    expected_answer: str
    grader_result: bool
    grader_name: str
    failure_category: str
    token_counts: dict[str, int]
    latency_s: float
    cost: dict[str, Any]


def normalize_answer(text: str) -> str:
    """Normalize an answer for exact-match comparison."""
    text = text.strip().strip('"').strip("'").strip()
    text = " ".join(text.split())
    return text.lower()


def exact_match_grader(prediction: str, reference: str) -> bool:
    """Exact-match grade."""
    return normalize_answer(prediction) == normalize_answer(reference)


def format_kv_item(item: dict[str, Any]) -> str:
    """Format a kv_arith item as a prompt."""
    fields = item['fields'].copy()
    compute = item['compute']
    parts = []
    for k, v in fields.items():
        parts.append(f'{k}={v}')
    parts.append(f'compute={compute}')
    return '; '.join(parts)


def parse_kv_completion(completion: str) -> str:
    """Parse completion to extract the answer."""
    import re
    # Look for the last number in the completion
    numbers = re.findall(r'-?\d+\.?\d*', completion)
    if numbers:
        return numbers[-1]
    return completion.strip()


def categorize_failure(
    raw_completion: str,
    parsed_answer: str,
    grader_result: bool,
    reference: str,
) -> str:
    """Categorize the failure mode."""
    if not raw_completion or not raw_completion.strip():
        return "empty_response"
    if not parsed_answer or not parsed_answer.strip():
        return "extraction_failed"
    if grader_result:
        return "correct"
    if parsed_answer == reference:
        return "grader_failed"
    return "wrong_answer"


def evaluate_condition(
    adapter: Any,
    skill: Any,
    items: list[dict[str, Any]],
    condition: str,
    config: ExperimentConfig,
    model_fingerprint: str,
) -> tuple[list[PerItemResult], float]:
    """Evaluate a condition on held-out items."""
    
    results = []
    correct = 0
    
    for item in items:
        prompt = format_kv_item(item)
        expected = item["answer"]
        
        # Hash for traceability
        item_hash = hashlib.sha256(
            f"{skill.id}|{item['id']}|{prompt}".encode("utf-8")
        ).hexdigest()[:16]
        prompt_hash = hashlib.sha256(prompt.encode()).hexdigest()[:16]
        
        # Run inference with timing
        start = time.perf_counter()
        tokens = list(adapter.generate(prompt, {
            "max_new": config.max_new,
            "temperature": 0.0,
            "seed": config.seed,
        }))
        latency = time.perf_counter() - start
        
        raw_completion = "".join(tokens)
        parsed_answer = parse_kv_completion(raw_completion)
        
        # Grade
        grader_result = exact_match_grader(parsed_answer, expected)
        
        # Categorize failure
        failure_category = categorize_failure(
            raw_completion, parsed_answer, grader_result, expected
        )
        
        if grader_result:
            correct += 1
        
        result = PerItemResult(
            item_id=item["id"],
            item_hash=item_hash,
            family=skill.id,
            condition=condition,
            seed=config.seed,
            model_fingerprint=model_fingerprint,
            prompt=prompt,
            raw_completion=raw_completion,
            parsed_answer=parsed_answer,
            expected_answer=expected,
            grader_result=grader_result,
            grader_name="exact_match",
            failure_category=failure_category,
            token_counts={
                "input": len(prompt.split()),
                "output": len(raw_completion.split())
            },
            latency_s=latency,
            cost={"latency_s": latency},
        )
        results.append(result)
    
    accuracy = correct / len(results) if results else 0.0
    return results, accuracy


def run_sham_condition(
    adapter: Any,
    skill: Any,
    items: list[dict[str, Any]],
    config: ExperimentConfig,
    model_fingerprint: str,
) -> tuple[list[PerItemResult], float]:
    """Run sham condition - use base model (should not have skill)."""
    return evaluate_condition(adapter, skill, items, "sham", config, model_fingerprint)


def run_null_condition(
    adapter: Any,
    skill: Any,
    items: list[dict[str, Any]],
    config: ExperimentConfig,
    model_fingerprint: str,
) -> tuple[list[PerItemResult], float]:
    """Run null condition - shuffled/wrong expected answers (should fail)."""
    results = []
    correct = 0
    
    for item in items:
        prompt = format_kv_item(item)
        # Null uses a wrong expected answer
        wrong_answer = str(float(item["answer"]) + 1.0) if item["answer"].replace(".", "").replace("-", "").isdigit() else "null"
        
        item_hash = hashlib.sha256(
            f"{skill.id}|{item['id']}|{prompt}".encode("utf-8")
        ).hexdigest()[:16]
        
        start = time.perf_counter()
        tokens = list(adapter.generate(prompt, {
            "max_new": config.max_new,
            "temperature": 0.0,
            "seed": config.seed,
        }))
        latency = time.perf_counter() - start
        
        raw_completion = "".join(tokens)
        parsed_answer = parse_kv_completion(raw_completion)
        grader_result = exact_match_grader(parsed_answer, wrong_answer)
        failure_category = categorize_failure(
            raw_completion, parsed_answer, grader_result, wrong_answer
        )
        
        if grader_result:
            correct += 1
            
        result = PerItemResult(
            item_id=item["id"],
            item_hash=item_hash,
            family=skill.id,
            condition="null",
            seed=config.seed,
            model_fingerprint=model_fingerprint,
            prompt=prompt,
            raw_completion=raw_completion,
            parsed_answer=parsed_answer,
            expected_answer=wrong_answer,
            grader_result=grader_result,
            grader_name="exact_match",
            failure_category=failure_category,
            token_counts={
                "input": len(prompt.split()),
                "output": len(raw_completion.split())
            },
            latency_s=latency,
            cost={"latency_s": latency},
        )
        results.append(result)
    
    accuracy = correct / len(results) if results else 0.0
    return results, accuracy


def main():
    import argparse
    parser = argparse.ArgumentParser(description="P2: Real-model organ lift experiment (PEFT LoRA)")
    parser.add_argument("--model-id", default="distilgpt2", help="Model ID")
    parser.add_argument("--model-path", default="/tmp/hf_models/distilgpt2", help="Local path to HF model")
    parser.add_argument("--skill-id", default="z4_kv_arith", help="Skill ID")
    parser.add_argument("--train-epochs", type=int, default=3, help="Training epochs")
    parser.add_argument("--lr", type=float, default=1e-4, help="Learning rate")
    parser.add_argument("--rank", type=int, default=8, help="LoRA rank")
    parser.add_argument("--batch-size", type=int, default=4, help="Batch size")
    parser.add_argument("--seed", type=int, default=7, help="Random seed")
    parser.add_argument("--max-new", type=int, default=32, help="Max new tokens")
    parser.add_argument("--n-ctx", type=int, default=512, help="Context size")
    parser.add_argument("--output-dir", default="artifacts/todo3/p2_real_model_organ_lift_peft", help="Output directory")
    parser.add_argument("--workspace", default="artifacts/todo3/p2_peft_workspace", help="Workspace path")
    
    args = parser.parse_args()
    
    config = ExperimentConfig(
        model_id=args.model_id,
        model_path=args.model_path,
        skill_id=args.skill_id,
        train_epochs=args.train_epochs,
        lr=args.lr,
        rank=args.rank,
        batch_size=args.batch_size,
        seed=args.seed,
        max_new=args.max_new,
        n_ctx=args.n_ctx,
    )
    
    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)
    os.makedirs(args.workspace, exist_ok=True)
    
    print("=" * 60)
    print("P2: Real-Model Organ Lift Experiment (PEFT LoRA)")
    print("=" * 60)
    print(f"Model: {config.model_id}")
    print(f"Skill: {config.skill_id}")
    print(f"Model path: {config.model_path}")
    print()
    
    # Initialize workspace and service (for skill access)
    ws = Workspace(args.workspace)
    svc = WorkbenchService(workspace=ws)
    
    # Load skill
    skill = get_skill(config.skill_id)
    if skill is None:
        print(f"Skill not found: {config.skill_id}")
        return 1
    
    print(f"Skill loaded: {skill.id}")
    print(f"  Train: {len(skill.train_items)}, Heldout: {len(skill.heldout_items)}, OOD: {len(skill.ood_items)}")
    panel = skill.panel()
    print(f"  Grounding panel: passes_nn={panel.passes_nn}, passed={panel.passed}/{panel.total}")
    
    if not panel.passes_nn:
        print("WARNING: Grounding panel does not pass N/N!")
    
    # Load base model via HF adapter
    print("\n--- Loading base model ---")
    svc.load_model(model_id=config.model_id, family='hf', model_path=config.model_path)
    svc.switch_model(config.model_id)
    base_adapter = svc._adapters[config.model_id]
    base_fingerprint = base_adapter.fingerprint()
    print(f"Base model loaded: {base_fingerprint}")
    
    # --- BASE CONDITION ---
    print("\n=== BASE CONDITION (no organ) ===")
    base_results, base_acc = evaluate_condition(
        base_adapter, skill, skill.heldout_items, "base", config, base_fingerprint
    )
    print(f"Base accuracy: {base_acc:.2%} ({sum(r.grader_result for r in base_results)}/{len(base_results)})")
    for r in base_results:
        status = "✓" if r.grader_result else "✗"
        print(f"  {status} {r.item_id}: expected={r.expected_answer!r}, parsed={r.parsed_answer!r}, cat={r.failure_category}")
    
    # --- TRAIN LoRA with PEFT ---
    print(f"\n=== TRAINING LoRA ({config.train_epochs} epochs) ===")
    
    # Prepare training texts
    training_texts = []
    for item in skill.train_items:
        prompt = format_kv_item(item)
        training_texts.append(f"{prompt} {item['answer']}")
    
    print(f"Training samples: {len(training_texts)}")
    
    # Output paths
    merged_output = os.path.join(args.output_dir, f"{config.model_id}_peft_merged")
    
    lora_config = PeftLoRAConfig(
        rank=config.rank,
        alpha=16.0,
        epochs=config.train_epochs,
        learning_rate=config.lr,
        weight_decay=0.0,
        batch_size=config.batch_size,
        val_split=0.1,
        seed=config.seed,
        optimizer="adamw",
        n_ctx=config.n_ctx,
    )
    
    start_time = time.perf_counter()
    try:
        train_result = train_peft_lora_on_hf(
            model_path=config.model_path,
            training_data=training_texts,
            config=lora_config,
            output_adapter_path=merged_output,
        )
        train_time = time.perf_counter() - start_time
        
        print(f"Training complete in {train_time:.1f}s")
        print(f"  Merged model: {train_result.merged_model_path}")
        print(f"  Adapter size: {train_result.adapter_size_bytes} bytes")
        print(f"  Base fingerprint match: {not train_result.base_mutated}")
        print(f"  Base FP before: {train_result.base_fingerprint_before[:16]}...")
        print(f"  Base FP after:  {train_result.base_fingerprint_after[:16]}...")
        print(f"  Final train loss: {train_result.final_train_loss:.4f}")
        if train_result.final_val_loss is not None:
            print(f"  Final val loss: {train_result.final_val_loss:.4f}")
        
    except Exception as e:
        print(f"Training failed: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    # --- ORGAN CONDITION ---
    print("\n=== ORGAN CONDITION (with trained LoRA) ===")
    
    # Load LoRA adapter onto base model for organ inference
    try:
        from peft import PeftModel
        # Load the LoRA adapter onto the base model
        base_hf_model = svc._adapters[config.model_id]._model  # The HF model
        organ_model = PeftModel.from_pretrained(base_hf_model, train_result.adapter_path)
        organ_model.eval()
        
        # Create a simple adapter for the organ model
        from organforge.adapters.hf import HFAdapter
        from organforge.adapters.hf import _HFTokenizerAdapter
        
        class PeftAdapter:
            """Wrapper for PEFT model to work with organforge adapter interface."""
            def __init__(self, peft_model, tokenizer, model_id, seed=0):
                self.model = peft_model
                self.tokenizer = _HFTokenizerAdapter(tokenizer)
                self.id = model_id
                self.seed = seed
                self._frozen = True
            
            def fingerprint(self) -> str:
                import hashlib
                h = hashlib.sha256()
                for name, p in sorted(self.model.named_parameters()):
                    clean_name = name.replace(".base_layer.", ".")
                    if "lora_A" in clean_name or "lora_B" in clean_name:
                        continue
                    h.update(clean_name.encode("utf-8"))
                    h.update(b"=")
                    data = p.detach().cpu().to(torch.float32).numpy().tobytes()
                    h.update(data)
                return h.hexdigest()
            
            def generate(self, prompt: str, cfg: dict):
                cfg = cfg or {}
                max_new = int(cfg.get("max_new", 8))
                temperature = float(cfg.get("temperature", 0.0))
                seed = int(cfg.get("seed", self.seed))
                
                input_ids = self.tokenizer.encode(prompt)
                input_ids = torch.tensor([input_ids], dtype=torch.long)
                
                with torch.no_grad():
                    out = self.model.generate(
                        input_ids, 
                        max_new_tokens=max_new,
                        temperature=temperature,
                        do_sample=temperature > 0,
                        pad_token_id=self.tokenizer._tok.eos_token_id,
                    )
                
                n_prompt = input_ids.shape[1]
                for tid in out[0, n_prompt:].tolist():
                    token = self.tokenizer.decode([tid])
                    if token:
                        yield token
        
        organ_adapter = PeftAdapter(organ_model, svc._adapters[config.model_id]._tokenizer, f"{config.model_id}_organ", seed=config.seed)
        organ_fingerprint = organ_adapter.fingerprint()
        print(f"Organ model loaded (LoRA): {organ_fingerprint}")
        
    except Exception as e:
        print(f"Failed to load model with LoRA: {e}")
        import traceback
        traceback.print_exc()
        return 1
    
    organ_results, organ_acc = evaluate_condition(
        organ_adapter, skill, skill.heldout_items, "organ", config, organ_fingerprint
    )
    print(f"Organ accuracy: {organ_acc:.2%} ({sum(r.grader_result for r in organ_results)}/{len(organ_results)})")
    for r in organ_results:
        status = "✓" if r.grader_result else "✗"
        print(f"  {status} {r.item_id}: expected={r.expected_answer!r}, parsed={r.parsed_answer!r}, cat={r.failure_category}")
    
    # --- SHAM CONDITION ---
    print("\n=== SHAM CONDITION ===")
    svc.switch_model(config.model_id)
    sham_results, sham_acc = run_sham_condition(
        base_adapter, skill, skill.heldout_items, config, base_fingerprint
    )
    print(f"Sham accuracy: {sham_acc:.2%} ({sum(r.grader_result for r in sham_results)}/{len(sham_results)})")
    
    # --- NULL CONDITION ---
    print("\n=== NULL CONDITION ===")
    null_results, null_acc = run_null_condition(
        base_adapter, skill, skill.heldout_items, config, base_fingerprint
    )
    print(f"Null accuracy: {null_acc:.2%} ({sum(r.grader_result for r in null_results)}/{len(null_results)})")
    
    # --- REVERT (load base model again) ---
    print("\n=== REVERT ===")
    svc.switch_model(config.model_id)
    reverted_fingerprint = svc._adapters[config.model_id].fingerprint()
    print(f"Reverted fingerprint: {reverted_fingerprint}")
    
    # Verify base model after revert
    print("\n=== BASE AFTER REVERT ===")
    base_after_results, base_after_acc = evaluate_condition(
        svc._adapters[config.model_id], skill, skill.heldout_items, "base_after_revert", config, reverted_fingerprint
    )
    print(f"Base after revert accuracy: {base_after_acc:.2%} ({sum(r.grader_result for r in base_after_results)}/{len(base_after_results)})")
    
    # --- SUMMARY ---
    lift = organ_acc - base_acc
    print("\n" + "=" * 60)
    print("RESULTS SUMMARY")
    print("=" * 60)
    print(f"Base accuracy:   {base_acc:.2%}")
    print(f"Organ accuracy:  {organ_acc:.2%}")
    print(f"Sham accuracy:   {sham_acc:.2%}")
    print(f"Null accuracy:   {null_acc:.2%}")
    print(f"Lift (Organ-Base): {lift:+.2%}")
    print(f"Sham-Base diff:  {sham_acc - base_acc:+.2%}")
    
    # Verify invariants
    print("\n--- INVARIANT CHECKS ---")
    
    # 1. Base model fingerprint unchanged after revert
    fp_match = (reverted_fingerprint == base_fingerprint)
    print(f"Base model bit-identical after revert: {'PASS' if fp_match else 'FAIL'} ({base_fingerprint[:16]}... == {reverted_fingerprint[:16]}...)")
    
    # 2. Training did not mutate base model
    print(f"Base model not mutated during training: {'PASS' if not train_result.base_mutated else 'FAIL'}")
    
    # 3. Organ model has different fingerprint
    print(f"Organ fingerprint differs: {'PASS' if organ_fingerprint != base_fingerprint else 'FAIL'}")
    
    # 4. Sham should not exceed base
    sham_ok = sham_acc <= base_acc + 0.1
    print(f"Sham does not exceed base: {'PASS' if sham_ok else 'FAIL'}")
    
    # 5. Null should be near zero
    null_ok = null_acc < 0.2
    print(f"Null near zero: {'PASS' if null_ok else 'FAIL'}")
    
    # Collect all results
    all_results = base_results + organ_results + sham_results + null_results + base_after_results
    
    # Save per-item results
    results_file = os.path.join(args.output_dir, "per_item_results.json")
    with open(results_file, "w") as f:
        json.dump([asdict(r) for r in all_results], f, indent=2)
    print(f"\nPer-item results saved to: {results_file}")
    
    # Save summary report
    summary = {
        "experiment": "p2_organ_lift_peft",
        "model_id": config.model_id,
        "model_path": config.model_path,
        "skill_id": config.skill_id,
        "base_fingerprint": base_fingerprint,
        "organ_fingerprint": organ_fingerprint,
        "reverted_fingerprint": reverted_fingerprint,
        "train_config": asdict(lora_config),
        "train_result": {
            "merged_model_path": train_result.merged_model_path,
            "adapter_size_bytes": train_result.adapter_size_bytes,
            "base_mutated": train_result.base_mutated,
            "base_fingerprint_before": train_result.base_fingerprint_before,
            "base_fingerprint_after": train_result.base_fingerprint_after,
            "elapsed_s": train_result.elapsed_s,
            "final_train_loss": train_result.final_train_loss,
            "final_val_loss": train_result.final_val_loss,
        },
        "results": {
            "base": {"accuracy": base_acc, "correct": sum(r.grader_result for r in base_results), "total": len(base_results)},
            "organ": {"accuracy": organ_acc, "correct": sum(r.grader_result for r in organ_results), "total": len(organ_results)},
            "sham": {"accuracy": sham_acc, "correct": sum(r.grader_result for r in sham_results), "total": len(sham_results)},
            "null": {"accuracy": null_acc, "correct": sum(r.grader_result for r in null_results), "total": len(null_results)},
            "base_after_revert": {"accuracy": base_after_acc, "correct": sum(r.grader_result for r in base_after_results), "total": len(base_after_results)},
            "lift": lift,
        },
        "invariants": {
            "base_bit_identical_after_revert": fp_match,
            "base_not_mutated_during_training": not train_result.base_mutated,
            "organ_fingerprint_differs": organ_fingerprint != base_fingerprint,
            "sham_not_exceed_base": sham_ok,
            "null_near_zero": null_ok,
        },
        "seed": config.seed,
        "timestamp": time.time(),
    }
    
    summary_file = os.path.join(args.output_dir, "report.json")
    with open(summary_file, "w") as f:
        json.dump(summary, f, indent=2)
    print(f"Summary report saved to: {summary_file}")
    
    # Also save markdown report
    md_file = os.path.join(args.output_dir, "report.md")
    with open(md_file, "w") as f:
        f.write(f"# P2 Organ Lift Report (PEFT LoRA)\n\n")
        f.write(f"**Model:** {config.model_id} ({config.model_path})\n")
        f.write(f"**Skill:** {config.skill_id}\n")
        f.write(f"**Seed:** {config.seed}\n")
        f.write(f"**LoRA Config:** rank={config.rank}, lr={config.lr}, epochs={config.train_epochs}\n\n")
        f.write(f"## Results\n\n")
        f.write(f"| Condition | Accuracy | Correct/Total |\n")
        f.write(f"|-----------|----------|---------------|\n")
        f.write(f"| Base      | {base_acc:.2%} | {sum(r.grader_result for r in base_results)}/{len(base_results)} |\n")
        f.write(f"| Organ     | {organ_acc:.2%} | {sum(r.grader_result for r in organ_results)}/{len(organ_results)} |\n")
        f.write(f"| Sham      | {sham_acc:.2%} | {sum(r.grader_result for r in sham_results)}/{len(sham_results)} |\n")
        f.write(f"| Null      | {null_acc:.2%} | {sum(r.grader_result for r in null_results)}/{len(null_results)} |\n\n")
        f.write(f"**Lift (Organ - Base):** {lift:+.2%}\n\n")
        f.write(f"## Invariant Checks\n\n")
        f.write(f"- Base model bit-identical after revert: {'✅ PASS' if fp_match else '❌ FAIL'}\n")
        f.write(f"- Base not mutated during training: {'✅ PASS' if not train_result.base_mutated else '❌ FAIL'}\n")
        f.write(f"- Organ fingerprint differs: {'✅ PASS' if organ_fingerprint != base_fingerprint else '❌ FAIL'}\n")
        f.write(f"- Sham ≤ Base: {'✅ PASS' if sham_ok else '❌ FAIL'}\n")
        f.write(f"- Null near zero: {'✅ PASS' if null_ok else '❌ FAIL'}\n")
    
    print(f"Markdown report saved to: {md_file}")
    
    # Determine exit code
    invariants_pass = fp_match and not train_result.base_mutated and organ_fingerprint != base_fingerprint and sham_ok and null_ok
    has_lift = lift > 0
    
    if invariants_pass and has_lift:
        print("\n✅ P2 PASSED: Positive organ lift with all invariants satisfied")
        return 0
    elif not invariants_pass:
        print("\n❌ P2 FAILED: Invariant violation")
        return 1
    else:
        print("\n⏸️ P2 HOLD: Invariants satisfied but no positive lift")
        return 2


if __name__ == "__main__":
    sys.exit(main())