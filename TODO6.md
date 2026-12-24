# TODO6.md — Prepared Next Campaign (Economical, High-Signal)

**Status:** campaign extended 2026-12-24. D PASS, C PASS (v3 larger-n PASS),
B confirmed on fresh 64-item OOD (3/3 strict PASS), A v7 learned error-probe
gate confirmed on fresh3 64-item OOD (3/3 strict PASS).
**Foundation:** verified semantic skill (`21.9% -> 68.8%` OOD, p<0.01, 3 seeds),
8-skill modular library (`12.5% -> 54.7%`, 0.055% host params), bit-identical
revert, 39/39 sealed bundles offline-verified.

## Progress — 2026-12-23
- [x] **Candidate D — Service-level mount/router/revert demonstration.**
  Canonical training, prototypes, Law-18 routing, canonical prefill-only hook,
  and HF Tier-B inference now run through `WorkbenchService`.
  `tools/run_service_demo.py` smoke on SmolLM2-135M-Instruct: base 25.0% ->
  routed 50.0%, 8/8 correct-task routes, exactly one firing/request, bit-identical
  revert, all invariants pass, sealed bundle verified by `organforge verify`
  (68.5 s CPU). Report: `artifacts/todo6_service_demo_result.md`; artifacts:
  `artifacts/todo6/service_demo/`; regression test:
  `tests/integration/bus/test_service_composition.py`.
- [x] **Candidate A — preserve-capability gate (dev success, OOD HOLD).**
  Added residual training (`--train-filter base_wrong`) and confidence
  abstention gate (`--gate-margin`) plus dev margin sweep tool. On Qwen dev:
  naive organ degraded base 81.25% -> 75.0%; residual+gate reached 93.75% with
  base-right subset 100% preserved. Pre-registered 3-seed OOD confirmation
  (32 items, alpha 0.01, effect floor 0.10): base 62.5% -> organ 65.6%
  (+3.1 pp, p=1.0), base-right preserved, only 1/12 base-wrong fixed; strict
  verdict HOLD. Report: `artifacts/todo6_candidate_a_result.md`.
- [x] **Candidate B — non-semantic word-length parity (dev PASS, OOD 2/3 PASS).**
  Added `hf_word_length_parity_instruct` (balanced non-semantic task).
  Dev seed 0: base 31.25% -> organ 68.75% (+37.5 pp, p=0.031). Pre-registered
  3-seed OOD confirmation: base 12.5% -> organ 50.0/46.9/40.6% (mean +33.3 pp);
  seeds 0/1 PASS p<0.01, seed 2 HOLD p=0.035; strict 3/3 rule not met but all
  invariants/receipts pass. Report: `artifacts/todo6_candidate_b_result.md`.
- [x] **Candidate C — optimized 8-skill library rerun PASS.**
  Preserved old provenance (`artifacts/todo5/skill_library_8`) and reran with
  explicit `--config-version todo6-v2`. Mixed 64-item eval: base 12.5% ->
  routed 50.0% (mean lift +37.5 pp >=25 pp), no task degraded (Task 7 flat),
  all invariants and bit-identical revert pass, sealed verdict PASS, 306.0 s
  CPU. Report: `artifacts/todo6_candidate_c_result.md`; artifacts:
  `artifacts/todo6/skill_library_8_v2/`.
- [x] Pre-registration checklist completed for Candidates A and B:
  `artifacts/todo6_candidate_a_preregistration.md`,
  `artifacts/todo6_candidate_b_preregistration.md` (A: OOD HOLD; B: OOD 2/3
  strict PASS, mean +33.3 pp).

## Follow-up — Candidate A v2 (fresh OOD panel, 2026-12-23)
- Dev-only method: residual on all 64 train candidates (18 base-wrong) + gate
  margin 0.7500457763671875; dev 78.13% -> 96.88%, base-right 100%, base-wrong
  85.7% (sealed dev receipt/invariants pass).
- Pre-registered fresh 32-word OOD panel
  (`hf_semantic_label_fresh_instruct`,
  `artifacts/todo6/candidate_a_v2_preregistration.md`).
- Fresh OOD 3 seeds identical: base 56.25% -> organ 84.38% (+28.13 pp, net +9,
  p=0.02246), base-wrong 78.6% (11/14), base-right 88.9% (2/18 degraded), all
  invariants/receipts pass. Strict verdict HOLD (p >= 0.01 on n=32), effect
  above floor.
