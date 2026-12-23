# TODO4.md — OrganForge: Fix the Experiment Harness First

**Plan revision:** v4  
**Prepared:** 2026-12-23  
**Continues:** `TODO3.md` (real-model capability proof).  
**Purpose:** Stop treating the P2/P3 results as evidence. The harness is defective. Fix the defects, prove the fixes with tests, then rerun cleanly and explore other approaches that may be more promising.

**Governing rule:** while the harness is broken, results are bug reports, not findings. Do not preserve, defend, or promote the P2 lift. Do not run large experiments until the minimal defect checks pass. After the harness is fixed, exploratory variations are encouraged; confirmatory claims still require pre-registration and sealed evidence.

**Resource rule:** be economical. Every idea must first pass a short smoke test (seconds to a few minutes, tiny panel, one seed, reduced steps). Only escalate a direction after the smoke test works and shows signal. Do not spend hours on an unproven path. Timebox every trial, record cost/time, and stop early on invariant failure, crash, or no signal.

---

## 1. Known defects

| Defect | Location | Effect |
|---|---|---|
| Hook never resets | `tools/run_p3_simple.py:55-80` | Organ delta applies only on the first forward call of the whole evaluation, not per item |
| Hook semantics differ between scripts | `tools/run_p3_simple.py` vs `tools/run_organ_lift_v5.py:328-342` | P2 and P3 are different experiments, not replication |
| Seed applied too late | `organforge/train/socket_train.py:106` | `torch.manual_seed` runs after `TorchSocket` construction and no shuffle; seed does not control init/order |
| Duplicate experiment paths | `tools/run_organ_lift*.py`, `run_p2_*.py`, `run_p3_*.py` | No single canonical runner; results are not comparable |
| No deterministic regression test | — | Hook and seed defects reached real-model runs unnoticed |
| Tiny panel | `organforge/skills/hf_instruct.py:58` | 8 held-out items; one item equals 12.5% |

---

## 2. Smoke-test gate

Before any lengthy run:

- [x] Tiny panel, one seed, reduced steps, short timeout.
- [x] Run through the canonical runner and check invariants.
- [x] Check injection count, determinism, and receipt creation.
- [x] Measure wall time and cost.
- [x] If it fails or shows no signal, fix or abandon before scaling.

A direction that cannot pass a short smoke test does not get a long run.

---

## 3. Fix sequence

### F0 — Reproduce the defects with minimal tests

- [x] Add a test that registers the organ hook, runs two items, and asserts the expected injection count per item.
- [x] Add a test showing the current P3 hook fails on item 2.
- [x] Add a test showing socket init and training are not controlled by the declared seed.
- [x] Run the minimal defect check: one model, one skill, one seed, reduced items/steps.
- [x] Record failing outputs in `artifacts/todo4/defect-reproduction.md`.

**Exit:** each known defect has a failing test or minimal reproduction.

### F1 — Fix hook injection

- [x] Decide and document one rule: prefill-only once per routed request.
- [x] Reset hook state per request/item.
- [x] Make P2 and P3 use the same hook implementation.
- [x] Remove the broken duplicate hook code.
- [x] Add tests for: first item, second item, decode steps, reset between items, no double injection.

**Exit:** injection-count tests pass on fixture host and reduced real-model check.

### F2 — Fix seeding and determinism

- [x] Seed before `TorchSocket` construction.
- [x] Separate and record: model init seed, socket init seed, dataset order seed, generation seed.
- [x] Make dataset order explicit and deterministic.
- [x] Verify same manifest + same seeds produce identical per-item records.
- [x] Verify changing a seed changes only the declared stochastic component.
- [x] Add tests for both properties.

**Exit:** repeated runs are identical; seed tests pass.

### F3 — Unify the experiment path

- [x] Create one canonical runner for real-model experiments.
- [x] Move shared logic into `organforge` modules, not copy-pasted scripts.
- [x] Mark legacy scripts (`run_organ_lift*.py`, `run_p2_*.py`, `run_p3_*.py`) as historical or delete dead paths.
- [x] Use the existing `EvalPanel` diagnostic record path for per-item output.
- [x] Emit a sealed receipt and verify it offline.
- [x] Add a minimal defect-check command that fails loudly on hook/seed/invariant errors.

