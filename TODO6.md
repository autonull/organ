# TODO6.md — Prepared Next Campaign (Economical, High-Signal)

**Status:** Candidate D implemented and smoke-verified 2026-12-23. Candidates
A/B/C not launched yet.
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
- [ ] Candidate A — preserve-capability gate (next highest product value).
- [ ] Candidate B — non-semantic task family.
- [ ] Candidate C — optimized 8-skill library rerun with PASS criterion.
- [ ] Pre-registration checklist below (only required before confirmation/OOD).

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
- [ ] Freeze skill split hashes and state dev split was already used.
- [ ] Freeze model id/fingerprint, bus layer, rank, lr, steps, trainer, scales,
      injection rule, max_new, seeds, conditions, effect floor, alpha.
- [ ] Write `artifacts/...preregistration.md` BEFORE touching OOD split.
- [ ] Use `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`.
- [ ] Verify all resulting `run.db` with `tools/verify_artifacts.py`.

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
