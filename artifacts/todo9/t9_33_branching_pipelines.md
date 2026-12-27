# TODO10 W11 C6 — Branching pipelines: PASS
Sealed evidence: `artifacts/todo9/t9_33_branching_pipelines/run.db`
(receipt `3a8a5391495b1d8a58fef1ee0d5e7813f1258fa3e18b0804035c01f6873d5f4d`), `control_program_manifest.json`,
`cli_branch_receipt.json`, plus frozen offline `receipts/valid/` (7) and
`receipts/mutated/` (12).
Manifest-authorized pipelines now support deterministic nested branches on a
field or the previous certified answer (`equals`/`prefix`/`in`; ≤4 nested
levels, ≤64 nodes, unique branch ids). Linear `organforge-pipeline-receipt-v1`
receipts are unchanged; branching emits v2 receipts with a replay-checked
decision log (node/parent/rule/value/prev-link/order) bound by the receipt hash.
| check | result |
|---|---|
| source manifest still verifies | True |
| existing linear receipts verified | 60/60 |
| existing core-specs digest unchanged | True |
| branch specs validate | True |
| generated branch cases certified | 97/97 (dates 40, metrics 57) |
| wrong certified / route mismatches | 0 / 0 |
| branch receipts verified offline | 97/97 |
| negative branch cases rejected | True |
| batch equals sequential receipts | True |
| frozen valid branch receipts verified | 7/7 |
| frozen mutated branch receipts rejected | 12/12 |
| CLI plan branch + offline verify | True / True |
| frozen valid CLI verify | True (7) |
| manifest branch core tamper rejected | True |
| manifest branch rule tamper rejected | True |
| manifest duplicate branch id rejected | True |
| manifest pipeline token tamper rejected | True |
| limited core-refs / tampered branch exec rejected | `pipeline_spec_invalid` / `pipeline_spec_invalid` |
| final manifest integrity | True |
| wall time (CPU) | 17.432 s |
- Program digest: `024dc94079db1216392a136b5279646475787181fe647cfa66faec6463244056`.
Invariants: 
| field | value |
|---|---|
| all_branch_receipts_verified_offline | True |
| all_generated_branch_cases_certified | True |
| batch_matches_sequential_receipts | True |
| branch_specs_validate | True |
| cli_plan_and_offline_verify | True |
| existing_core_specs_digest_unchanged | True |
| existing_linear_pipeline_receipts_verified | True |
| golden_branch_receipts_frozen_verified | True |
| limited_core_refs_exec_rejected | True |
| manifest_branch_core_tamper_rejected | True |
| manifest_branch_rule_tamper_rejected | True |
| manifest_declarative_branch_pipelines_bound | True |
| manifest_duplicate_branch_id_rejected | True |
| manifest_pipeline_token_tamper_rejected | True |
| negative_branch_cases_rejected | True |
| post_manifest_integrity | True |
| source_manifest_still_verifies | True |
| tampered_branch_exec_rejected | True |
| zero_branch_route_mismatches | True |
| zero_wrong_certified | True |
