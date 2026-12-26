# TODO8.md — OrganForge v8: Ship the Capability, Expand the Surface

**Plan revision:** v8 (consolidation + application expansion) — **CLOSED**
**Prepared:** 2026-12-25 · **Closed:** 2026-12-26 (`todo8-close`)
**Close summary:** `artifacts/todo8/close_report.md`; strategic portfolio:
`artifacts/todo8/strategy.md`, `artifacts/todo8/strategy_results.md`.
**Baseline:** `cf083aa` (TODO7 impact close; 110 sealed bundles verify offline, 579 tests pass, `organforge prove` PASS)
**Scope:** `organforge/` + `tools/`. Hosts ≤1.5B (SmolLM2-135M-Instruct, Qwen2.5-0.5B-Instruct; Qwen2.5-1.5B stretch). GPU (RTX 3080) primary, CPU fallback.
**Mission:** Turn the first public-benchmark PASS into a **shipped, reusable product capability**, then expand the surface from single-token classification to multi-task, multi-token, and exact-core algorithmic capability. Every claim is pre-registered, sealed, and compared against base, sham, null, prompt-only, and matched-LoRA.

---

## 0. Proven baseline (retain; do not re-litigate)

TODO7 closed with a real public-benchmark result, replicated across two host families:

| Result | Host | Number | Sealed evidence |
|---|---|---|---|
| AG News confirmation + fresh OOD | SmolLM2-135M-Instruct (layer 28) | base 21.88/30.47% → organ 48.44–73.44% / 52.34–67.97%; p ≤ 0.00176; 6/6 PASS | `artifacts/todo7/impact_agnews_{confirm,fresh}_seed{0,1,2}/run.db` |
| AG News confirmation + fresh OOD | Qwen2.5-0.5B-Instruct (layer 18) | base 44.53/49.22% → organ 84.38–89.84% / 82.81–87.50%; p = 0.0; 6/6 PASS; base-right 93–95% | `artifacts/todo7/impact_agnews_qwen_{confirmation,fresh_ood}_seed{0,1,2}/run.db` |
| Prompt-only secondary | SmolLM2-135M-Instruct | 20.31% (below bare base) | `artifacts/todo7/impact_agnews_promptonly_seed{0,1,2}/run.db` |
| Preserve-capability gate (R1, promoted) | Qwen2.5-0.5B-Instruct (layer 22) | 51.56% → 75.00% fresh3 OOD, +23.44 pp, p ≤ 0.000275; null==base, sham==base; gated service PASS | `artifacts/todo7/r1_controls_seed{0,1,2}/run.db`, `artifacts/todo7/r1_gated_service_demo/workspace/db.sqlite` |
| 16-skill library (R4) | SmolLM2-135M-Instruct | 16.41% → 48.44%, +32.03 pp, no task degraded, revert bit-identical | `artifacts/todo7/r4_skill_library_16/run.db` |

**Named boundaries already published (carry forward, no grinding):**
- SST-2 / SmolLM2 confirmation **HOLD** (68.75 / 52.34 / 60.94%; p 0.014 / 0.727 / 0.374).
- R2 gradient-proxy smoke HOLD on SST-2 / AG News / BBH / GSM8K — **root cause found and fixed**: `train_socket` fit one gradient-proxy target delta then amplified it 1000×; `ce_e2e` fixes this. Do not re-run gradient-proxy smokes.
- R4 length extrapolation gate PASS but mechanism is format/majority-class acquisition (~49% ≈ chance), not parity computation.
- R3 cross-family semantic gate HOLD on SmolLM2 fresh4 OOD; R5 multi-token skipped (now unblocked, see T4).

Full numbers and verify commands: `RESULTS.md`; reports in `artifacts/todo7/`.

---

## 1. Principles (v8)

1. **One way to train, one way to serve, one way to verify.** `train_socket_e2e` is the single canonical trainer; `WorkbenchService` is the single execution path; `organforge verify <bundle>` + `tools/verify_artifacts.py` are the single integrity gate.
2. **Real or HOLD.** No simulated success and no tuning toward a verdict. A sealed HOLD publishes the number and the boundary.
3. **Smoke on dev, pre-register before OOD, confirm on untouched splits.** Any post-hoc change voids the receipt.
4. **Full official splits, not 8-item smokes.** A claim needs a headline slice large enough to be decisive (AG News test = 7,600 labeled items).
5. **Matched comparisons are part of the receipt.** Every headline run carries `base organ sham null` + prompt-only secondary; T1 adds a matched-LoRA arm.
6. **Host weights are sacred.** BaseMut=0, gradient isolation, zero-init no-op, prefill-only injection, bit-identical revert — checked on every run, never waived.
7. **GPU by default, CPU fallback.** `--device auto`; record wall time, trainable params, and host/dataset hashes on every receipt (joules = null unless a meter is available).