- Report updated: `artifacts/todo6_candidate_a_result.md`.

## Follow-up — Candidate B v2 (fresh 64-item OOD panel, 2026-12-24)
- Pre-registered on a fresh 64-word parity OOD panel disjoint from v1
  (`hf_word_length_parity_fresh_instruct`,
  `artifacts/todo6/candidate_b_v2_preregistration.md`).
- OOD 3 seeds: base 9.375% -> organ 48.44% / 48.44% / 59.38%
  (+39.1 / +39.1 / +50.0 pp), exact McNemar p = 0.0 for all 3; all invariants
  and sealed receipts pass. **All 3 seeds strict PASS** -> Candidate B
  confirmed on fresh OOD. Report updated:
  `artifacts/todo6_candidate_b_result.md`.

## Follow-up — Candidate A v3 (large fresh 64-item OOD panel, 2026-12-24)
- Pre-registered on `hf_semantic_label_large_instruct` (fresh 64-word OOD
  disjoint from v1/v2, unchanged v2 residual+gate method).
- OOD 3 seeds identical: base 70.31% -> organ 84.38% (+14.06 pp, net +9,
  p=0.07835), base-right 86.7% (6/45 degraded), base-wrong 78.9% (15/19 fixed),
  all invariants/receipts pass. Strict HOLD (p >= 0.01).
- Report updated: `artifacts/todo6_candidate_a_result.md`.

## Follow-up — Candidate A v4 diagnostics (zero targets + threshold trade-off)
- Added weighted socket training (`sample_weights`) and base-right zero-target
  regularization (`--right-zero-weight`).
- Dev sweep: weights 0.0/0.05/0.1 reach 96.88% with base-right 100%; weight 0.1
  improves organ-always 93.75% -> 96.88%; weight 0.25 reduces lift.
- Seen-OOD diagnostic probe (not confirmation): weight 0.1 unchanged (+28.1 pp,
  base-right 88.9%); conservative threshold 0.37665 gives +21.9 pp (p=0.039),
  base-right 94.4% (1/18 degraded), base-wrong 57.1%. Need a new fresh panel
  before promoting.

## Follow-up — Candidate A v5 (conservative abstention, fresh2 OOD, 2026-12-24)
- Pre-registered on `hf_semantic_label_fresh2_instruct` (fresh 64-word OOD
  disjoint from all prior inventories); threshold 0.37665 chosen by dev rule.
- OOD 3 seeds identical: base 59.38% -> organ 65.63% (+6.25 pp, net +4,
  p=0.21875), base-right 97.4% (1/38 degraded), base-wrong 19.2% (5/26 fixed),
  all invariants/receipts pass. Strict **HOLD** -> Candidate A not promoted.
- Report updated: `artifacts/todo6_candidate_a_result.md`.

## Follow-up — Candidate A v6 confidence-selection diagnostic (2026-12-24)
- Added `tools/explore_confidence_selection.py` (two-pass base/organ margin
  selection rule sweep).
- Dev: delta -0.5 matches prior gate (96.88%, base-right 100%).
- Seen v2 OOD: delta 0.25 preserves base-right 100% at 84.38% (+28.1 pp);
  organ-always 90.63% but degrades 2/18 base-right.
- Fresh2 OOD: organ-always 82.81% (+23.4 pp) but degrades 6/38 base-right;
  confidence rule gives only 62.5% (+3.1 pp) at base-right 100%.
- Conclusion: organ learns across words; abstention cannot yet identify
  base-right items on fresh words. No promotion.

## Follow-up — Candidate A v7 learned base-error probe (2026-12-24)
- Added `organforge/experiments/abstention.py` (hidden feature extraction +
  deterministic logistic base-error probe), dev sweep tool
  `tools/explore_error_probe_gate.py`, and canonical runner CLI/manifest
  support (`--error-probe-path`, `--error-probe-threshold`, probe SHA-256).
- Dev-selected probe (hidden states, l2=0.1, threshold 4.9149): dev 96.88%
  with base-right 100%, base-wrong 85.7%.
- Pre-registered fresh3 64-word OOD confirmation: 3/3 seeds **PASS**,
  base 51.56% -> organ 75.0% (+23.44 pp, p<=0.000275), base-right 97-100%,
  base-wrong 48.4-51.6%, all invariants and sealed receipts pass.
- Report updated: `artifacts/todo6_candidate_a_result.md`.

