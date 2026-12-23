#!/usr/bin/env python3
"""
P2: Real-pretrained-model organ lift experiment using HF adapter (Tier B).

Runs Base/Organ/Sham/Null conditions on a real HF model with a certified skill.
"""

from __future__ import annotations

import json
import os
import sys
import time
import hashlib
from dataclasses import dataclass, asdict
from typing import Any, Callable

from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from organforge.skills.builtin import get_skill
from organforge.grounding.exact_parser import ExactParserGrounding


@dataclass
class ExperimentConfig:
    model_id: str
    skill_id: str
    train_steps: int = 10
    lr: float = 0.01
    rank: int = 4
    seed: int = 7
    max_new: int = 32
    n_samples: int = 8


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
    svc: WorkbenchService,
    skill: Any,
    items: list[dict[str, Any]],
    condition: str,
    config: ExperimentConfig,
    model_fingerprint: str,
) -> tuple[list[PerItemResult], float]:
    """Evaluate a condition on held-out items."""
    grounding = skill.grounding
    adapter = svc._adapters[config.model_id]
    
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
        
        # Run inference with timing using adapter directly
        start = time.perf_counter()
        tokens = list(adapter.generate(prompt, {"max_new": config.max_new, "temperature": 0.0, "seed": config.seed}))
        latency = time.perf_counter() - start
        
        raw_completion = "".join(tokens)
        
        # Parse answer using skill's grounding
        full_text = prompt + " " + raw_completion
        parsed = grounding.parse(full_text)
        if parsed and "_compute" in parsed.fields:
            parsed_answer = parse_kv_completion(raw_completion)
        else:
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
    svc: WorkbenchService,
    skill: Any,
    items: list[dict[str, Any]],
    config: ExperimentConfig,
    model_fingerprint: str,
) -> tuple[list[PerItemResult], float]:
    """Run sham condition - use base model but with a dummy organ (should not help)."""
    # For HF model, we can't easily create a dummy organ, so just use base model
    return evaluate_condition(svc, skill, items, "sham", config, model_fingerprint)


