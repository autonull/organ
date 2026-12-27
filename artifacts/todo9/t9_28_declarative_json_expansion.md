# TODO10 W6 R4c — Declarative core expansion (`json_query`): PASS
Sealed evidence: `artifacts/todo9/t9_28_declarative_json_expansion/run.db`
(receipt `58fd0a6b9562cb0c8b8f4ac98ce34257290a33b1fa778daa548034ca28c7d6e6`), `workspace/db.sqlite`,
`control_program_manifest.json`.
The existing `json_query` exact core is expressed as a JSON-only
`organforge-declarative-core-v1` spec (`spec_sha256=1ee4f9c58239a7457d1ef30e451fc8590cc8220fc9b990ee8207cda4255ce47f`) with safe
`parse_json`, `json_path`, `json_dumps`, `get_or` expressions and a
prefixed-payload statement in the fixed whitelisted interpreter. No existing
core spec digest or manifest changed.
| check | result |
|---|---|
| spec validator safe | True |
| solver prompt categories | systematic 116, generated 1000, malformed 28 |
| solver prompts / mismatches | 1144 / 0 |
| dual-path solved prompts / mismatches | 1027 / 0 |
| dual-path skipped (missing/empty path) | 6 |
| cert valid cases / both certified | 600 / 600 |
| cert mutations / both rejected | 3000 / 3000 |
| cert mismatches | 0 |
| golden corpus json valid verified | 2/2 |
| golden corpus json mutations rejected | 16/16 |
| malicious specs rejected (validator / executor) | 12/12 / 12/12 |
| forbidden static calls / imports | 0 / 0 |
| builtins eval/exec monkeypatched execution | True |
| injection prompt equivalent/rejected | True / True |
| existing json_query digest unchanged | True |
| existing date_arith / unit_convert digests unchanged | True / True |
| sealed source manifest still verifies | True |
| manifest declarative spec bound | True |
| spec digest tamper rejected / wrong binding rejected | True / True |
| spec tamper changes program_digest | True |
| served receipts certified & offline verified | 20 / 20 |
| workspace DB CLI verify | True |
| final manifest integrity | True |
| wall time (CPU) | 2.797 s |
- Existing `json_query` core spec digest:
  `bc7c2d77ace477691c2ace4d3456e521f8e48a247397542dccc0cfc34af56d77` (matches sealed
  `bc7c2d77ace477691c2ace4d3456e521f8e48a247397542dccc0cfc34af56d77`).
- Program digest: `56614cbba7d79ef899cefe8169e757008eae6dcef0262c9f9b0d5c1e310ed980`.
Invariants: 
| field | value |
|---|---|
| builtins_eval_exec_not_used | True |
| existing_all_core_specs_digest_unchanged | True |
| existing_date_arith_digest_unchanged | True |
| existing_json_query_digest_unchanged | True |
| existing_unit_convert_digest_unchanged | True |
| golden_corpus_json_receipts_verified | True |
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
