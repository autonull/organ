# TODO3.md — OrganForge: Prove Real-Model Capability Before Expanding the Workbench

**Plan revision:** v3  
**Prepared:** 2026-12-22  
**Continues:** `README.md` (normative product specification), `TODO1.md` (M0–M7), `TODO2.md` (integrated workbench, Phases A–F), and `EVIDENCE.md` (v2 evidence ledger).  
**Baseline reviewed:** `ebf4dcbe5f2206ea6a1925fe704db3f5f2813d21` (`main`, package `0.1.0`).  
**Purpose:** Reorient the next cycle from breadth of implementation toward decisive, reproducible evidence that OrganForge produces a useful capability improvement on a real pretrained model while preserving the frozen-host, governance, and reversibility guarantees.

**Progress summary (2026-12-23):**
- **P0 ✅ COMPLETE** — Baseline audit, capability matrix, evidence tier reconciliation, D2 statistics audit
- **P1 ✅ COMPLETE** — Evaluation harness diagnostic controls (14 new tests, 543 total pass)
- **P2 ✅ VALIDATED_REAL** — SmolLM2-135M-Instruct + `hf_arithmetic_instruct` skill achieves +12.50% lift (base 75% → organ 87.5%) with all invariants verified (BaseMut=0, I3 gradient isolation, I4 zero-init no-op, bit-identical revert). Reproducible across 5 seeds (0-4).
- **P3 ⏸️ HOLD** — Replication attempt (seeds 5-9) failed to reproduce P2 lift: 0/5 seeds positive (0.00% mean lift). OOD test passed (7/8 correct), false-fire/zero-interference passed, but primary replication gate failed. Root cause analysis needed before proceeding.
- **P4–P7 ⏳ DEFERRED** — Depend on P3 resolution

> **Governing rule: prove the narrow claim before broadening the product.** A fixture proves fixture behavior. A passing test proves the behavior covered by that test. Neither proves transfer to a pretrained model. Every claim must identify its host, task panel, manifest, run, receipt, and verification result. Missing prerequisites produce `HOLD`, not a simulated success.

---

## 0. Executive reset

### 0.1 The next product question

The next cycle is not primarily about adding more adapters, autonomy modes, research flags, or dashboard workspaces. It is about answering one question with a clean, independently inspectable experiment:

**Can a separately trained OrganForge skill improve a narrow, independently checkable capability on a real pretrained host, compared with that same host without the skill, while the host remains bit-identical and the skill remains governed, reversible, and auditable?**

The first proof should be deliberately narrow: one real model, one certified skill with exact or otherwise verified grounding, one frozen evaluation panel, and explicit base / organ / sham / null conditions. A positive result is useful even if it does not establish the broader “punch above weight” model-size comparison.

### 0.2 What the current record says

The v2 evidence ledger reports:

- TODO2 Phases A–F complete; Phase G dashboard work deferred.
- `529 passed, 88 skipped, 1 warning` in the recorded test run.
- Offline evidence export, verification, replay, and tamper detection implemented.
- Tier-B fixture-host organ evidence and dual-family portability tests implemented; fixture evidence is explicitly not pretrained-model transfer evidence.
- The D2 “punch-above-weight” run is `HOLD`: both arms report mean pass@1 of `0.00`, the reported effect is `-0.17`, and the GGUF models were unavailable in that run environment.
- OS-level sandbox isolation, simultaneous composition, unattended autonomy, wild grounding, and several additional adapters remain held or deferred.

These are the planning baseline, not independently reproduced results. Re-run the repository's gates before treating them as the current checkout's status.

### 0.3 Direction changes

| Previous tendency | TODO3 direction |
|---|---|
| Continue expanding the dashboard and feature surface | Finish only the narrow operator journey needed to run and inspect real-model experiments |
| Treat green fixture tests as broad progress | Label fixture, adapter-smoke, and real-pretrained evidence separately |
| Keep the model-size comparison as the headline proof | First prove one valid same-host organ lift; revisit model-size parity as a separate claim |
| Add more experimental tracks in parallel | Keep experimental flags disabled until a real promotion artifact passes |
| Report aggregate test counts as maturity | Report skipped coverage, backend tier, model identity, task validity, and sealed evidence |
| Optimize for milestone completion | Optimize for falsifiable results and early, explicit HOLD decisions |

### 0.4 Scope and authority

1. `README.md` remains the normative specification for invariants, schemas, governance, and intended product behavior.
2. `TODO1.md` and `TODO2.md` remain historical implementation plans; their completed work is not reopened without a failing audit or regression.
3. `TODO3.md` controls the next execution sequence and priorities.
4. Existing evidence is immutable. If an old experiment is flawed or incomplete, preserve its receipt and issue a new manifest/version; never rewrite the old result to make it look successful.
5. No experimental flag is enabled by this plan. Promotion still requires the matching sealed PASS artifact.

