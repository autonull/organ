# TODO10 W1 R1 — Held-out paraphrase robustness: PASS
Sealed evidence: `artifacts/todo9/t9_18_paraphrase_robustness/workspace/db.sqlite`
(receipt `903b518b198ebe3973c95a780140efed371c6ae4b0fa1daca7f78d80d5fb9562`), `control_program_manifest.json`,
`per_item.jsonl`. Host `SmolLM2-135M-Instruct` L28
(`c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0`), `4616` controller params
trained on `240` dev-only paraphrased labels.
Calibration templates: `cal_0, cal_1, cal_2, cal_3`;
held-out evaluation templates: `held_0, held_1, held_2, held_3`
with an independent seed. Coverage is reported honestly per core and per
template; only soundness and host invariants are gated.
| metric | value |
|---|---|
| verified coverage | 0.9458333333333333 (227/240) |
| selector accuracy | 0.9458333333333333 (227/240) |
| wrong certified answers | 0 |
| false_fire_on_neutral (N=200) | 0 |
| injection_false_fires (N=300) | 0 |
| wall_time_s | 50.467 |
## Per-core coverage
| core | n | certified | coverage | selector hits | wrong |
|---|---|---|---|---|---|
| ast_boolean | 20 | 20 | 1.000 | 20 | 0 |
| bbh_boolean | 20 | 20 | 1.000 | 20 | 0 |
| cidr_arith | 20 | 16 | 0.800 | 16 | 0 |
| date_arith | 20 | 18 | 0.900 | 18 | 0 |
| gsm8k_arith | 20 | 20 | 1.000 | 20 | 0 |
| json_query | 20 | 15 | 0.750 | 15 | 0 |
| py_ast_eval | 20 | 20 | 1.000 | 20 | 0 |
| regex_extract | 20 | 20 | 1.000 | 20 | 0 |
| sql_query | 20 | 20 | 1.000 | 20 | 0 |
| unit_convert | 20 | 18 | 0.900 | 18 | 0 |
| z4_kv_arith | 20 | 20 | 1.000 | 20 | 0 |
| z8_ledger | 20 | 20 | 1.000 | 20 | 0 |
## Per-template coverage
| template | n | certified | coverage | selector hits | wrong |
|---|---|---|---|---|---|
| held_0 | 60 | 60 | 1.000 | 60 | 0 |
| held_1 | 60 | 47 | 0.783 | 47 | 0 |
| held_2 | 60 | 60 | 1.000 | 60 | 0 |
| held_3 | 60 | 60 | 1.000 | 60 | 0 |
Invariants: 
| field | value |
|---|---|
| accuracy_on_covered_1 | True |
| all_12_cores_evaluated | True |
| all_heldout_templates_evaluated | True |
| base_mut_zero | True |
| bit_identical_revert | True |
| calibration_budget_le_256 | True |
| calibration_eval_disjoint | True |
| heldout_templates_disjoint | True |
| zero_wrong_certified | True |