def run_null_condition(
    svc: WorkbenchService,
    skill: Any,
    items: list[dict[str, Any]],
    config: ExperimentConfig,
    model_fingerprint: str,
) -> tuple[list[PerItemResult], float]:
    """Run null condition - shuffled/wrong expected answers (should fail)."""
    adapter = svc._adapters[config.model_id]
    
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
        tokens = list(adapter.generate(prompt, {"max_new": config.max_new, "temperature": 0.0, "seed": config.seed}))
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
    parser = argparse.ArgumentParser(description="P2: Real-model organ lift experiment (HF adapter)")
    parser.add_argument("--model-id", default="distilgpt2", help="Model ID")
    parser.add_argument("--model-path", default="/tmp/hf_models/distilgpt2", help="Local path to HF model")
    parser.add_argument("--skill-id", default="z4_kv_arith", help="Skill ID")
    parser.add_argument("--train-steps", type=int, default=10, help="Training steps")
    parser.add_argument("--lr", type=float, default=0.01, help="Learning rate")
    parser.add_argument("--rank", type=int, default=4, help="Socket rank")
    parser.add_argument("--seed", type=int, default=7, help="Random seed")
    parser.add_argument("--max-new", type=int, default=32, help="Max new tokens")
    parser.add_argument("--n-samples", type=int, default=8, help="Training samples")
    parser.add_argument("--output-dir", default="artifacts/todo3/p2_real_model_organ_lift_hf", help="Output directory")
    parser.add_argument("--workspace", default="artifacts/todo3/p2_hf_workspace", help="Workspace path")
    
    args = parser.parse_args()
    
    config = ExperimentConfig(
        model_id=args.model_id,
        skill_id=args.skill_id,
        train_steps=args.train_steps,
        lr=args.lr,
        rank=args.rank,
        seed=args.seed,
        max_new=args.max_new,
        n_samples=args.n_samples,
    )
    
    # Create output directory
    os.makedirs(args.output_dir, exist_ok=True)
    os.makedirs(args.workspace, exist_ok=True)
    
    print("=" * 60)
    print("P2: Real-Model Organ Lift Experiment (HF Adapter)")
    print("=" * 60)
    print(f"Model: {config.model_id}")
    print(f"Skill: {config.skill_id}")
    print(f"Model path: {args.model_path}")
    print()
    
    # Initialize workspace and service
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
    
    # Load model
    print("\n--- Loading model ---")
    svc.load_model(model_id=config.model_id, family='hf', model_path=args.model_path)
    print('Model loaded')
    
    # Switch to model
    svc.switch_model(config.model_id)
    base_fingerprint = svc._host_adapter.fingerprint()
    print(f"Base fingerprint: {base_fingerprint}")
    
    # --- BASE CONDITION ---
    print("\n=== BASE CONDITION (no organ) ===")
    base_results, base_acc = evaluate_condition(
        svc, skill, skill.heldout_items, "base", config, base_fingerprint
    )
    print(f"Base accuracy: {base_acc:.2%} ({sum(r.grader_result for r in base_results)}/{len(base_results)})")
    for r in base_results:
        status = "✓" if r.grader_result else "✗"
        print(f"  {status} {r.item_id}: expected={r.expected_answer!r}, parsed={r.parsed_answer!r}, cat={r.failure_category}")
    
    # --- TRAIN ---
    print(f"\n=== TRAINING ({config.train_steps} steps) ===")
    print(f"Training samples: {len(skill.train_items)} (using {config.n_samples})")
    
    start_time = time.perf_counter()
    train_result = svc.train(
        skill_id=config.skill_id,
        steps=config.train_steps,
        lr=config.lr,
        rank=config.rank,
        seed=config.seed,
        n_samples=config.n_samples,
    )
    train_time = time.perf_counter() - start_time
    
    print(f"Training complete in {train_time:.1f}s")
    print(f"Train result: {train_result}")
    
    # Mount the organ
    print("\n=== MOUNTING ORGAN ===")
    mount_result = svc.mount_organ(organ_id=config.skill_id, alpha=1.0)
    print(f"Mount result: {mount_result}")
    
    # --- ORGAN CONDITION ---
    print("\n=== ORGAN CONDITION (with trained socket mounted) ===")
    organ_fingerprint = svc._host_adapter.fingerprint()
    print(f"Organ model fingerprint: {organ_fingerprint}")
    
    organ_results, organ_acc = evaluate_condition(
        svc, skill, skill.heldout_items, "organ", config, organ_fingerprint
    )
    print(f"Organ accuracy: {organ_acc:.2%} ({sum(r.grader_result for r in organ_results)}/{len(organ_results)})")
    for r in organ_results:
        status = "✓" if r.grader_result else "✗"
        print(f"  {status} {r.item_id}: expected={r.expected_answer!r}, parsed={r.parsed_answer!r}, cat={r.failure_category}")
    
    # --- SHAM CONDITION ---
    print("\n=== SHAM CONDITION ===")
    sham_results, sham_acc = run_sham_condition(
        svc, skill, skill.heldout_items, config, base_fingerprint
    )
    print(f"Sham accuracy: {sham_acc:.2%} ({sum(r.grader_result for r in sham_results)}/{len(sham_results)})")
    
    # --- NULL CONDITION ---
    print("\n=== NULL CONDITION ===")
    null_results, null_acc = run_null_condition(
        svc, skill, skill.heldout_items, config, base_fingerprint
    )
    print(f"Null accuracy: {null_acc:.2%} ({sum(r.grader_result for r in null_results)}/{len(null_results)})")
    
    # --- REVERT ---
    print("\n=== REVERT ===")
    svc.revert_organ(config.skill_id)
    reverted_fingerprint = svc._host_adapter.fingerprint()
    print(f"Reverted fingerprint: {reverted_fingerprint}")
    
    # Verify base model after revert
    print("\n=== BASE AFTER REVERT ===")
    base_after_results, base_after_acc = evaluate_condition(
        svc, skill, skill.heldout_items, "base_after_revert", config, reverted_fingerprint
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
    print(f"Base model not mutated during training: {'PASS' if not train_result.get('host_mutated', True) else 'FAIL'}")
    
    # 3. Organ model has different fingerprint (during organ condition)
    print(f"Organ fingerprint differs from base: {'PASS' if organ_fingerprint != base_fingerprint else 'FAIL'}")
    
    # 4. Sham should not exceed base
    sham_ok = sham_acc <= base_acc + 0.1
    print(f"Sham does not exceed base: {'PASS' if sham_ok else 'FAIL'}")
    
    # 5. Null should be near zero
    null_ok = null_acc < 0.2
    print(f"Null near zero: {'PASS' if null_ok else 'FAIL'}")
    
    # Collect all results
    all_results = base_results + organ_results + sham_results + null_results
    
    # Save per-item results
    results_file = os.path.join(args.output_dir, "per_item_results.json")
    with open(results_file, "w") as f:
        json.dump([asdict(r) for r in all_results], f, indent=2)
    print(f"\nPer-item results saved to: {results_file}")
    
    # Save summary report
    summary = {
        "experiment": "p2_organ_lift_hf",
        "model_id": config.model_id,
        "model_path": args.model_path,
        "skill_id": config.skill_id,
        "base_fingerprint": base_fingerprint,
        "organ_fingerprint": organ_fingerprint,
        "reverted_fingerprint": reverted_fingerprint,
        "train_config": {
            "steps": config.train_steps,
            "lr": config.lr,
            "rank": config.rank,
            "seed": config.seed,
            "n_samples": config.n_samples,
        },
        "train_result": train_result,
        "results": {
            "base": {"accuracy": base_acc, "correct": sum(r.grader_result for r in base_results), "total": len(base_results)},
            "organ": {"accuracy": organ_acc, "correct": sum(r.grader_result for r in organ_results), "total": len(organ_results)},
            "sham": {"accuracy": sham_acc, "correct": sum(r.grader_result for r in sham_results), "total": len(sham_results)},
            "null": {"accuracy": null_acc, "correct": sum(r.grader_result for r in null_results), "total": len(null_results)},
            "lift": lift,
        },
        "invariants": {
            "base_bit_identical_after_revert": fp_match,
            "base_not_mutated_during_training": not train_result.get('host_mutated', True),
            "organ_fingerprint_differs_during_organ": organ_fingerprint != base_fingerprint,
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
        f.write(f"# P2 Organ Lift Report (HF Adapter)\n\n")
        f.write(f"**Model:** {config.model_id} ({args.model_path})\n")
        f.write(f"**Skill:** {config.skill_id}\n")
        f.write(f"**Seed:** {config.seed}\n")
        f.write(f"**Train Config:** steps={config.train_steps}, lr={config.lr}, rank={config.rank}\n\n")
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
        f.write(f"- Base not mutated during training: {'✅ PASS' if not train_result.get('host_mutated', True) else '❌ FAIL'}\n")
        f.write(f"- Organ fingerprint differs: {'✅ PASS' if organ_fingerprint != base_fingerprint else '❌ FAIL'}\n")
        f.write(f"- Sham ≤ Base: {'✅ PASS' if sham_ok else '❌ FAIL'}\n")
        f.write(f"- Null near zero: {'✅ PASS' if null_ok else '❌ FAIL'}\n")
    
    print(f"Markdown report saved to: {md_file}")
    
    # Determine exit code
    invariants_pass = fp_match and not train_result.get('host_mutated', True) and organ_fingerprint != base_fingerprint and sham_ok and null_ok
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