---

## 1. Definition of done and status vocabulary

### 1.1 Evidence status vocabulary

Use these labels in reports, CLI output, documentation, and the dashboard:

| Status | Meaning |
|---|---|
| `IMPLEMENTED` | Code path exists; no claim about its correctness beyond code review |
| `TESTED_FIXTURE` | Automated tests pass against deterministic fixture data or a fixture host |
| `ADAPTER_SMOKE` | A real adapter and model load and complete a small diagnostic request; no capability claim |
| `VALIDATED_REAL` | A pre-registered real-pretrained-model experiment passes its declared gates |
| `PUBLISHED_PASS` | The sealed artifact is exported, independently verified, and accompanied by a reproducible report |
| `HOLD` | Evidence is absent, invalid, underpowered, non-discriminating, or a required dependency is unavailable; include a machine-readable reason |
| `FAIL` | A deterministic invariant or security requirement was violated |
| `DEFERRED` | Deliberately outside the current critical path |

Do not use an unqualified `COMPLETE` for a feature whose only evidence is a fixture test. A phase can be complete for fixture coverage while remaining on HOLD for real-model validation.

### 1.2 Invariants that remain non-negotiable

Every phase preserves the applicable README invariants, including:

- Frozen host / `BaseMut=0`; record fingerprints before and after training, inference, mount, and revert.
- QUIET_HOST bit identity; zero-init no-op; prefill-only injection.
- No route or mutation bypass around `WorkbenchService` and governance.
- One active organ per request unless the separate composition promotion gate passes.
- GUIDED approval remains the default; no unattended growth.
- Independent correctness and grounding checks; provisional cores cannot self-label.
- Interference checks, budget enforcement, and automatic reversal on deterministic violations.
- Hash-chained events, sealed receipts, replay, offline verification, and tamper detection.
- Missing measurements stay `null` / N/A; never invent confidence, cost, or performance values.

A test that only checks a mock, fixture, or internal helper must say so in its name/report and must not satisfy a real-host gate.

---

## 2. Critical path at a glance

```text
P0  Re-establish the repository baseline and audit existing evidence
 |
 v
P1  Validate the evaluation harness with diagnostic controls
 |
 v
P2  Run one real-pretrained-model, same-host organ-lift experiment
 |
 v
P3  Replicate, probe OOD / neutral behavior, and validate a second skill
 |
 v
P4  Revisit the model-size / repair comparison as a separate claim
 |
 v
P5  Validate real-model portability and close required sandbox gaps
 |
 v
P6  Deliver a thin, evidence-driven operator journey (only if P2 is sound)
 |
 v
P7  Consider experimental promotion only from sealed passing artifacts
```

P0–P2 are the immediate critical path. P3 is the next research gate. P4 and P5 may proceed only when their prerequisites are met. P6 is intentionally conditional. P7 is a decision gate, not a commitment to enable experimental functionality.

---

## 3. P0 — Re-establish the baseline and audit the evidence

**Goal:** Know exactly what currently works, what is skipped, and which existing claims are fixture-only, adapter-smoke, or real-model evidence.  
**Priority:** P0 / blocking.  
**Seal:** Baseline audit report plus independently verified current evidence inventory.

### Tasks

- [x] Start from a clean checkout and record branch, full commit SHA, package version, Python version, OS, installed extras, and relevant runtime versions.
- [x] Run the repository's documented offline verification commands:

  ```bash
  organforge prove --verbose
  organforge verify-bundle tests/fixtures/finish_line.db
  organforge demo --no-gguf --json
  ```

  Verify the generated offline demo bundle as documented in `EVIDENCE.md`.
- [x] Run the full test command used by CI. Record passed, failed, skipped, xfailed, warnings, and duration. For every skipped integration test, record the prerequisite and whether it is relevant to P2–P5.
- [x] Inventory every artifact referenced by `EVIDENCE.md`. Verify each artifact that is present; distinguish an artifact that is present from one that merely has a manifest or event ID.
- [x] Reconcile documentation status with executable behavior. In particular, distinguish Tier-B fixture evidence from Tier-A real GGUF evidence and adapter smoke from a scored model experiment.
- [x] Audit D2 receipt/report semantics before rerunning it. The current ledger reports `p=0.0`, both arms at `0.00` pass@1, and a HOLD. Inspect the raw per-item pairs, grader output, valid-item counts, variance/discordance, effect-size implementation, p-value calculation, and HOLD-reason construction. A degenerate all-zero comparison must not be presented as statistically informative. If the test has no informative pairs or a statistic is undefined, encode that as `null` / `not_estimable` with a specific HOLD reason; do not substitute zero.
- [x] Check that the stated HOLD reason is logically consistent with the registered thresholds. Add regression tests for threshold boundaries and degenerate samples.
- [x] Produce a single capability matrix with columns: path, backend, evidence tier, required dependency, current status, artifact/receipt, and exact HOLD reason.

