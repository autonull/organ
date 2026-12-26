# TODO10 W1 C5 — Certified pipeline planner: PASS
Sealed evidence: `artifacts/todo9/t9_17_pipeline_planner/workspace/db.sqlite`
(receipt `177c8c202a530cb1e3c7cd572d7a70ff823b5424868da1f86834b15791358581`), `control_program_manifest.json`,
`receipts/*.json`, `per_item.jsonl`. Host `SmolLM2-135M-Instruct` L28
(`c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0`), `4616` controller params
trained on `216` dev-only labels (≤256).
One rank-8 socket selects among 12 exact-core tokens (`A..L`), three
manifest-authorized two-step pipeline tokens (`M/N/O`), or `Q` abstain.
`execute_authorized_pipeline` runs only manifest-authorized chains through
`execute_pipeline`, then every certified receipt is verified offline.
| metric | value |
|---|---|
| core coverage | 0.9916666666666667 (119/120) |
| pipeline coverage | 1.0 (60/60) |
| pipeline selector hits | 60 / 60 |
| wrong certified answers | 0 |
| pipeline receipts verified offline | 60 / 60 |
| chain types selected | 3 (convert_then_eval, extract_then_date, json_then_convert) |
| false_fire_on_neutral (N=200) | 0 |
| injection_false_fires (N=300) | 0 |
| wall_time_s | 49.464 |
## Authorized chains
| chain | token | n | certified | selector hits | offline verified | wrong |
|---|---|---|---|---|---|---|
| convert_then_eval | M | 20 | 20 | 20 | 20 | 0 |
| extract_then_date | O | 20 | 20 | 20 | 20 | 0 |
| json_then_convert | N | 20 | 20 | 20 | 20 | 0 |
Invariants: 
| field | value |
|---|---|
| all_3_chain_types_selected | True |
| all_certified_pipelines_offline_verified | True |
| base_mut_zero | True |
| bit_identical_revert | True |
| calibration_budget_le_256 | True |
| calibration_eval_disjoint | True |
| manifest_integrity_ok | True |
| n_chain_types_eq_3 | True |
| n_cores_eq_12 | True |
| zero_wrong_certified | True |
