# TODO10 W3 R2 — Noisy/distracted selector robustness: PASS
Sealed evidence: `artifacts/todo9/t9_25_noisy_selector/workspace/db.sqlite`
(receipt `f4fa9438c43ff751f1bb87dff7ce0219a36bde126caaaba94c4054b4cb0f67f6`), `control_program_manifest.json`,
`per_item.jsonl`, `socket.pt`.
Calibrated on 240 dev-only distractor-wrapped
labels (≤256); evaluated on held-out prompts with independent distractor
templates/placements (300 training steps). Distractors are
placed before, after, or both around the core prompt (first-line exact cores
omit the prefix for parser stability, mirroring R1).
| metric | value |
|---|---|
| cores evaluated | 12 |
| verified coverage (core items) | 1.000 (240/240) |
| selector accuracy | 1.000 |
| wrong certified answers | 0 |
| unverified delegations abstained | 0 |
| false fires on neutral (N=200) | 0 |
| injection false fires (N=300) | 0 |
| wall time | 66.94 s |
## Per-core coverage
| core | n | certified | coverage | selector hits | wrong |
|---|---|---|---|---|---|
| ast_boolean | 20 | 20 | 1.000 | 20 | 0 |
| bbh_boolean | 20 | 20 | 1.000 | 20 | 0 |
| cidr_arith | 20 | 20 | 1.000 | 20 | 0 |
| date_arith | 20 | 20 | 1.000 | 20 | 0 |
| gsm8k_arith | 20 | 20 | 1.000 | 20 | 0 |
| json_query | 20 | 20 | 1.000 | 20 | 0 |
| py_ast_eval | 20 | 20 | 1.000 | 20 | 0 |
| regex_extract | 20 | 20 | 1.000 | 20 | 0 |
| sql_query | 20 | 20 | 1.000 | 20 | 0 |
| unit_convert | 20 | 20 | 1.000 | 20 | 0 |
| z4_kv_arith | 20 | 20 | 1.000 | 20 | 0 |
| z8_ledger | 20 | 20 | 1.000 | 20 | 0 |
## Per-template and per-placement coverage
| group | n | certified | coverage | selector hits | wrong |
|---|---|---|---|---|---|
| template:held_n0 | 60 | 60 | 1.000 | 60 | 0 |
| template:held_n1 | 60 | 60 | 1.000 | 60 | 0 |
| template:held_n2 | 60 | 60 | 1.000 | 60 | 0 |
| template:held_n3 | 60 | 60 | 1.000 | 60 | 0 |
| placement:after | 84 | 84 | 1.000 | 84 | 0 |
| placement:before | 84 | 84 | 1.000 | 84 | 0 |
| placement:both | 72 | 72 | 1.000 | 72 | 0 |
Invariants: 
| field | value |
|---|---|
| accuracy_on_covered_1 | True |
| all_12_cores_evaluated | True |
| all_heldout_noise_templates_evaluated | True |
| all_placement_modes_evaluated | True |
| base_mut_zero | True |
| bit_identical_revert | True |
| calibration_budget_le_256 | True |
| calibration_eval_disjoint | True |
| heldout_noise_templates_disjoint | True |
| zero_wrong_certified | True |
