# Candidate B v2 pre-registration — fresh large OOD panel

Written **before** touching the fresh OOD panel. Method is unchanged from the
v1 dev-chosen parity method; only the OOD panel is expanded on fresh words.

## Frozen task and splits
- Skill: `hf_word_length_parity_fresh_instruct` (same 64 train / 32 held-out
  dev items as v1; fresh OOD panel of 64 new words balanced 32/32 by answer and
  category/parity, disjoint from all v1 and semantic word inventories).
- Train split: 64 items; SHA-256 =
  `f00234171c6699c234da91a52bf254f38ad893d2072b430cec0f84d99064488a`
- Held-out dev split: 32 items; SHA-256 =
  `199d056f929878f594bea6e8f0cbfa82ce9258fe278d48c1abc610173e7b39a7`
- Fresh OOD split (untouched): 64 items; SHA-256 =
  `af6cd1dd6f506fe04c78f44b6b32adb68e27881f6c0919109bb4696e945458a1`

## Frozen model and configuration
- Model: `SmolLM2-135M-Instruct`
- Model fingerprint: `c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0`
- Bus layer: 28; socket rank: 8; lr: 0.01; train steps: 50; trainer: `batched`
- Training targets: `prefill`, train delta scale 2.0, max train items 32,
  all-item training (no preserve gate)
- Inference: max_new 2, chat template on, parse completion only,
  prefill_only injection, inference delta scale 1000
- Conditions: `base`, `organ`; seeds: 0, 1, 2
- OOD eval: `--eval-split ood --max-eval-items 64`
- Confirmation rule: `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`

## Prior dev/OOD evidence
- Dev seed 0 (16 held-out items): base 31.25% -> organ 68.75% (+37.50 pp,
  p=0.03125). Report: `artifacts/todo6_candidate_b_result.md`.
- v1 OOD (32 items, seeds 0/1/2): mean base 12.50% -> organ 45.83%
  (+33.33 pp); 2/3 strict PASS, seed 2 HOLD at p=0.035 (n=32).

## Success rule
All 3 fresh-OOD seeds pass: organ - base >= 10 pp, McNemar p < 0.01, all
invariants (BaseMut=0, gradient isolation, zero-init no-op, injection count)
true, and sealed receipts verify offline.