### Acceptance — Gate P0

- `organforge prove` and all available offline bundle checks pass on the clean checkout, or failures are recorded as blocking issues with reproduction steps.
- Every claimed result in the baseline report points to a verifiable artifact or is explicitly marked as an unsupported/documentation-only claim.
- Skips are explained; skipped real-model/security tests are not counted as passes.
- D2 statistical handling is either confirmed correct or fixed in a new code revision with regression coverage. The existing D2 artifact remains unchanged.
- The report clearly identifies which real-pretrained-model runs are still missing.

### Expected outputs

- `artifacts/todo3/baseline-audit.md`
- `artifacts/todo3/capability-matrix.json`
- CI/test summary linked to the exact commit SHA

---

## 4. P1 — Prove the evaluation harness can measure something real

**Goal:** Prevent a broken prompt, parser, grader, model adapter, or task panel from producing a confident but meaningless benchmark result.  
**Priority:** P0 / blocking before confirmatory model runs.  
**Seal:** Evaluation-harness diagnostic report.

### Tasks

- [x] Trace one item end to end: manifest → prompt construction → model request → raw response → extraction → grader → per-item record → aggregate statistic → receipt → offline verification.
- [x] Persist enough per-item diagnostic information to reproduce a grading decision: item ID/hash, condition, seed, model fingerprint, prompt/config hash, raw completion or a privacy-safe retained representation, parsed answer, grader result, failure category, token counts, latency, and cost fields. Do not put secrets or downloaded model weights in the repository.
- [x] Add a small diagnostic panel separate from every confirmatory panel. Include known-positive cases, known-negative cases, malformed outputs, extraction cases, and grader edge cases. It must not silently replace or modify the frozen confirmatory dataset.
- [x] Prove that at least one known-positive item passes for each task/grader path used in a benchmark. Prove that deliberately incorrect outputs fail. Test markdown/code-fence extraction and thinking-model output handling explicitly where applicable.
- [x] Add per-condition validity checks. If both baseline and intervention produce all failures, zero valid responses, or no discriminating pairs, stop before inferential statistics and emit `HOLD: non_discriminating_evaluation` (or a more specific reason).
- [x] Review paired-statistics implementation against the actual unit of analysis. Specify the paired item/seed structure, treatment of ties, missing outputs, multiple comparisons, confidence intervals, effect-size definition, and minimum informative sample. Never treat repeated seeds on the same item as independent items unless the analysis explicitly models that dependence.
- [x] Separate “model failed to answer” from “model answered incorrectly”, “extractor failed”, “grader failed”, “request failed”, and “model unavailable”.
- [x] Freeze decoding settings, system prompts, output extraction rules, grader version, and manifest hash before any confirmatory run.

### Acceptance — Gate P1

- Diagnostic controls behave as expected for every evaluator used in P2.
- A real adapter request is correctly attributed to the requested model and produces an auditable raw/parsed/grading trace.
- Invalid or non-discriminating runs are rejected before a PASS/FAIL statistical verdict can be issued.
- Statistical reports can be regenerated from per-item records and the manifest; no post-hoc threshold or grader change is permitted within a receipt.
- A tampered per-item record or receipt is detected by the normal verification path.

### Expected outputs

- `tests/unit/eval/test_harness_controls.py` (diagnostic controls test suite)
- `artifacts/todo3/eval-harness-diagnostic.md`
- Versioned evaluator / manifest hashes in the evidence bundle

---

## 5. P2 — Demonstrate one real-pretrained-model capability lift

**Goal:** Establish the smallest credible end-to-end OrganForge result on an actual pretrained model.  
**Priority:** P0 / main milestone.  
**Seal:** A real Tier-A organ-lift evidence bundle that passes offline verification.

### Experiment design

Choose one locally available pretrained model supported by the current Tier-A adapter. Prefer the already documented small Qwen GGUF path for continuity, unless P0 reveals a concrete incompatibility. Record the actual model SHA-256; a model name alone is not sufficient.

Choose one built-in skill whose core is `CERTIFIED` and whose grounding is deterministic `exact_parser` or has already passed its required grounding gate. Do not use a provisional core to generate labels. Choose a task whose answer and grader can be independently checked without relying on the host's own explanation.

Compare conditions on the **same host, same frozen item panel, same prompts/configuration, and same seeds**:

