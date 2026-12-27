# TODO10 W13 R4i/C4 — New declarative calendar/recurrence core: PASS
Sealed evidence: `artifacts/todo9/t9_35_declarative_calendar_core/run.db`
(receipt `7dbadf6cc884a5b934885164b079d924b4600b8368fad60c7d8b409772e1df75`), `workspace/db.sqlite`,
`control_program_manifest.json`, plus frozen offline `receipts/valid/` (4) and
`receipts/mutated/` (14).
Admits a new exact core `calendar_arith` (selector `S`, core
spec digest `2e03f630e78435ec5d976c20d3c50da81987bd104c85dbeea4644ccf6e997b26`) with a hand-written oracle, independent
pure-arithmetic dual path, and JSON-only declarative spec
(`spec_sha256=d12986219e91ca0e6456b9dcf1efa068060b9051b2130ec71dc9627994958092`). Operations: weekday, month_days,
add_business_days, next_weekday, nth_weekday, month_shift, recurrence. Existing
12 core digests and sealed manifests are unchanged.
| check | result |
|---|---|
| spec validator safe | True |
| new core selector unique | True |
| solver prompt categories | systematic 34, generated 1050, malformed 30 |
| solver prompts / mismatches | 1114 / 0 |
| dual-path solved prompts / mismatches | 1084 / 0 |
| cert valid cases / both certified | 600 / 600 |
| cert mutations / both rejected | 3600 / 3600 |
| cert mismatches | 0 |
| frozen calendar valid receipts verified | 4/4 |
| frozen calendar mutations rejected | 14/14 |
| malicious specs rejected (validator / executor) | 16/16 / 16/16 |
| forbidden static calls / imports | 0 / 0 |
| builtins eval/exec monkeypatched execution | True |
| injection prompt equivalent/rejected | True / True |
| existing 12 core digests unchanged | True |
| existing sealed core-specs digest unchanged | True |
| sealed source manifest still verifies | True |
| manifest declarative core bound | True |
| spec digest tamper / wrong binding rejected | True / True |
| spec tamper changes program_digest | True |
| spec tamper semantic mismatch detected | True |
| served receipts certified & offline verified | 20 / 20 |
| workspace DB CLI verify | True |
| final manifest integrity | True |
| wall time (CPU) | 10.24 s |
- Program digest: `5844da93e330e25fd5f9aa88e3609ff66c0f41501c705eec8d3b7eeeefd8e0e1`.
- Core refs: z8_ledger, z4_kv_arith, ast_boolean, bbh_boolean, gsm8k_arith, unit_convert, date_arith, json_query, py_ast_eval, regex_extract, sql_query, cidr_arith, calendar_arith.
Invariants: 
| field | value |
|---|---|
| builtins_eval_exec_not_used | True |
| existing_all_core_spec_digests_unchanged | True |
| existing_core_specs_digest_unchanged | True |
| golden_corpus_calendar_receipts_frozen_verified | True |
| golden_corpus_cli_verify | True |
| injection_prompt_equivalent_and_rejected | True |
| malicious_specs_all_rejected | True |
| manifest_declarative_core_bound | True |
| manifest_spec_digest_tamper_rejected | True |
| manifest_tamper_changes_program_digest | True |
| manifest_tamper_is_structural_valid_but_semantic_detected | True |
| manifest_wrong_core_binding_rejected | True |
| mutations_rejected_by_both | True |
| new_core_registered_with_unique_selector | True |
| sealed_source_manifest_still_verifies | True |
| served_receipts_certified_verified | True |
| spec_valid_and_safe | True |
| static_no_forbidden_calls_or_imports | True |
| valid_derivations_certified_by_both | True |
| workspace_db_offline_verify | True |
| zero_certifier_mismatches | True |
| zero_dual_path_mismatches | True |
| zero_solver_mismatches | True |
