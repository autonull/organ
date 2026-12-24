# Candidate A v3 pre-registration — large fresh OOD panel (64 items)

Written **before** touching the large fresh OOD panel. Method and threshold are
unchanged from the dev-chosen Candidate A v2 method; this run tests whether the
v2 +28.1 pp effect reaches strict significance on a larger fresh OOD panel.

## Frozen task and splits
- Skill: `hf_semantic_label_large_instruct` (same animal->A / object->B task
  and v1 train/dev items; 64-word OOD panel from new words disjoint from v1
  train/dev/OOD and v2 fresh OOD).
- Train split: 64 items; SHA-256 =
  `31738f2459c39d88a37fd33ae7d43cdeaef4f1b822ada9d3786ddd2316b86cbe`
- Held-out dev split: 32 items; SHA-256 =
  `a9dd7f1523edb65f008c45717b03ad3c4e5dc92d193e31f19c443856bceaa38d`
- Large fresh OOD split (untouched): 64 items; SHA-256 =
  `a48e4f43815f3d570ae1f4ad612ccb473defdbe62ca6dbd35b5dcaaa06895692`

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
- OOD eval: `--eval-split ood --max-eval-items 64`
- Confirmation rule: `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`

## Prior dev/OOD evidence
- Dev (full 32 held-out items, seed 0): base 78.13% -> organ 96.88%
  (+18.75 pp), base-right 100%, base-wrong 85.7%; sealed receipt/invariants
  pass. Report: `artifacts/todo6_candidate_a_result.md`.
- v2 fresh OOD (32 items, seeds 0/1/2): base 56.25% -> organ 84.38%
  (+28.13 pp, net +9, p=0.02246), base-right 88.9% (2/18 degraded),
  base-wrong 78.6% (11/14 fixed), strict HOLD because p >= 0.01.

## Success rule
All 3 large fresh-OOD seeds pass: organ - base >= 10 pp, McNemar p < 0.01, all
invariants (BaseMut=0, gradient isolation, zero-init no-op, injection count)
true, and sealed receipts verify offline.