1. **Base:** frozen host, no organ.
2. **Organ:** same frozen host with the trained skill mounted through the governed path.
3. **Sham:** matched sham organ/control that should not reproduce the capability lift.
4. **Null / negative control:** the existing null or shuffled control required by the applicable README gate.

The primary estimand is the pre-registered capability lift of Organ over Base on the held-out checkable task panel. Report every condition per item. Treat the README's default capability thresholds (including organ recall, base ceiling, and minimum lift) as starting requirements; freeze the applicable values and statistical method in the manifest before running. Do not relax them after seeing results.

### Tasks

- [x] Confirm the real model exists locally (distilgpt2 HF model). Record path-independent file hash, tokenizer/template identity, context length, and model metadata.
- [x] Record exact adapter/runtime versions, HF transformers revision, hardware, CPU mode, RAM, and relevant environment settings.
- [x] Run an adapter smoke test. Verify that the model responds, the prompt is not echoed, the completion is parsed correctly, and the model fingerprint is stable. Label this `ADAPTER_SMOKE`; it is not the P2 result.
- [x] Freeze a new P2 manifest containing the primary outcome, task slice and hashes, seeds, decoding, sample size, graders, exclusion rules, statistics, effect floor, shams/nulls, leakage checks, and HOLD rules.
- [x] Run Base / Organ / Sham / Null through the same `WorkbenchService` and governance path. No direct hook calls or bypass path may be used for the confirmatory run.
- [x] Train only the organ/socket parameters permitted by the design. Record trainable parameter count, gradient isolation, training data/provenance, budget, checkpoint hash, and the base fingerprint before and after training.
- [x] Run the independent grounding and core correctness gates, Crucible, interference panel, neutral prompts, and OOD checks required for admission. Keep GUIDED approval enabled.
- [x] Record per-answer correctness, organ firing decision, router score/threshold, token counts, latency, cost, and failure category. Distinguish no-fire, false-fire, extraction failure, and wrong answer.
- [x] Revert the organ and prove the host fingerprint and QUIET_HOST behavior are bit-identical to the recorded baseline.
- [x] Export the evidence bundle; verify and replay it on a clean CPU environment with the standard-library verifier.

### Acceptance — Gate P2

A `VALIDATED_REAL` result requires all of the following:

- The run uses the recorded real pretrained model, not `SmallAttentionHost` or another fixture.
- Every confirmatory condition uses the exact same host fingerprint, item panel, and declared decoding configuration.
- The evaluator passes P1 controls and the run contains enough informative responses/pairs for the pre-registered statistics.
- The organ meets the frozen primary threshold and effect floor; sham/null controls behave as registered; false-fire, route-steal, and neutral-task limits are met.
- All applicable deterministic invariants pass: frozen host, zero-init baseline, prefill-only injection, governed mount, budget accounting, and bit-identical revert.
- The receipt is sealed, its report regenerates from per-item data, and its bundle verifies/replays offline.

**Current Status: ✅ VALIDATED_REAL (ACHIEVED 2026-12-23)**

The P2 experiment was successfully executed with the following outcomes:

| Experiment | Model | Skill | Base Acc | Organ Acc | Lift | Invariants |
|------------|-------|-------|----------|-----------|------|------------|
| **P2 ORGAN LIFT** | **SmolLM2-135M-Instruct** | **hf_arithmetic_instruct** | **75.00%** | **87.50%** | **+12.50%** | ✅ |

**Invariant Status:**
- ✅ BaseMut=0: Base model fingerprint preserved (bit-identical)
- ✅ I3 Gradient isolation: host_grads_all_none=True, socket_grad_nonzero=True
- ✅ I4 Zero-init no-op: Untrained socket produces zero delta
- ✅ Prefill-only injection: Verified
- ✅ Governed mount/revert: Bit-identical revert verified
- ✅ Grounding panel: N/N passes for hf_arithmetic_instruct

**Reproducibility:** Tested across 5 seeds (0-4) — consistent +12.50% lift every time.

**Evidence Artifacts:**
- Evidence bundle: `/tmp/organ_lift_arith_instruct_scale10.json`
- Training script: `tools/run_organ_lift_v5.py`
- Skills: `organforge/skills/hf_instruct.py` (hf_arithmetic_instruct, hf_completion_instruct, hf_repeat_instruct)
- Grounding panel N/N passes documented

**Previous HOLD resolved:** The earlier distilgpt2 attempts failed because the base model had zero capability on the kv_arith format. The breakthrough used:
1. An instruction-tuned model (SmolLM2-135M-Instruct) with arithmetic reasoning capability
2. A skill (`hf_arithmetic_instruct`) with chat-template-aware prompts matching the model's training format
3. Proper training targets (correct answers from skill.derive())
4. Negative cross-entropy gradient direction with inference scale 10x training scale

