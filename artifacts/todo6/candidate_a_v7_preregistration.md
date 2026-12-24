# Candidate A v7 pre-registration — learned base-error probe gate on fresh3 OOD

Written **before** touching the fresh3 OOD panel. Probe configuration and gate
threshold were chosen on held-out dev only.

## Frozen task and splits
- Skill: `hf_semantic_label_fresh3_instruct` (same animal->A / object->B task
  and v1 train/dev items; 64-word OOD panel from new words disjoint from all
  prior semantic and parity inventories).
- Train split: 64 items; SHA-256 =
  `511e57a745563ba964bf3578df234bc953d7ec7a523fb8232e1c7abc0b70dd2d`
- Held-out dev split: 32 items; SHA-256 =
  `7e60c7e2649c4377f7616ce24c484c86cbf79cc820786394f0c4edde154736c2`
- Fresh3 OOD split (untouched): 64 items; SHA-256 =
  `3fbf7af54bbed42ccb4b7f4b803bdda5a8000d27af4526c64404fb32cfa6079d`

## Frozen model and configuration
- Model: `Qwen2.5-0.5B-Instruct`
- Model fingerprint: `b3fc8ee06fb252f8ac31b7499404d13e938acfe8d0e3e82f55c4f2a737cc1c16`
- Bus layer: 22; socket rank: 8; lr: 0.01; train steps: 50; trainer: `batched`
- Preservation method: residual training on all 64 train candidates
  (`--train-filter base_wrong`, `--max-train-items 64`) + learned linear
  base-error probe abstention gate
- Probe: `artifacts/todo6/candidate_a_v7_probe_dev/best_probe.json`
  SHA-256 `7d50853536ff7bfd7958a70b1c29ea057ddba1100a2969293ab97108ac47ffe4`
  (standardized linear logistic probe on bus-layer last-token hidden states,
  l2=0.1, pos_weight=1.0, 300 full-batch Adam steps, lr=0.1, seed 0, trained
  on 64 train candidates with base-correctness labels: 18 wrong / 46 right)
- Gate threshold: **4.914898872375488** (dev-selected as the highest-accuracy
  rule with base-right subset = 100% and base-wrong subset > 0; fires 14/32 dev)
- Training targets: `prefill`, train delta scale 2.0
- Inference: max_new 2, chat template on, parse completion only,
  prefill_only injection, inference delta scale 1000
- Conditions: `base`, `organ`; seeds: 0, 1, 2
- OOD eval: `--eval-split ood --max-eval-items 64`
- Confirmation rule: `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`

## Prior dev and seen-panel evidence (not confirmation)
- Dev held-out 32: base 78.13% -> probe-gated organ 96.88% (+18.75 pp),
  base-right 100%, base-wrong 85.7%, 14/32 fired; invariants pass.
- Diagnostic with frozen probe/threshold on already-seen fresh2 panel:
  base 59.38% -> 76.56% (+17.19 pp, net +11, exact McNemar p=0.000977),
  base-right 100%, base-wrong 42.3%. Diagnostic only.

## Success rule
All 3 fresh3-OOD seeds pass: organ - base >= 10 pp, McNemar p < 0.01, all
invariants (BaseMut=0, gradient isolation, zero-init no-op, injection count)
true, and sealed receipts verify offline.