---

## 2. Reconsolidation and cleanup (do first; zero new claims)

Goal: remove duplication from the TODO4–TODO7 accretion before adding new capability.

- [x] **Unify training into `organforge/train/socket_e2e.py`.** `WorkbenchService.train` delegates to `train_socket_e2e` when `trainer="ce_e2e"` (canonical). Legacy gradient-proxy modes remain opt-in as `trainer="batched"|"item"` for existing receipts; duplicate target construction removed from the `ce_e2e` service path.
- [x] **Unify the CLI.** `tools/run_experiment.py` is the canonical research runner with `--device auto` and `--conditions` presets (`controls` = base organ sham null, `full` = controls + prompt_only + matched_lora). `tools/probe_public_e2e.py` is superseded by `--trainer ce_e2e --purpose exploratory` (archived after T2).
- [x] **Unify public slices.** `tools/build_public_slices.py` + `organforge/skills/hf_public.py` now support configurable split sizes, full official test/validation splits (`agnews.json` `full_test` = 7,344 = official 7,600 minus 256 carved + duplicates; `sst2.json` `full_validation` = 872 labeled; HF `sst2` test of 1,821 is unlabeled, so TODO8's "1,823 labeled" is corrected to 872), `manifest.json` split hashes, leakage audit = 0, and new TREC/DBpedia slices. Existing TODO7 core split items are byte-identical.
- [x] **Unify the gate.** `_verdict` enforces `organ − max(base, sham) ≥ effect_floor` + exact McNemar `p < alpha` + net corrected > 0 + `null == base` + `sham ≤ base + 0.05` + invariants + preregistration hash (`--prereg-path`, recorded in manifest and summary).
- [x] **Remove seed variance at the source.** `TorchSocket(..., b_init="fixed")` (fixed-seed B, A=0) selected on dev (`artifacts/todo8/dev_b_init.md`): 0.00 pp seed spread on both hosts; frozen for T1 onward. `b_init="random"` retained for legacy receipts.
- [x] **Archive superseded exploratory tools.** Moved `tools/explore_*.py`, `tools/run_gated_service_demo.py`, and `tools/probe_public_e2e.py` into `tools/legacy/` after T2 replaced their function. Sealed artifacts retained.
- [x] **Integrity gate before any experiment.** Done at `1bfaeaa` and after §2; counts and revisions in `artifacts/todo8/baseline.md`.

---

## 3. Tracks (ordered by leverage per hour)

Each track ends with a sealed verdict appended to `RESULTS.md`, a report under `artifacts/todo8/`, and a pre-registration written before any OOD touch.

### T1 — Headline hardening (≤1 day) — *is the number decisive?*

- [x] Build the full official AG News test inventory (7,600 labeled items; `full_test` = 7,344 disjoint from our 512 train / 128 dev / 128 confirmation / 128 fresh_ood after carving 256 and removing content duplicates), with split hashes and leakage audit = 0 (`organforge/skills/public_data/manifest.json`).
- [x] With the frozen `ce_e2e` method and deterministic `B` init chosen on dev in §2, ran 3 seeds on SmolLM2 and Qwen0.5B (`full_test`, 7,344 items, 6/6 PASS, matched-LoRA + prompt-only secondary), plus Qwen1.5B full_test (HOLD under 0.10 floor, p=0.0).
  `base organ sham null` on **full test**, prompt-only secondary, and **matched-LoRA arm** (rank 8, same 512 train items, same steps, same eval harness; implement via `organforge/train/peft_lora.py` if available, else a small matched adapter trained on the same CE objective).
- [x] Combine with the R1 learned error-probe gate (`--error-probe-path`, `router.set_error_probe`) to close SmolLM2 base-right degradation (28.6–89.3% preserved), selected on dev only (`artifacts/todo8/probes/`, gated receipts in `artifacts/todo8/t1_gated_{smollm2,qwen}/`).
- **Deliverable:** `artifacts/todo8/t1_headline.md` + `RESULTS.md` rows: full-test accuracy, lift, exact p, base-right preservation, prompt-only, matched-LoRA, wall time, trainable params.
- **Stop rule:** if matched-LoRA beats the socket by >10 pp at equal trainable params, reposition the product claim honestly as "socket matches LoRA at ≤0.007% params with bit-identical revert" rather than "outperforms LoRA". Do not tune toward a LoRA win.

### T2 — Ship the product path (≤1 day) — *can a user call it?*

- [x] Wire `ce_e2e` into `WorkbenchService.train` and expose a single public-data workflow: `load_model → train(ce_e2e) → mount_organ(±error_probe) → infer → revert_organ → seal`, with at most one slot firing and bit-identical revert.
- [x] Add a thin CLI/SDK entry point (`organforge skill train` or `tools/run_service_impact.py`) taking `--host`, `--skill-id`, `--trainer ce_e2e`, `--output`; no runner surgery required by users.
- [x] Run the full lifecycle on AG News (both hosts) and verify parity with T1 runner accuracy (≤1 pp difference).
- [x] Produce `artifacts/todo8/impact_bundle/`: one-command reproduce script, host fingerprints, skill/split hashes, `RESULTS.md`, `IMPACT.md`, and `organforge verify <bundle>` on the sealed workspace DB.
- [x] Produce `artifacts/todo8/impact_bundle/`: one-command reproduce script, host fingerprints, skill/split hashes, `RESULTS.md`, `IMPACT.md`, and `organforge verify <bundle>` on both sealed workspace DBs (verified OK).
- **Deliverable:** `artifacts/todo8/t2_service.md` + sealed workspace bundle (parity 0.00 pp on both hosts).

### T3 — Multi-task real classification (≤1 day) — *versatility without forgetting*

- [x] Re-attempt SST-2 / SmolLM2 with deterministic init + full official validation split (872 labeled; 1,823 corrected) + dev-selected error-probe gate: **PASS** 50.00% → 61.35% (+11.35 pp, p=0.0); ungated 50.00% → 58.83% HOLD under 0.10 floor.
- [x] Mount two `ce_e2e` organs on one frozen host routed by `Law18Gate` + `InterferencePanel`: 0 false fires (other-task dev + 100 neutral), at-most-one-slot, bit-identical revert; panel **rejected** second mount (own-task recall 0.594 < 0.90) → boundary published, single-organ AG News stays shipped.
- [x] Added TREC (6 classes) and DBpedia (14 classes) through the unified loader (no new parser code): TREC 0.78% → 63.28%, DBpedia 4.69% → 37.50% (p=0.0 both).
- **Deliverable:** `artifacts/todo8/t3_multitask.md` + `RESULTS.md` rows.
- **Stop rule:** no dev signal on SST-2 or interference panel rejects the second mount → publish the boundary; keep the single-organ AG News capability shipped.

### T4 — Multi-token live-bus (≤half day; now unblocked) — *does steering survive generation?*

- [x] Smoke: with the frozen `ce_e2e` socket, does prefill-only steering change a **multi-token** `generate()` outcome on a real slice? **Named mechanism wall** published in `artifacts/todo8/t4_bold.md`: `answer_sequence` CE changes the trajectory (surface format) but degrades BBH certified derivations 65.62%→43.75% and gives no GSM8K dev signal (1.56%→3.12%, p=0.6875).
- [x] No signal → named mechanism wall published; no confirmation/OOD touch, no flag promotion.
- **Deliverable:** `artifacts/todo8/t4_multitoken.md` + `RESULTS.md` row (PASS or named wall). No flag promotion on noise.

### T5 — Exact-core algorithmic skills (≤1 day) — *mechanism upgrade*

- [x] Wire certified exact cores (`z8_ledger`, `z4_kv_arith`) into HF-compatible `Skill` objects (`organforge/skills/hf_exact_core.py`): panel N/N, leakage 0, all derivations verify, `get_skill()` entries registered.
- [x] Test BBH boolean and GSM8K single-token with `ce_e2e` socket (HOLD) and exact-core fallback (BBH 58/58 = 100%, GSM8K 55/64 = 85.94% certified arithmetic); report `artifacts/todo8/t5_exact_core.md`.
- [x] BaseMut=0 invariant intact: exact core is a separate certified execution path (`t5_exact_core/` receipts: host_mutated false, derivation verified).
- **Deliverable:** `artifacts/todo8/t5_exact_core.md` + `RESULTS.md` rows.
- **Stop rule:** parser/format mismatch on HF prompts → fix the exact parser; do not tune verdicts on OOD. Algorithmic latent steering remains a HOLD unless it passes the primary gate.

### T6 — Efficiency and portability sweep (≤half day) — *cost of the capability*

- [x] Same skill/split hashes on SmolLM2-135M-Instruct, Qwen2.5-0.5B-Instruct, Qwen2.5-1.5B-Instruct (bus layers 28/18/21 from `config.json`); all PASS.
- [x] Rank sweep {2,4,8,16} and bus-layer sweep on dev only (`t6_portability.md`); minimum rank achieving T1 effect floor on dev = rank 2 (2,304 params, 0.00171% of SmolLM2).
- [x] Cost table published in `artifacts/todo8/t6_portability.md` (wall time, params, % host, tokens, joules=null, 0.00 pp init sensitivity).
- **Deliverable:** `artifacts/todo8/t6_portability.md` + `RESULTS.md` rows.
- **Stop rule:** GPU memory limits (Qwen 3-way parallel OOMs at 512×151k logits) → run Qwen sequentially or batch the CE loss; do not reduce eval size to fit.

### T7 — Publication package and close (≤half day)

- [x] `IMPACT.md`: one-page headline, honest boundaries, exact reproduce commands, offline verify.
- [x] `README.md` updated with shipped `ce_e2e` capability and gradient-proxy deprecation notice.
- [x] Update `RESULTS.md` with T1–T6 + Bet B rows; full integrity gate passed (prove PASS, 205 bundles verified 0 failures, 587 tests passed, defect_check PASS); tag `todo8-close`; no history reinit.
- **Deliverable:** `artifacts/todo8/close_report.md`.

---

## 4. Unified method and canonical command

Frozen capability recipe (T1 onward; dev-only changes only, with pre-registration):

```
trainer      = ce_e2e (full-vocab answer CE through frozen upper layers)
socket       = TorchSocket(d_model, rank=8), b_init=fixed (dev-selected, zero seed variance)
train        = 512 official train items, 300 steps, Adam lr 0.02
injection    = prefill_only, last prompt position, train/inference scale = 10.0
eval         = chat template, completion-only parse, max_new 2 (≥8 for T4)
conditions   = base organ sham null (+ prompt-only secondary, + matched-LoRA in T1)
seeds        = 0/1/2 (all 5 seed roles recorded); with `b_init=fixed` the
               socket is seed-invariant, so seeds 1/2 may use
               `--replicate-from <seed0>` to replay deterministic non-sham
               conditions while evaluating `sham` freshly (item-hash checked)
gate         = organ − max(base, sham) ≥ 0.10 AND exact McNemar p < 0.01
               AND net corrected > 0 AND null == base AND invariants pass
```

```bash
# Dev smoke (exploratory; supports no claim)
python tools/run_experiment.py --model-id <host> --device auto --bus-layer <layer> \
  --skill-id <skill> --trainer ce_e2e --max-train-items 512 --train-steps 300 \
  --rank 8 --lr 0.02 --inference-delta-scale 10 --max-new 2 --b-init fixed \
  --use-chat-template --parse-completion-only --conditions controls \
  --purpose exploratory --eval-split heldout --output artifacts/todo8/dev_<target>

# Pre-registered confirmation (only after pre-registration is written)
python tools/run_experiment.py --model-id <host> --device auto --bus-layer <layer> \
  --skill-id <skill> --trainer ce_e2e --max-train-items 512 --train-steps 300 \
  --rank 8 --lr 0.02 --inference-delta-scale 10 --max-new 2 \
  --b-init fixed --prereg-path artifacts/todo8/t1_preregistration.md \
  --use-chat-template --parse-completion-only --conditions full \
  --purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01 \
  --eval-split <confirmation|fresh_ood|full_test> --seed <0|1|2> \
  --output artifacts/todo8/confirm_<target>_seed<seed>

# Integrity (before start, after every track, at close)
organforge prove --json
python tools/verify_artifacts.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q
python -m organforge.experiments.defect_check
```

**Host lock:** `SmolLM2-135M-Instruct` 30 layers, d=576 → bus 28; `Qwen2.5-0.5B-Instruct` 24 layers, d=896 → bus 18 (legacy Candidate A v7 used bus 22; do not retune). `Qwen2.5-1.5B-Instruct` bus layer from `config.json` at T6.

---

## 5. Component map (reuse, do not rebuild)

| Component | Path | v8 role | Change needed |
|---|---|---|---|
| Socket + e2e trainer | `organforge/train/socket_e2e.py`, `socket_train.py` | single canonical capability learner | deterministic `B` init; service delegation |
| Canonical runner | `organforge/experiments/runner.py`, `tools/run_experiment.py` | all claims, controls, receipts | `--device auto`, `controls`/`full` presets, sham-collapse + prereg hash |
| Injection hook | `organforge/experiments/hook.py` | prefill-only, at-most-one-slot | none |
| Error-probe gate | `organforge/experiments/abstention.py`, `router.set_error_probe` | base-right preservation on public tasks | dev-selected probe for AG News/SST-2 |
| Router + Law-18 gate | `organforge/bus/router.py`, `gate.py`, `socket.py` | multi-organ routing (T3) | none |
| Service path | `organforge/runtime/service.py` | shipped product surface | `ce_e2e` train delegation + public-data workflow |
| Public slices | `organforge/skills/hf_public.py`, `public_data/`, `tools/build_public_slices.py` | unified data + leakage audit | full official split sizes, hash manifest |
| Few-shot variants | `hf_public.py`, `hf_instruct.py` | prompt-only secondary | reuse unchanged |
| Matched-LoRA | `organforge/train/peft_lora.py` | T1 comparison arm | wire to same CE objective + eval harness |
| Exact cores | `organforge/skills/builtin.py`, `grounding/exact_parser.py` | T5 algorithmic fallback | HF-compatible wrappers + `get_skill()` entries |
| Evidence/integrity | `organforge/evidence/`, `organforge verify`, `tools/verify_artifacts.py` | single verification gate | none |
| Results ledger | `RESULTS.md`, `IMPACT.md` | public scoreboard | append T1–T6 rows; publish headline |

---

## 6. Gates, stop rules, non-goals

- **Primary gate:** TODO7 Rule 3, unchanged; enforced in code (`_verdict`), not by prose.
- **Secondary comparisons:** prompt-only (mandatory), matched-LoRA (T1), error-probe gate (T1/T3).
- **Integrity gate:** `organforge prove` PASS, `tools/verify_artifacts.py` 0 failures, pytest green, `defect_check` clean, every new receipt verifies offline.
- **Stop rules:** no dev signal → HOLD and move on; OOD gate fail → publish number + boundary; harness divergence → fix harness; no tuning on confirmation or OOD; no history reinit.
- **Non-goals (remain gated/disabled):** fully unattended arbitrary-skill induction, simultaneous multi-organ composition *without* Law-18/interference gating (gated PASS achieved on Qwen0.5B AG News + TREC; HOLD on SmolLM2 AG News + SST-2), claims on unsealed runs, claims on simulated success.

---

## 7b. Strategic expansion (added mid-campaign)
See `artifacts/todo8/strategy.md`: pre-registered multi-token generative
steering (T4-BOLD) as the bold headline, followed by zero-shot cross-task
transfer, four-organ unified host, capability-efficiency frontier, host scaling,
and adversarial falsification. Follow signal with decisive full-split runs.

---

## 7. Efficiency and resource notes

- RTX 3080 (10 GB): SmolLM2 `ce_e2e` ~64–76 s/seed; Qwen0.5B ~80 s/seed. Parallel SmolLM2 3-way works; Qwen0.5B 3-way OOMs at 512×151k logits → sequential or chunked CE.
- Full AG News test (7,600) evaluation is generation-bound (~4 min/condition on GPU); run 3 seeds sequentially, one host at a time, to stay inside memory.
- Prefer 1–2 decisive full-split runs over many 8-item smokes; archive superseded exploratory tools only after the close tag.
- Every new artifact must carry a `run.db` (or workspace `db.sqlite`) that verifies offline; no prose-only claims.