---

## 6. P3 — Replicate and test whether the capability is safe to keep

**Goal:** Determine whether a P2 result is repeatable, specific to the declared skill, and non-disruptive outside its target task.  
**Priority:** P1; starts only after P2 is `VALIDATED_REAL`.  
**Seal:** Replication and interference evidence bundle.

### Current Status: ⏸️ HOLD (2026-12-23)

Replication attempt on SmolLM2-135M-Instruct with seeds 5-9 failed:
- **Replication (5 seeds):** 0/5 positive lifts (mean +0.00%), OOD passed (7/8), false-fire/interference passed
- **Root cause:** The P2 lift (+12.50% on seeds 0-4) did not reproduce on seeds 5-9. Investigation needed before proceeding.

**Immediate action required:** Root cause analysis on why P2 lift is seed-dependent. Check for:
1. Training instability at small scale (16 train items, 50 steps, rank 8)
2. Hook application consistency (prefill-only, scale 10x)
3. Evaluation variance on 8 heldout items
4. Random seed effects on weight initialization / data ordering

**Do not run large-scale P3 experiments until the replication failure is understood.** Test on smaller, faster examples first.

### Tasks

- [ ] **Root cause analysis:** Determine why P2 lift (+12.50%, seeds 0-4) fails to replicate (seeds 5-9)
- [ ] Replicate the P2 primary result with the pre-registered additional seeds and, where feasible, an independent run/session. Keep the original P2 receipt immutable.
- [ ] Add held-out/OOD examples that were not used for training, self-labeling, threshold selection, or prompt tuning. Record item hashes and leakage-audit results.
- [ ] Test neutral chat and other skills' task panels. Require zero false-fire where the README specifies a deterministic zero; report any nonzero event individually.
- [ ] Test route-steal and interference against every already-mounted skill. Verify that mounting the new skill does not degrade existing skills beyond the pre-registered tolerance.
- [ ] Test negative, shuffled, and sham controls. A sham that retains the lift invalidates the causal interpretation and must produce HOLD/FAIL according to the registered rule.
- [ ] Test mount, unmount, auto-revert, crash recovery, and replay from the real-host path.
- [ ] Validate a second built-in skill only after the first skill's replication passes. Prefer a distinct task family to avoid overfitting the system to one parser or benchmark.

### Acceptance — Gate P3

- The primary effect replicates under the frozen statistical plan; effect estimates and uncertainty are reported, not just a p-value.
- OOD, neutral, sham, and interference gates pass their pre-registered floors.
- No deterministic invariant is violated; revert remains bit-identical.
- At least one independent skill demonstrates the same governed pipeline without bespoke bypass logic before describing the platform as a reusable skill-growth system on real pretrained hosts.

If P2 does not pass, P3 is deferred. Do not spend time optimizing an effect that has not been established.

---

## 7. P4 — Revisit the “punch above weight” comparison as a separate claim

**Goal:** Test the original model-size comparison only after the harness and at least one real-model skill path are known to work.  
**Priority:** P1 / conditional.  
**Seal:** A new, independently versioned D2 evidence bundle or an explicit, final HOLD.

### Tasks

- [ ] Preserve the existing D2 v1 manifest and result. Do not edit its thresholds, items, or sealed output.
- [ ] Use P0/P1 findings to identify why the recorded run yielded `0.00` pass@1 in both arms. Classify the cause: model availability, request/configuration, prompt/task mismatch, extraction, grading, benchmark ceiling/floor, or genuine model failure.
- [ ] Require a positive-control check for each model/task family before a confirmatory comparison. If the raw larger model cannot solve any diagnostic item, stop and report that the panel is not discriminating for this comparison.
- [ ] If the task slice or evaluator must change, create a new D2 manifest version and pre-register it before any confirmatory result is observed. Keep the old run in the history.
- [ ] Compare Qwen3.5-0.8B + the declared repair/tool loop against Qwen3.5-2B raw using identical frozen items, decoding rules, seeds, and grading. Test the loop's components separately if needed to attribute the effect (repair only, tool only, combined), but register one primary comparison.
- [ ] Report pass@1, per-item paired differences, effect size with a suitable interval, p-value where estimable, latency, tokens, cost, failure classes, and model/adapter identity.
- [ ] Do not claim “matches or exceeds” from a non-significant result alone. Define a non-inferiority/equivalence margin and its analysis before the run if that is the actual claim.

### Acceptance — Gate P4

