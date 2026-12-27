# TODO10 W10 R4g — Declarative core expansion (`sql_query`): PASS
Sealed evidence: `artifacts/todo9/t9_32_declarative_sql_expansion/run.db`
(receipt `ba415fa5bb5697ee57245883d9020bf3d8d4298dae1b1ba1ed316ac7764152fe`), `workspace/db.sqlite`,
`control_program_manifest.json`, plus frozen offline `receipts/valid/` and
`receipts/mutated/` JSON files.
The existing `sql_query` exact core is expressed as a JSON-only
`organforge-declarative-core-v1` spec (`spec_sha256=4d45d98e8b8ab15e3774ab34a16350dd8ff0818b59ba68898fb40ef4f6d3c37c`) using whitelisted
in-memory read-only SQLite and payload parsing primitives in the fixed
interpreter. No existing core spec digest or manifest changed.
| check | result |
|---|---|
| spec validator safe | True |
| solver prompt categories | systematic 24, generated 1000, malformed 23 |
| solver prompts / mismatches | 1047 / 0 |
| dual-path solved prompts / mismatches | 1024 / 0 |
| cert valid cases / both certified | 600 / 600 |
| cert mutations / both rejected | 4800 / 4800 |
| cert mismatches | 0 |
| frozen sql valid receipts verified | 2/2 |
| frozen sql mutations rejected | 7/7 |
| malicious specs rejected (validator / executor) | 12/12 / 12/12 |
| forbidden static calls / imports | 0 / 0 |
| builtins eval/exec monkeypatched execution | True |
| injection prompt equivalent/rejected | True / True |
| existing sql_query digest unchanged | True |
| existing cidr_arith digest unchanged | True |
| other existing digests unchanged | True / True / True / True / True |
| sealed source manifest still verifies | True |
| manifest declarative spec bound | True |
| spec digest tamper rejected / wrong binding rejected | True / True |
| spec tamper changes program_digest | True |
| served receipts certified & offline verified | 20 / 20 |
| workspace DB CLI verify | True |
| final manifest integrity | True |
| wall time (CPU) | 9.094 s |
- Existing `sql_query` core spec digest:
  `a840bb6633719fc2602a98e9a983ea6e9080ee32e8b76cfa31c4bf5607320d6b` (matches sealed
  `a840bb6633719fc2602a98e9a983ea6e9080ee32e8b76cfa31c4bf5607320d6b`).
- Program digest: `911e15d74327a237a035986d6a157eb0d3c6b6779e573992cbb5a2c0d9805079`.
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
| existing_sql_query_digest_unchanged | True |
| existing_unit_convert_digest_unchanged | True |
| golden_corpus_cli_verify | True |
| golden_corpus_sql_receipts_frozen_verified | True |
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
