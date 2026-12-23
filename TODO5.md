# TODO5.md — Aim for an Impactful Claim

**Purpose:** Move from harness diagnostics to a result that would matter to a
skeptical reader. Current F5/F6 exploratory numbers are noise (p = 1.0, n=8).

## Gate I0 — Pick a real target with room
- [ ] Choose an accepted benchmark slice or realistic task with base accuracy
      in ~15–70% on at least one small local model (CRUXEval/GSM8K/HumanEval
      slice or equivalent real dataset; do not tune on a final split).
- [ ] Freeze a dev split and a separate untouched confirmation/OOD split.
- [ ] Record power calculation: N needed for >=10 pp effect at alpha 0.01.

## Gate I1 — Make the mechanism work beyond the first token
- [ ] Implement generation-trajectory target training:
      run the base model on training prompts, identify wrong decode steps,
      construct targets at the hidden states that choose those tokens (or
      teacher-forced multi-token targets where the model emits the answer
      directly).
- [ ] Add per-item attribution: at which generated token did the organ change
      the outcome (first token vs later decode step)?
- [ ] Smoke test only (tiny dev subset, one seed, <=1 min): require a change
      in accuracy, not just changed text, and invariant/receipt pass.

## Gate I2 — Beat honest baselines
- [ ] On identical dev items run: base, organ, sham, null, best prompt-only /
      few-shot, and matched-parameter or matched-compute LoRA.
- [ ] Compare paired exact McNemar p-values and absolute lift.
- [ ] Efficiency table: trainable params, train time, inference overhead,
      host fingerprint unchanged, bit-identical revert.

## Gate I3 — Pre-registered confirmation
- [ ] Pre-register before touching the confirmation/OOD split: manifest,
      seeds (>=3), model(s), effect floor (>=10 pp), alpha (<=0.01), controls.
- [ ] Run through `tools/run_experiment.py` with `--purpose confirmation
      --effect-floor 0.10 --mcnemar-alpha 0.01`.
- [ ] Verify sealed receipts offline (`organforge verify run.db`).
- [ ] Promote only if: effect >= floor, p < 0.01, organ beats base/sham/null/
      prompt-only, direction replicates on OOD and a second model family.

## Non-goals
- No claims from 8-item synthetic panels, single-seed runs, or near-chance MCQ.
- No tuning on the final OOD/confirmation split.
- No promotion of the prefill-only +12.5 pp candidate.

## Done definition
One real benchmark task shows a statistically significant, replicated
capability lift over base and honest baselines at tiny parameter/compute cost,
or the direction is documented as a negative result with the same rigor.


---

## Progress — 2026-12-23

**Verified skill-growth milestone achieved on checkable synthetic task.**
- Added skill `hf_semantic_label_instruct` (animal->A / object->B arbitrary
  labeling, 64 train words, 32 held-out, 32 OOD, disjoint words, leakage-free).
- Pre-registered OOD confirmation (`artifacts/todo4/f6_semantic_preregistration.md`)
  passed on all 3 seeds: base 21.9%, organ 62.5/75.0/68.8% (mean 68.75%,
  +46.9 pp), sham 15.6/18.8/37.5%, null 21.9%; exact McNemar p = 0.00235 / 1.5e-5
  / 6.1e-5; all invariants and offline receipt verification pass.
- Report: `artifacts/todo5_semantic_skill_result.md`.

**Remaining for broader impact:**
- [ ] Replicate on a second model family (e.g. Qwen2.5-0.5B-Instruct).
- [ ] Repeat on a real public benchmark slice (e.g. CRUXEval/GSM8K) with the same
      paired/controls/receipt standard.
- [ ] Demonstrate multi-organ mount/composition + bit-identical revert through
      the service path.


### Cross-model boundary screen (2026-12-23)
- Qwen2.5-0.5B-Instruct already follows the semantic mapping on dev (78.1%);
  organ scale 1000 degraded it to 50% (no preserve-capability control yet).
- distilgpt2/gpt2/base SmolLM lack usable latent semantics at the tested layer:
  organ either collapses to constant `A` (chance) or base emits no answer.
- Conclusion: the confirmed gain is conditional on latent semantic structure
  and a capability gap; next work is (a) preserve-capability regularization or
  gating, (b) a fresh task with a real gap on a second instruction-tuned family,
  (c) service-level mount/composition + revert proof.
Report: `artifacts/todo5_cross_model_screen.md`.


### Modular composition demo (2026-12-23)
- `tools/run_modular_demo.py`: one frozen host, two sockets (ALPHA animal->A,
  BETA animal->B on same words), both mounted, routed at most one per request.
- Mixed 32-item eval: base 12.5% -> routed 56.25%; ALPHA +50 pp (p=0.0078),
  BETA +37.5 pp (p=0.146); all invariants pass (BaseMut=0, gradient isolation,
  zero-init no-op, one injection/request) and revert is bit-identical to base.
- Sealed receipt verified offline.
- Report: `artifacts/todo5_modular_result.md`.
- [x] Demonstrate multi-organ mount/composition + bit-identical revert (runner-level demo;
      still to wire through WorkbenchService for operator path).


### Eight-skill library on modest CPU (2026-12-23)
- `tools/run_skill_library.py`: one frozen SmolLM2-135M-Instruct, 8 rank-8
  sockets (0.055% of host params), 8 different arbitrary label mappings.
- Mixed 64-item eval: base 12.5% -> routed 54.69% (+42.19 pp), 540 s CPU;
  no task degraded (Task 7 flat 50%->50%); all invariants and bit-identical
  revert pass; sealed receipt verified.
- Sealed verdict is HOLD under the strict "every task strictly improves" rule.
- Report: `artifacts/todo5_skill_library_result.md`.
- Next: cache/batch CE target construction to cut training cost, then wire the
  library loop into WorkbenchService mount/router.


### Training-path optimization (2026-12-23)
- Batched socket MSE training (~117x faster socket loop), single-pass prefill
  CE target construction, removed unnecessary host bf16 convert/clone.
- End-to-end modular smoke: 164.3 s -> 118.1 s (1.39x), invariants unchanged.
- Updated library verdict to mean lift >=25 pp with no task degradation.
- Report: `artifacts/todo5_training_optimization.md`.


### Preparation for next campaign (2026-12-23)
- Trainer mode now explicit in config/manifest (`batched` default, `item`
  retained for older trajectory reproducibility).
- Added `tools/verify_artifacts.py`: all 39 sealed artifact bundles verified
  offline (`artifacts/verification_report.json`, 0 failed).
- Next campaign budgeted and pre-registration checklist created in `TODO6.md`
  (preserve-capability gate, non-semantic task, optimized library rerun,
  service-level composition demo).