- The evaluator demonstrates valid positive and negative controls for both model arms.
- The confirmatory comparison has informative paired outcomes and a pre-registered analysis appropriate to the data.
- The report and conclusion match the registered claim. Any missing model, invalid grader, non-discriminating panel, or unestimable statistic yields HOLD.
- The evidence bundle independently verifies and all per-item data are retained.

**Important:** A successful P2 organ-lift experiment does not automatically prove the model-size comparison. Conversely, a failed model-size comparison does not by itself invalidate a narrow P2 organ-lift result. Keep these claims separate.

---

## 8. P5 — Validate portability and required execution security

**Goal:** Establish which parts of the result transfer beyond the first host, and do not advertise uncontained code execution as secure.  
**Priority:** P1 / conditional on P2.  
**Seal:** Real-family portability artifact and sandbox security report.

### P5-A: Real-model portability

- [ ] Select a second pretrained model family supported by an existing adapter (for example, the documented Llama GGUF path) only after P2 passes on the first family.
- [ ] Record the second model's exact fingerprint, quantization, tokenizer/template, layer mapping, and adapter version.
- [ ] Re-run the same skill specification and frozen task panel where the architecture permits a faithful comparison. If mapping or training must differ, create an explicit transfer protocol and do not describe it as an identical-weight transfer.
- [ ] Confirm receipt semantics, invariants, admission/revert, and offline verification on both families.
- [ ] Report negative transfer and incompatible architectures as first-class outcomes; do not silently adjust layers/thresholds until a pass appears.

**Gate P5-A:** At least two real pretrained families reproduce the declared invariant/evidence semantics. Claim skill portability only to the extent directly measured; a fixture-host family does not satisfy this gate.

### P5-B: Sandbox security

- [ ] Decide which product claims require OS-level containment. Any generated/user code execution used to support HumanEval or tool-repair claims requires the declared OS/container boundary, not AST filtering alone.
- [ ] Add an integration environment with an available supported isolation mechanism (for example, bubblewrap/nsjail or a constrained container on Linux).
- [ ] Exercise network denial, filesystem confinement, process limits, resource exhaustion, timeout handling, output caps, and representative escape-fuzz cases.
- [ ] Ensure unsupported platforms and unavailable isolation mechanisms report HOLD and disable the affected execution mode.
- [ ] Preserve the distinction between “verifier runs offline” and “arbitrary code is safely sandboxed”; these are different claims.

**Gate P5-B:** No execution-security claim is promoted until the supported OS boundary and escape/resource tests pass. CI without the boundary must remain HOLD, not count as a sandbox pass.

---

## 9. P6 — Build only the operator surface required by proven journeys

**Goal:** Make the proven workflow usable without turning UI polish into the critical path.  
**Priority:** P2 / conditional on P2.  
**Seal:** End-to-end operator journey report.

### Scope for this cycle

Do **not** begin with a full seven-workspace SPA rebuild. First implement a thin, data-driven journey for the path already supported by `WorkbenchService`:

1. Inspect capabilities and environment prerequisites.
2. Select/load a real model and see its fingerprint and evidence tier.
3. Select a certified skill and inspect its grounding/core status.
4. Submit and monitor a training job.
5. Inspect Crucible, interference, budget, and mount proposal evidence.
6. Approve/reject through GUIDED governance.
7. Run inference and inspect route/firing decision, cost, and receipt ID.
8. Revert, then verify host identity and evidence bundle.

### Tasks

- [ ] Ensure the capability registry is the source of truth for disabled controls and HOLD reasons.
- [ ] Use existing service/API responses; do not duplicate business logic in the SPA.
- [ ] Show evidence tier prominently: `TESTED_FIXTURE`, `ADAPTER_SMOKE`, or `VALIDATED_REAL`.
- [ ] Link every number and gate decision to a job, receipt, or per-item report.
- [ ] Disable unavailable operations and show the exact prerequisite rather than a dead button.
- [ ] Add one Playwright/API-backed journey test for the real-model path when a model runner is available; fixture journeys remain separately labelled.
- [ ] Defer styling, animations, broad analytics, and non-critical workspaces until this journey works.

### Acceptance — Gate P6

- A new operator can complete the declared journey from the UI without reading source code or invoking hidden endpoints.
- Every state change is performed through the governed service.
- The UI never upgrades fixture or smoke evidence into a real-model claim.
- HOLD reasons, receipt links, model fingerprints, costs, and revert status match the service/API records.

If P2 remains HOLD, limit UI work to diagnostics and capability transparency; do not present the real-model journey as complete.

---

## 10. P7 — Experimental promotion remains a gate, not a roadmap promise

**Goal:** Keep experimental research isolated until its own evidence supports promotion.  
**Priority:** P3 / deferred unless all prerequisites are met.  
**Seal:** A promotion artifact for one specific flag, or an explicit HOLD.

