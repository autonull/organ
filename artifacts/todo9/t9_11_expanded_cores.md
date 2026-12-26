# TODO10 N3 — Expanded 10-core portable control program: PASS

Sealed evidence: `artifacts/todo9/t9_11_expanded_cores/workspace/db.sqlite`
(receipt `e12538b53861f7af9ecaf805daed4767bd11f82dfe0833351efa95c5e78d7e09`), `control_program_manifest.json`,
`per_item.jsonl`. Host `SmolLM2-135M-Instruct` L28
(`c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0`), `4616` controller params
trained on `248` dev-only labels (≤256).

**Relaxed requirements:** coverage and false fires are reported economic
metrics; 0 wrong certified answers, 1.000 accuracy on covered, `BaseMut=0`,
and bit-identical revert stay hard.

| metric | value |
|---|---|
| admitted exact cores | 10 |
| verified coverage | 1.0 (200/200) |
| selector accuracy | 1.0 (200/200) |
| wrong certified answers | 0 |
| false_fire_on_neutral (N=200) | 0 |
| mixed_false_fires (N=200) | 0 |
| injection_false_fires (N=300) | 0 |
| wall_time_s | 55.745 |

## Core table
| core | selector | family | certified / n |
|---|---|---|---|
| ast_boolean | C | boolean_ast | 20 / 20 |
| bbh_boolean | D | boolean_dual_eval | 20 / 20 |
| date_arith | G | exact_datetime_arithmetic | 20 / 20 |
| gsm8k_arith | E | gsm8k_annotated_arithmetic | 20 / 20 |
| json_query | H | exact_json_path | 20 / 20 |
| py_ast_eval | I | dual_arithmetic_eval | 20 / 20 |
| regex_extract | J | exact_regex_table | 20 / 20 |
| unit_convert | F | exact_unit_conversion | 20 / 20 |
| z4_kv_arith | B | kv_arith | 20 / 20 |
| z8_ledger | A | ledger | 20 / 20 |

Invariants: 
| field | value |
|---|---|
| accuracy_on_covered_1 | True |
| base_mut_zero | True |
| bit_identical_revert | True |
| calibration_eval_disjoint | True |
| n_cores_ge_10 | True |
| zero_wrong_certified | True |
