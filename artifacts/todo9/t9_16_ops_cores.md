# TODO10 W1 C1+C2 — 12-core ops exact program: PASS
Sealed evidence: `artifacts/todo9/t9_16_ops_cores/workspace/db.sqlite`
(receipt `34afa4f6393ebd9e9a664d4b55efcea4d812d5513e09a5def8cf1c5fa709af0d`), `control_program_manifest.json`,
`per_item.jsonl`. Host `SmolLM2-135M-Instruct` L28
(`c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0`), `4616` controller params
trained on `240` dev-only labels (≤256).
Adds two certifiable cores: read-only `sql_query` (in-memory SQLite with a
read-only authorizer) and `cidr_arith` (IPv4/IPv6 CIDR math), selectors **K/L**.
Coverage and false fires are reported economic metrics; soundness is hard.
| metric | value |
|---|---|
| admitted exact cores | 12 |
| verified coverage | 1.0 (240/240) |
| selector accuracy | 1.0 (240/240) |
| wrong certified answers | 0 |
| false_fire_on_neutral (N=200) | 0 |
| mixed_false_fires (N=200) | 0 |
| injection_false_fires (N=300) | 0 |
| SQL write/network attempts rejected | 6/6 |
| wall_time_s | 59.522 |
## Core table
| core | selector | family | certified / n | selector hits |
|---|---|---|---|---|
| ast_boolean | C | boolean_ast | 20 / 20 | 20 |
| bbh_boolean | D | boolean_dual_eval | 20 / 20 | 20 |
| cidr_arith | L | exact_cidr_math | 20 / 20 | 20 |
| date_arith | G | exact_datetime_arithmetic | 20 / 20 | 20 |
| gsm8k_arith | E | gsm8k_annotated_arithmetic | 20 / 20 | 20 |
| json_query | H | exact_json_path | 20 / 20 | 20 |
| py_ast_eval | I | dual_arithmetic_eval | 20 / 20 | 20 |
| regex_extract | J | exact_regex_table | 20 / 20 | 20 |
| sql_query | K | exact_readonly_sql | 20 / 20 | 20 |
| unit_convert | F | exact_unit_conversion | 20 / 20 | 20 |
| z4_kv_arith | B | kv_arith | 20 / 20 | 20 |
| z8_ledger | A | ledger | 20 / 20 | 20 |
SQL safety checks: 
| field | value |
|---|---|
| attach | True |
| delete | True |
| drop | True |
| multi_statement | True |
| pragma | True |
| update | True |
Invariants: 
| field | value |
|---|---|
| accuracy_on_covered_1 | True |
| base_mut_zero | True |
| bit_identical_revert | True |
| calibration_budget_le_256 | True |
| calibration_eval_disjoint | True |
| n_cores_eq_12 | True |
| sql_write_attempts_rejected | True |
| zero_wrong_certified | True |