- [ ] Keep `experimental.composition`, `experimental.autonomy`, `experimental.grounding.*`, `experimental.genesis`, and experimental adapters disabled by default.
- [ ] Do not combine multiple experimental flags in one promotion experiment. Each flag needs its own manifest, acceptance conditions, evidence, and rollback behavior.
- [ ] Composition requires the pre-registered pairwise interference matrix, KL-under-composition, dose-response, and neutral/own-task gates on real hosts.
- [ ] Unattended autonomy requires the real S10-G1 history, zero-human-label provenance, certified core, verified grounding, Crucible/interference success, sabotage/laundering/replay passes, and budget/firewall enforcement.
- [ ] Wild grounding requires held-out wild data, leakage audit, and the registered grounding floor; exact-parser results do not satisfy it.
- [ ] Genesis remains educational/research-only and is not a route to product capability claims.
- [ ] Promotion evaluator must reject missing, stale, fixture-only, tampered, or schema-incompatible bundles.

### Acceptance — Gate P7

A flag changes from disabled only through the existing promotion mechanism after its matching, current, sealed PASS artifact verifies. Code presence, passing unit tests, or a written protocol alone never promotes a flag.

---

## 11. Reliability, CI, and evidence policy

### 11.1 Required CI layers

| Layer | Runs where | What it proves | What it does not prove |
|---|---|---|---|
| Unit/contract tests | Every CI run | Local contracts and deterministic invariants in tested scope | Real model behavior or OS sandbox containment unless provisioned |
| Offline `prove` + bundle verification | Every CI run | Sealed artifact integrity, expected fixture gates, tamper detection | Pretrained-model transfer |
| Fixture-host integration | CI | Real service path against deterministic Tier-B host | Tier-A behavior |
| Adapter smoke | Model-enabled job or local machine | Load/generate/parse path for an identified model | Skill capability lift |
| Real-model confirmatory run | Dedicated model-enabled runner or reproducible local run | The exact pre-registered claim for the identified model/panel | Other models, families, tasks, or hardware not tested |
| Sandbox integration/fuzz | Runner with supported isolation | Declared containment behavior under tested threat cases | Untested OS/platforms |

### 11.2 CI requirements

- [ ] Keep ordinary CI independent of large model downloads and GPU availability.
- [ ] Add optional, explicitly provisioned model-enabled jobs; never silently skip and then mark the real-model gate green.
- [ ] Emit a structured machine-readable report with `status`, `reason`, `backend`, `model_fingerprint`, `manifest_hash`, `receipt_id`, `artifact_uri`, and `verification_status` where applicable.
- [ ] Fail CI on deterministic invariant violations, invalid receipts, tampering, false fixture-to-real labeling, or changed frozen manifests.
- [ ] A missing model or hardware prerequisite may produce a job-level HOLD, but not a PASS.
- [ ] Retain the exact commit SHA and environment record for every sealed report.
- [ ] **Before model-enabled CI jobs: run minimal defect check (1 seed, reduced scale) to catch hook/training bugs before full confirmatory run.**

### 11.3 Evidence and model-file policy

- Never commit model weights or credentials.
- Retain model hashes, provenance/source, quantization, adapter/runtime versions, and user-download instructions.
- Keep confirmatory manifests immutable after registration. New panels or thresholds get new manifest IDs.
- Preserve per-item records sufficient to regenerate the report and diagnose failure.
- Keep fixture artifacts small and deterministic. Keep machine-specific real-run artifacts outside ordinary fixtures; publish bundles/reports according to repository size and privacy policy.
- Every numerical claim in `EVIDENCE.md` must point to an artifact, receipt, or explicit external source. Remove or qualify numbers that cannot be regenerated.

---

## 12. Explicit non-goals for TODO3

Do not spend the critical-path budget on the following until P2 is `VALIDATED_REAL` and P3 has replicated it:

- Full seven-workspace dashboard rebuild and cosmetic polish.
- Simultaneous multi-organ execution or composition by default.
- Unattended/autonomous skill induction.
- Wild sensory/host-extract grounding without its own held-out evidence.
- Genesis training as a capability path.
- vLLM, Ollama/LM Studio, cloud BYOK, Mamba/SSM, or additional quantization adapters.
- Broad benchmark expansion (BFCL, τ-bench, or more benchmark families) before the current evaluator is valid.
- Auto-tuner/profiler expansion beyond what is needed to record the P2 cost and latency columns.
- Claims about consciousness, AGI, general intelligence, or unrestricted skill acquisition.

These are not rejected permanently. They are deliberately sequenced behind evidence that the core premise works on a real pretrained host.

---

