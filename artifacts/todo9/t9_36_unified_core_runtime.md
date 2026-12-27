# TODO10 W14 T9_36 — Unified core runtime: PASS
Sealed evidence: `artifacts/todo9/t9_36_unified_core_runtime/run.db`
(receipt `18393dbed973018895ebb868bc8e856f0caf7caa44d9087d8a8c7a73860b806a`), `workspace/db.sqlite`,
`control_program_manifest.json`. One manifest-driven `CoreRuntime` executes
all 10 declarative specs in `incumbent`,
`declarative`, and `dual` modes and emits typed solve/verify/describe/replay
envelopes with optional receipt metadata (`execution_path`, `spec_sha256`,
`dual_check`); legacy manifests, receipts, and golden corpora are unchanged.
| check | result |
|---|---|
| prompts across systematic/generated/malformed | 13387 |
| cross-mode solver/status mismatches | 0 |
| certification valid / mutations checked | 240 / 240 |
| cross-mode certification mismatches | 0 |
| forced dual disagreement all abstain | True |
| tampered declarative spec dual no-fallback | True |
| declarative error in dual abstains | True |
| malicious specs validator / runtime rejected | 100 / 100 of 100 |
| malicious-spec escapes | 0 |
| spec digest mismatch rejected | True |
| legacy manifests verify | True (20) |
| legacy golden valid receipts verify | 50/50 |
| legacy receipt without optional fields verifies | True |
| service/pipeline parity rows | 10/10 |
| CLI execute parity rows | 10/10 |
| CLI solve/describe/serve/pipeline parity | True/True/True/True |
| wrong certified answers | 0 |
| manifest execution modes | {'ast_boolean': 'incumbent', 'bbh_boolean': 'dual', 'calendar_arith': 'incumbent', 'cidr_arith': 'dual', 'date_arith': 'declarative', 'gsm8k_arith': 'incumbent', 'json_query': 'dual', 'py_ast_eval': 'declarative', 'regex_extract': 'incumbent', 'sql_query': 'incumbent', 'unit_convert': 'incumbent', 'z4_kv_arith': 'incumbent', 'z8_ledger': 'incumbent'} |
| final manifest integrity | True |
| wall time (CPU) | 80.747 s |
- Program digest: `891f51e50b9a8b068ed95fe6ad5b4d8e0567451ed4255a8442861badb9cc8863`.
- Core refs: z8_ledger, z4_kv_arith, ast_boolean, bbh_boolean, gsm8k_arith, unit_convert, date_arith, json_query, py_ast_eval, regex_extract, sql_query, cidr_arith, calendar_arith.
Invariants: 
| field | value |
|---|---|
| all_declarative_specs_bound_by_digest | True |
| all_declarative_specs_valid_and_safe | True |
| cli_describe_cards_ok | True |
| cli_execute_parity | True |
| cli_pipeline_parity_ok | True |
| cli_serve_standalone_verify_ok | True |
| cli_solve_envelope_ok | True |
| dual_declarative_error_abstains | True |
| dual_forced_disagreement_all_abstain | True |
| dual_tampered_spec_disagreement_no_fallback | True |
| existing_core_specs_digest_unchanged | True |
| golden_corpus_valid_receipts_verify | True |
| legacy_manifests_unchanged_and_verify | True |
| legacy_receipt_without_optional_fields_verifies | True |
| malicious_specs_all_rejected | True |
| manifest_invalid_mode_rejected | True |
| manifest_missing_spec_mode_rejected | True |
| pre_manifest_integrity_ok | True |
| service_pipeline_offline_parity | True |
| source_manifest_still_verifies | True |
| spec_digest_mismatch_rejected | True |
| workspace_db_offline_verify | True |
| zero_certification_mode_mismatches | True |
| zero_mode_solver_mismatches | True |