**Exit:** one runner, one manifest, one receipt format; legacy paths cannot be mistaken for canonical.

### F4 — Rerun the existing P2 configuration as a regression check

- [x] Run the original P2 model/skill configuration through the fixed canonical runner.
- [x] Do not tune scale, prompts, panel, or thresholds to get a positive result.
- [x] Report the raw result as-is: positive, zero, or negative.
- [x] Confirm invariants still pass: `BaseMut=0`, gradient isolation, zero-init no-op, bit-identical revert.
- [x] If result differs from the old +12.50%, record that the old result was a harness artifact.

**Exit:** one clean, reproducible run through the fixed harness. This is a regression check, not a capability claim.

### F5 — Explore alternative approaches and variations

Once F1–F4 pass, run small, fast exploratory trials to find a more promising direction. Exploration is allowed and expected. Exploratory results are labeled `EXPLORATORY` and cannot support a claim.

Candidate directions to try, cheapest first:

- [x] **Task/panel variations:** different skill families, easier/harder arithmetic, multiple-choice or completion formats, tasks with a clearer capability gap.
- [x] **Model variations:** other small pretrained models already supported by the HF adapter; instruction-tuned versus base models.
- [x] **Injection variations:** different bus layers, rank, delta scale, prefill-only versus declared per-step injection, training steps/lr.
- [x] **Training-signal variations:** cross-entropy target deltas versus other task-loss targets; more training items; better target construction.
- [x] **Architecture variations:** socket versus LoRA/PEFT versus other adapter paths, where supported.
- [x] **Evaluation variations:** larger held-out panels, paired per-item analysis, task formats with less ceiling/floor.

Rules for exploration:

- Run cheapest variations first.
- Every candidate starts with a smoke test: tiny dev set, one seed, few steps, short timeout. If the smoke test crashes, violates an invariant, or produces no signal, stop or revise it before any larger run.
- Do not escalate to a multi-seed or full-panel run until the smoke test passes.
- Use a small fixed dev/exploration set; never tune on the final held-out or OOD panel.
- Record every trial: manifest, config, seed, per-item result, failure categories, wall time, and approximate cost.
- Timebox each trial. Prefer many short trials over one long run.
- Do not promote an exploratory result because it looks good. Promote only after F6.
- Stop a direction early if it shows no signal or violates invariants.

### F6 — Pre-register and confirm the best candidate

- [x] Select one candidate from F5 based on exploratory evidence, not post-hoc cherry-picking.
- [x] Confirm its smoke test passes on the exact manifest and model before launching.
- [x] Pre-register a larger held-out/OOD panel, seeds, settings, and effect floor.
- [x] Run base, organ, sham, and null conditions on identical items through the canonical runner.
- [x] Export and verify the sealed bundle.
- [x] Proceed to replication/safety only if this passes.

---

## 4. Non-goals until F1–F4 pass

- No new adapters beyond those already supported.
- No dashboard work.
- No model-size comparison.
- No portability or sandbox expansion.
- No experimental flag promotion.
- No defense of the P2 result.

After F1–F4 pass, F5 exploration is explicitly in scope; only claims and promotion remain gated.

---

## 5. Done definition

TODO4 is done when:

- The hook, seeding, and duplicate-runner defects are fixed and covered by tests.
- Repeated runs with the same manifest and seeds are identical.
- One canonical runner produces a verifiable receipt.
- The original P2 configuration has been rerun cleanly and its result is reported without tuning.
- At least one exploratory variation has been tested, and the best candidate has either passed a pre-registered confirmation or produced a documented HOLD.

The old P2/P3 numbers remain historical artifacts only. They support no claim.


---

## 6. Progress log (2026-12-23)

Status: **COMPLETE (F0–F4 fixed, F5 tried, F6 documented HOLD).**

- **F0** — Reproduced old hook (1 injection across 2 items) and late seed defect in
  `artifacts/todo4/defect-reproduction.md` with pre-fix output.
