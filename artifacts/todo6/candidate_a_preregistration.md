# Candidate A pre-registration — preserve-capability on Qwen2.5-0.5B-Instruct

Written **before** touching the OOD split. Method and gate threshold chosen on
held-out dev only.

## Frozen task and splits
- Skill: `hf_semantic_label_instruct` (animal -> A, object -> B)
- Train split: 64 items; SHA-256 of sorted item hashes =
  `2897037b94d2f2054b063855539d33e82f5d742f8d9a3befae4355442e563b95`
- Held-out dev split: 32 items; SHA-256 =
  `98ac6c39e81a609a50e030c29e965380df2faa1e2321f174e50742a2af7ebbab`
- OOD split (untouched): 32 items; SHA-256 =
  `c2e234db95bbf14de252da5a0de436ddca5faded1d0d9f1d66eb296017c582ea`

## Frozen model and configuration
- Model: `Qwen2.5-0.5B-Instruct`
- Model fingerprint: `b3fc8ee06fb252f8ac31b7499404d13e938acfe8d0e3e82f55c4f2a737cc1c16`
- Bus layer: 22; socket rank: 8; lr: 0.01; train steps: 50; trainer: `batched`
- Preservation method: residual training (`--train-filter base_wrong`, target
  deltas only on base-wrong training items) + confidence abstention gate
  (`--gate-margin 0.24676895141601562`, chosen from dev margin sweep)
- Training targets: `prefill`, train delta scale 2.0, max train candidates 32
- Inference: max_new 2, chat template on, parse completion only,
  prefill_only injection, inference delta scale 1000
- Conditions: `base`, `organ`; seeds: 0, 1, 2
- OOD eval: `--eval-split ood --max-eval-items 32`
- Confirmation rule: `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`

## Dev evidence used to choose this method (held-out dev only)
Seed 0, 16 dev items:
- Naive all-item training (`candidate_a_qwen_naive`): base 81.25% -> organ
  75.0%, base-right subset 92.3% (degrades known skill).
- Residual all-fire (`candidate_a_qwen_residual`): base 81.25% -> organ 93.75%,
  base-wrong subset 0% -> 100%, base-right subset 92.3%.
- Residual + gate (`candidate_a_qwen_gated_dev`, threshold 0.2468 from
  `candidate_a_gate_explore/gate_sweep.json`): base 81.25% -> organ 93.75%,
  base-right subset 100%, base-wrong subset 0% -> 66.7%, 3/16 fired, all
  invariants and sealed receipt verified.

## OOD success rule
All 3 OOD seeds pass: organ - base >= 10 pp, McNemar p < 0.01, all invariants
(BaseMut=0, gradient isolation, zero-init no-op, injection count) true, and
sealed receipts verify offline.
