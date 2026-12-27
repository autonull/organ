# TODO10 W9 R4f — Declarative core expansion (`cidr_arith`): PASS
Sealed evidence: `artifacts/todo9/t9_31_declarative_cidr_expansion/run.db`
(receipt `3599190d6ade8ace60ec9254dd7b0ad254febf813fbded89def32da3ef6e3c76`), `workspace/db.sqlite`,
`control_manifest.json` / `control_program_manifest.json`, plus frozen offline
`receipts/valid/` and `receipts/mutated/` JSON files.
The existing `cidr_arith` exact core is expressed as a JSON-only
`organforge-declarative-core-v1` spec (`spec_sha256=d39af74e908489f678d50fae3b689fffde13f6b2c98b9141a62c2c283d1b0444`) using whitelisted
`ipaddress` and sorted-field primitives in the fixed interpreter. No existing
core spec digest or manifest changed.
| check | result |
|---|---|
| spec validator safe | True |
| solver prompt categories | systematic 37, generated 1000, malformed 33 |
| solver prompts / mismatches | 1070 / 0 |
| dual-path solved prompts / mismatches | 1037 / 0 |
| cert valid cases / both certified | 600 / 600 |
| cert mutations / both rejected | 3000 / 3000 |
| cert mismatches | 0 |
| frozen cidr valid receipts verified | 2/2 |
| frozen cidr mutations rejected | 7/7 |
| malicious specs rejected (validator / executor) | 12/12 / 12/12 |
| forbidden static calls / imports | 0 / 0 |
| builtins eval/exec monkeypatched execution | True |
| injection prompt equivalent/rejected | True / True |
| existing cidr_arith digest unchanged | True |
| other existing digests unchanged | True / True / True / True / True |
| sealed source manifest still verifies | True |
| manifest declarative spec bound | True |
| spec digest tamper rejected / wrong binding rejected | True / True |
| spec tamper changes program_digest | True |
| served receipts certified & offline verified | 20 / 20 |
| workspace DB CLI verify | True |
| final manifest integrity | True |
| wall time (CPU) | 6.94 s |
- Existing `cidr_arith` core spec digest:
  `74f2cf7a78d368e21221c24e19765999b26946f071e9d56edbd3edbcff0f738c` (matches sealed
  `74f2cf7a78d368e21221c24e19765999b26946f071e9d56edbd3edbcff0f738c`).
- Program digest: `01321ecb3cbd2e841689247987414fe32d5f7224c201e9529fee01009f2c5fb6`.
Invariants: 
| field | value |
|---|---|
| builtins_eval_exec_not_used | True |
| existing_all_core_specs_digest_unchanged | True |
| existing_cidr_arith_digest_unchanged | True |
| existing_date_arith_digest_unchanged | True |
| existing_json_query_digest_unchanged | True |
| existing_py_ast_eval_digest_unchanged | True |
| existing_regex_extract_digest_unchanged | True |
| existing_unit_convert_digest_unchanged | True |
| golden_corpus_cidr_receipts_frozen_verified | True |
| golden_corpus_cli_verify | True |
| injection_prompt_equivalent_and_rejected | True |
| malicious_specs_all_rejected | True |
| manifest_declarative_core_bound | True |
| manifest_spec_digest_tamper_rejected | True |
| manifest_tamper_changes_program_digest | True |
| manifest_tamper_is_structural_valid_but_semantic_detected | True |
| manifest_wrong_core_binding_rejected | True |
| mutations_rejected_by_both | True |
| sealed_source_manifest_still_verifies | True |
| served_receipts_certified_verified | True |
| spec_valid_and_safe | True |
| static_no_forbidden_calls_or_imports | True |
| valid_derivations_certified_by_both | True |
| workspace_db_offline_verify | True |
| zero_certifier_mismatches | True |
| zero_dual_path_mismatches | True |
| zero_solver_mismatches | True |