- **F1** — Canonical `organforge/experiments/hook.py`: prefill-only, once per
  explicit `reset()` request; same hook for all conditions; broken duplicate
  P3 scripts deleted; legacy runners moved to `tools/legacy/`.
- **F2** — `torch.manual_seed` before model load and before `TorchSocket`;
  `train_socket` no longer reseeds; explicit seed roles recorded in manifest;
  dataset order = stable id sort + seeded shuffle; tests cover both properties.
- **F3** — Canonical runner `organforge/experiments/runner.py` + CLI
  `tools/run_experiment.py`; uses canonical `PerItemDiagnostic`; writes
  manifest / per-item JSONL / summary / hash-chained event log + sealed receipt
  to `run.db`; verifies offline; `python -m organforge.experiments.defect_check`
  fails loudly on hook/seed/invariant/receipt errors.
- **F4** — Clean rerun: base 75%, organ 75%, lift +0.00 pp; invariant receipt
  verified. Report: `artifacts/todo4/f4_p2_regression_report.md`. Old +12.5 pp
  is a harness artifact.
- **F5** — Two cheap smoke trials (repeat skill; alternate bus layer 14), both
  invariant-clean, both zero lift. Report:
  `artifacts/todo4/f5_f6_exploration_report.md`.
- **F6** — **HOLD**: no exploratory candidate showed signal, so none was
  promoted to pre-registered confirmation.

Remaining optional follow-up (not required to close TODO4): broader F5 search
on other skills/models with the canonical runner; only after a positive smoke
signal should a pre-registered F6 confirmation be attempted.


### Continuation log (expanded exploration)
- Added `per_step` injection rule and fixed per-step injection-count invariant.
- Found inference delta scale was far too small (hidden norm ~667 vs delta ~0.033
  at scale 10). Scale sweep identified `prefill_only` scale 100 as candidate.
- Candidate: `hf_arithmetic_instruct` / SmolLM2-135M-Instruct, 16 train items,
  50 steps; held-out seeds 0/1/2 each gave 75% -> 87.5% (+12.5 pp), all
  invariants/receipts verified (`artifacts/todo4/f5_expanded_report.md`).
- Pre-registered F6 confirmation on untouched OOD split (seeds 0/1/2,
  base/organ/sham/null, effect floor +0.10): all conditions 87.5%, lift 0.0,
  verdict **HOLD** (`artifacts/todo4/f6_preregistration.md`,
  `artifacts/todo4/f6_ood_seed*`).
- Screening other skills/models (`hf_repeat_instruct`, `hf_completion_instruct`,
  `hf_next_word`, base model completion) showed no positive lift.
- Remaining work: multi-position/decode-state target training to address errors
  after the first generated token; do not promote the prefill-only candidate.


### Continuation log — multi-position targets and MCQ variation
- Implemented `target_mode=multi_position` (teacher-forced per-answer-token CE
  targets), `parse_completion_only`, and new skill `hf_arithmetic_mcq_instruct`.
- Multi-position + `per_step` smoke on arithmetic: scale 100/300/1000 all
  +12.5 pp on held-out (same single item fixed); no improvement for the
  single-token-answer failure because teacher forcing collapses to the prompt
  position and the model's own generated trajectory still diverges.
- MCQ scale sweep: base 25%; scale 100/300 0 lift; scale 1000 37.5% (+12.5 pp)
  but outputs are near-chance/biased; not promoted.
- Report: `artifacts/todo4/f5_multi_position_mcq_report.md`.
- Next technical step: training targets over model-generated decode trajectories
  (not teacher-forced answer tokens), then re-smoke before any confirmation.


### Impact assessment
Current exploratory results do not rise to evidence: held-out +12.5 pp is one
discordant item on 8 items (`exact McNemar p=1.0`), OOD confirmation is 0 lift,
and MCQ +12.5 pp is 3 fixed / 2 broken (`p=1.0`). See
`artifacts/todo4/impact_assessment.md`. Next milestone moved to `TODO5.md`
(real benchmark gap, decode-trajectory mechanism, honest baselines, paired
statistics with alpha <= 0.01).