## Campaign outcome
- Candidate A: confirmed on fresh3 OOD with learned base-error probe gate
  (3/3 strict PASS); hold for sham/null/control promotion review.
- Candidate B: confirmed on fresh 64-item OOD (3/3 strict PASS).
- Candidate C: PASS at n=8 and larger-n n=16 (todo6-v3).
- Candidate D: service-level mount/route/revert demo PASS.
- All sealed artifacts verified by `tools/verify_artifacts.py`.

## Remaining next steps (next campaign)
- Candidate A: run sham/null/prompt-only controls and service-path demo for
  the learned error-probe gate before promotion.
- Optional: further larger-n confirmation for Candidate C per-task p-values.
- Keep all new sealed bundles in `tools/verify_artifacts.py` audit.

## Immediate resource facts
- CPU-only; SmolLM2-135M-Instruct 64-item CE dataset + 32-item eval ~2-3 min.
- Qwen2.5-0.5B-Instruct ~4x slower (32-item eval ~1 min); use max_new=2 and
  small smoke before any 3-seed run.
- Batched socket trainer is default (`--trainer batched`, `--trainer item` kept
  for reproducing older SGD trajectories); manifest/summary now record it.
- Offline audit command: `python tools/verify_artifacts.py`.

## Candidate A — Preserve-capability gate (highest product value)
**Problem:** on competent Qwen2.5-0.5B-Instruct (base 78.1% semantic dev), naive
organ scale 1000 degrades to 50%. A usable product must not destroy known skill.
**Test:** train socket with residual objective or router confidence gate:
- residual target: train delta only on base-wrong training items, or
- confidence/abstention gate: fire organ only when base margin < threshold.
**Smoke budget:** one seed, 16 dev items, max_new=2, <3 min.
**Success:** routed accuracy >= base on dev AND improves base-wrong subset;
invariants + receipt pass.
**Pre-register before OOD:** threshold/method chosen on dev only; OOD untouched.

## Candidate B — New non-semantic task family (cheap, fresh)
**Task options:** balanced word-length parity (`A` even / `B` odd) or balanced
first-letter vowel (`A` vowel / `B` consonant) with new balanced word lists.
**Why:** tests whether the organ learns a rule not already encoded as semantic
word class; also gives Qwen a real gap (screen showed base bias A).
**Smoke budget:** SmolLM seed 0, 32 train / 16 dev items, max_new=2, <2 min.
**Success:** >20 pp over base on dev with p<0.05; then pre-register OOD.

## Candidate C — Library rerun with optimized trainer + PASS criterion
Re-run `tools/run_skill_library.py` after trainer optimization with a fresh
split or explicitly versioned config. Expected wall time ~6-7 min for 8 skills;
only run after preserving old artifact provenance.
**Success:** mean lift >=25 pp, no task degraded, sealed verdict PASS.

## Candidate D — Service-level mount/router/revert demonstration [DONE]
Wire the canonical socket + router loop into `WorkbenchService` mount path
(or a thin operator wrapper) so demo runs through the product surface:
- mount two trained organs through service API,
- route mixed prompts at most one firing,
- revert returns bit-identical base,
- `organforge verify` confirms sealed bundle.
**Budget:** integration work first; smoke with mock/small fixture before model.

## Pre-registration checklist (required before any confirmation/OOD run)
- [x] Freeze skill split hashes and state dev split was already used.
- [x] Freeze model id/fingerprint, bus layer, rank, lr, steps, trainer, scales,
      injection rule, max_new, seeds, conditions, effect floor, alpha.
- [x] Write `artifacts/...preregistration.md` BEFORE touching OOD split.
- [x] Use `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`.
- [x] Verify all resulting `run.db` with `tools/verify_artifacts.py`.

## Commands (canonical)
```bash
# smoke exploration
python tools/run_experiment.py --model-id SmolLM2-135M-Instruct \
  --skill-id hf_semantic_label_instruct --max-train-items 16 --max-eval-items 8 \
  --train-steps 10 --max-new 2 --injection-rule prefill_only \
  --target-mode prefill --parse-completion-only --inference-delta-scale 1000 \
  --use-chat-template --conditions base organ --purpose exploratory \
  --output artifacts/next/smoke

# modular demo
python tools/run_modular_demo.py --per-task-items 8 --output artifacts/next/mod

# offline audit
python tools/verify_artifacts.py

# deterministic checks
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q tests/unit/experiments tests/unit/train tests/unit/skills
```
