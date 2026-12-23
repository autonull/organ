# Candidate B pre-registration — word-length parity on SmolLM2-135M-Instruct

Written **before** touching the OOD split. Threshold/method chosen on dev only.

## Frozen task and splits
- Skill: `hf_word_length_parity_instruct` (non-semantic: even letter count -> A,
  odd -> B; balanced by answer, word-length parity, and animal/object category).
- Train split: 64 items; SHA-256 of sorted item hashes =
  `38b13fe248c1331a2b01a450254193ea837871f7160a626a6ec50a8aaf4e71d1`
- Held-out dev split: 32 items; SHA-256 =
  `094f8f61552fb7f6c7743063864045ef34bc6428cf1e05128c1d24c52964e84e`
- OOD split (untouched): 32 items; SHA-256 =
  `7b8aa5d236e753f9f2e3ee9b5a1d157f069ef74242d6c1b875ad05ba38216fd9`

## Frozen model and configuration
- Model: `SmolLM2-135M-Instruct`
- Model fingerprint: `c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0`
- Bus layer: 28; socket rank: 8; lr: 0.01; train steps: 50; trainer: `batched`
- Training targets: `prefill`, train delta scale 2.0, max train items 32
- Inference: max_new 2, chat template on, parse completion only,
  prefill_only injection, inference delta scale 1000
- Conditions: `base`, `organ`; seeds: 0, 1, 2
- OOD eval: `--eval-split ood --max-eval-items 32`
- Confirmation rule: `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`

## Dev evidence used to choose this candidate (held-out dev only)
Seed 0, 16 dev items, `artifacts/todo6/candidate_b_smollm_smoke/`:
- Base 31.25% -> organ 68.75% (+37.50 pp), exact McNemar p = 0.03125
- All invariants and sealed receipt verified.

## OOD success rule
All 3 OOD seeds pass: organ - base >= 10 pp, McNemar p < 0.01, all invariants
(BaseMut=0, gradient isolation, zero-init no-op, injection count) true, and
sealed receipts verify offline.
