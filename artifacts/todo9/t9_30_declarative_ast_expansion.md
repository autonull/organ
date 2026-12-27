# TODO10 W8 R4e — Declarative core expansion (`py_ast_eval`): PASS
Sealed evidence: `artifacts/todo9/t9_30_declarative_ast_expansion/run.db`
(receipt `8ae184550d160f7c37742e10ccf67723fe618509949cd0a50a4c0c9738205e91`), `workspace/db.sqlite`,
`control_program_manifest.json`.
The existing `py_ast_eval` exact core is expressed as a JSON-only
`organforge-declarative-core-v1` spec (`spec_sha256=56d2504433427bd4331dea4833901962aa11239c9b196372f2030b0f7a8bd251`) using a
whitelisted arithmetic tokenizer/parser primitive with two independent
evaluators (float + exact Fraction) and safe first-line/after/strip
expressions in the fixed interpreter. No existing core spec digest or manifest
changed.
| check | result |
|---|---|
| spec validator safe | True |
| solver prompt categories | systematic 32, generated 1000, malformed 29 |
| solver prompts / mismatches | 1061 / 0 |
| dual-path solved prompts / mismatches | 1032 / 0 |
| dual-path skipped (exponent notation) | 1 |
| cert valid cases / both certified | 600 / 600 |
| cert mutations / both rejected | 3000 / 3000 |
| cert mismatches | 0 |
| golden corpus ast valid verified | 2/2 |
| golden corpus ast mutations rejected | 16/16 |
| malicious specs rejected (validator / executor) | 12/12 / 12/12 |
| forbidden static calls / imports | 0 / 0 |
| builtins eval/exec monkeypatched execution | True |
| injection prompt equivalent/rejected | True / True |
| existing py_ast_eval digest unchanged | True |
| existing regex/json/date/unit digests unchanged | True / True / True / True |
| sealed source manifest still verifies | True |
| manifest declarative spec bound | True |
| spec digest tamper rejected / wrong binding rejected | True / True |
| spec tamper changes program_digest | True |
| served receipts certified & offline verified | 20 / 20 |
| workspace DB CLI verify | True |
| final manifest integrity | True |
| wall time (CPU) | 2.908 s |
- Existing `py_ast_eval` core spec digest:
  `3e2b793c7d996d359d096b9d63677512d31d0c705cd0c61ff5a9233fa3d85bb1` (matches sealed
  `3e2b793c7d996d359d096b9d63677512d31d0c705cd0c61ff5a9233fa3d85bb1`).
- Program digest: `d1e6ee87238c916ded48256d75e6d7427e4c70d59e3973a341f006a2c80ae8b9`.
Invariants: 
| field | value |
|---|---|
| builtins_eval_exec_not_used | True |
| existing_all_core_specs_digest_unchanged | True |
| existing_date_arith_digest_unchanged | True |
| existing_json_query_digest_unchanged | True |
| existing_py_ast_eval_digest_unchanged | True |
| existing_regex_extract_digest_unchanged | True |
| existing_unit_convert_digest_unchanged | True |
| golden_corpus_ast_receipts_verified | True |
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
