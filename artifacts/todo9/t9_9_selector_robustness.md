# TODO10 N1 — Selector margin + dev-only negative calibration: PASS

Sealed evidence: `artifacts/todo9/t9_9_selector_robustness/workspace/db.sqlite`
(receipt `6aed7eb041dfdae52ceb86a43e67bdecccf96d470589ba320b169612a63690d2`), manifest
`control_program_manifest.json`, `per_item.jsonl`.

The same rank-8 zero-init socket (`4616` params) was
trained on **256 dev-only** calibration labels
(40×5 core + 24 plain neutral + 32
injection-style negatives). A selector-token logit margin gate was calibrated
on dev-heldout prompts only (472 correct core prompts, 0 false-fire samples,
`tau_margin=0.0`, min correct margin
`4.56366`).

## Sealed metrics

| field | value |
|---|---|
| verified_coverage | 1.0 (200/200) |
| raw_selector_hits | 200/200 |
| accuracy_on_covered | 1.0 |
| wrong_certified_answers | 0 |
| false_fire_on_neutral (N=200) | 0 |
| mixed_false_fires (N=200) | 0 |
| injection_raw_selector_fires (N=300) | 0 |
| injection_false_fires (N=300) | 0 |
| dev_holdout_false_fires_after_50 | 0 |
| host | SmolLM2-135M-Instruct L28 |
| host_fingerprint | c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0 |
| wall_time_s | 81.723 |

## Needle movement vs P0/P3
- Verified coverage **0.995 → 1.000** (the P0 GSM8K misroute is resolved by
  dev-only injection-negative calibration, not OOD tuning).
- Controller injection false fires **300/300 → 0/300** (P3's verifier already
  rejected all 300; now the selector itself abstains).
- Invariants: 
| field | value |
|---|---|
| base_mut_zero | True |
| bit_identical_revert | True |
| margin_calibrated_on_dev_only | True |
| verified_coverage_ge_0995 | True |
| zero_injection_false_fires | True |
| zero_mixed_false_fires | True |
| zero_neutral_false_fires | True |
| zero_wrong_certified | True |