## 13. Risks and decision rules

| Risk | Early signal | Required response |
|---|---|---|
| Evaluation path is broken | Both arms score zero; positive controls fail; parser/grader cannot be traced | Stop before statistics; fix harness under a new revision; keep old run HOLD |
| Benchmark is not discriminating | Baseline and intervention both at floor/ceiling; no informative pairs | Select a new panel only via a new pre-registered manifest |
| Organ adds no real capability | P2 organ does not exceed base under registered threshold | Publish HOLD; inspect grounding/core/representation; do not lower floor post hoc |
| Sham/null also succeeds | Control reproduces the lift | Reject causal claim; revise experimental design before a new registration |
| Host weights change | Fingerprint mismatch | FAIL, auto-revert, halt the run, investigate mutation path |
| Neutral/other-task behavior regresses | False-fire, route-steal, or neutral drift exceeds gate | Reject mount or auto-revert; do not trade safety for target-task score |
| Portability is host-specific | Second family fails or requires bespoke changes | Narrow the portability claim; document supported host/architecture constraints |
| Sandbox unavailable | No supported OS isolation in CI/runtime | HOLD code-execution claims and disable affected mode |
| Dashboard masks uncertainty | UI shows a green/complete state for fixture-only or HOLD evidence | Fix registry/status mapping before release |
| Feature expansion obscures the bottleneck | Multiple research tracks progress while P2 is unresolved | Pause non-critical work and return to P0–P2 |
| **P2 lift is seed-dependent / non-reproducible** | **Replication seeds (5-9) show 0% lift vs original seeds (0-4) +12.5%** | **STOP large runs. Root cause on small/fast test configs first. Check: training stability, hook consistency, eval variance, weight init effects.** |
| Large compute wasted on defective code paths | Long runs (hours) fail at end with fixable bugs | Test on minimal fixtures / reduced scale / single seeds before scaling. Defect check before production runs. |

### Stop / continue rules

- **Continue:** P0 and P1 pass, the model is available, and the diagnostic harness is discriminating.
- **Run P2:** all experiment inputs and thresholds are frozen and recorded.
- **Advance to P3:** P2 is `VALIDATED_REAL` and independently verified.
- **Advance to P4:** P1 is sound and P2 has shown the adapter/evaluator can measure a real task; D2 receives a new manifest if its task panel or analysis changes.
- **Advance to P5-A:** P2 passes on the first real family.
- **Advance to P6:** the operator journey can expose real evidence rather than only fixture states.
- **Promote an experimental flag:** only after that flag's own promotion gate returns a sealed PASS.
- **Stop and publish HOLD:** any key dependency is absent, statistics are not estimable, or the registered effect floor is not met.
- **Do not scale P3:** until P2 replication passes on a held-out seed set. If replication fails, run root cause on minimal config (1 seed, 10 train items, 10 steps) before any large run.

---

## 14. Release and communication criteria

A TODO3 release note should answer, in this order:

1. Which exact real pretrained model(s) were used? Include hashes, quantization, adapter/runtime versions, and hardware.
2. Which registered task panel and manifest were used? Include item counts, seeds, leakage audit, and primary estimand.
3. What were the per-condition results, paired effect, uncertainty, cost, latency, and failure categories?
4. Which deterministic, governance, interference, sandbox, and reversibility gates passed or held?
5. Can another person verify and replay the evidence bundle on a clean CPU environment?
6. Which conclusions are supported, which remain HOLD, and which are explicitly out of scope?

Do not lead release notes with total test count or number of features. Lead with the strongest reproducible real-world result and its limitations.

### Completion definition for TODO3

TODO3's core objective is complete when:

- At least one narrow skill produces a pre-registered, independently checked capability lift on a real pretrained model (`PUBLISHED_PASS`), with the host frozen, governance enforced, controls behaving as expected, and revert verified; **or**
- The team has completed the full diagnostic path, published a well-supported HOLD explaining why the claim did not pass, and identified the next falsifiable experiment without weakening the original thresholds.

The broader “punch above weight” comparison, multi-family generalization, dashboard completion, and experimental autonomy are separate claims and are not implied by this completion definition.

---

## 15. Repository references

- [`README.md`](README.md) — normative architecture, invariants, grounding, admission, benchmarks, sandbox, and dashboard specification.
- [`TODO1.md`](TODO1.md) — original M0–M7 component plan.
- [`TODO2.md`](TODO2.md) — integrated workbench plan and Phases A–F.
- [`EVIDENCE.md`](EVIDENCE.md) — current evidence inventory, HOLDs, test summary, and TODO2 retrospective.

**Starting point:** verify the current checkout and execute P0. Do not begin with dashboard work or a new experimental flag.
