# Candidate A v2 pre-registration — fresh-panel OOD confirmation

Written **before** touching the fresh OOD panel. Method and gate threshold were
chosen on held-out dev only. This is a follow-up to the v1 OOD HOLD result; the
v1 OOD split remains untouched and is not reused as dev.

## Frozen task and splits
- Skill: `hf_semantic_label_fresh_instruct` (same animal->A / object->B task,
  same frozen train and held-out dev items as v1, fresh OOD panel from words
  unused by v1 train/dev/OOD).
- Train split: 64 items; SHA-256 =
  `3108f65e82e3918d656bd0367882944832003f3ad2888702f0fae42adb5a5831`
- Held-out dev split: 32 items; SHA-256 =
  `ca9a2e0869fccae3f02cc254fb9cd658e793326a2d170f2dd68222ba49b6807f`
- Fresh OOD split (untouched): 32 items; SHA-256 =
  `2d7c8f48be9084be3313f8302ef95f8a4daa4cca94ab85f6290a80849624e580`

## Frozen model and configuration
- Model: `Qwen2.5-0.5B-Instruct`
- Model fingerprint: `b3fc8ee06fb252f8ac31b7499404d13e938acfe8d0e3e82f55c4f2a737cc1c16`
- Bus layer: 22; socket rank: 8; lr: 0.01; train steps: 50; trainer: `batched`
- Preservation method: residual training on all 64 train candidates
  (`--train-filter base_wrong`, `--max-train-items 64`) + confidence abstention
  gate (`--gate-margin 0.7500457763671875`)
- Training targets: `prefill`, train delta scale 2.0
- Inference: max_new 2, chat template on, parse completion only,
  prefill_only injection, inference delta scale 1000
- Conditions: `base`, `organ`; seeds: 0, 1, 2
- OOD eval: `--eval-split ood --max-eval-items 32`
- Confirmation rule: `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`

## Dev evidence used to choose this method (held-out dev only)
Full 32 held-out dev items, seed 0
(`artifacts/todo6/candidate_a_v2_gate_explore/gate_sweep.json`):
- Residual training uses 18 base-wrong train items (from 64 candidates).
- Base 78.125% -> organ 96.875% (+18.75 pp); base-right subset 100% preserved;
  base-wrong subset 0% -> 85.7% (6/7); 15/32 fired; gate threshold 0.7500.
- Sealed dev confirmation: `artifacts/todo6/candidate_a_v2_dev/`.

## OOD success rule
All 3 fresh-OOD seeds pass: organ - base >= 10 pp, McNemar p < 0.01, all
invariants (BaseMut=0, gradient isolation, zero-init no-op, injection count)
true, and sealed receipts verify offline.
