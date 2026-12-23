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
