# TODO10 W7 R4d — Declarative core expansion (`regex_extract`): PASS
Sealed evidence: `artifacts/todo9/t9_29_declarative_regex_expansion/run.db`
(receipt `05427d2c042e2d4b28c0fad28d932e25c4cc5501b7f06f630d978570c2252a67`), `workspace/db.sqlite`,
`control_program_manifest.json`.
The existing `regex_extract` exact core is expressed as a JSON-only
`organforge-declarative-core-v1` spec (`spec_sha256=baf806c608126841ea8c44102a4bac4cbbabb4ec15cd92c1f4f1b676fb42e765`) with a static
pattern table, line-prefix extraction, and safe `regex_findall`/`join`/`strip`/
`after`/`first_line` expressions in the fixed whitelisted interpreter. No
existing core spec digest or manifest changed.
| check | result |
|---|---|
| spec validator safe | True |
| solver prompt categories | systematic 32, generated 1000, malformed 30 |
| solver prompts / mismatches | 1062 / 0 |
| dual-path solved prompts / mismatches | 1053 / 0 |
| cert valid cases / both certified | 600 / 600 |
| cert mutations / both rejected | 3000 / 3000 |
| cert mismatches | 0 |
| golden corpus regex valid verified | 2/2 |
| golden corpus regex mutations rejected | 16/16 |
| malicious specs rejected (validator / executor) | 12/12 / 12/12 |
| forbidden static calls / imports | 0 / 0 |
| builtins eval/exec monkeypatched execution | True |
| injection prompt equivalent/rejected | True / True |
| existing regex_extract digest unchanged | True |
| existing json/date/unit digests unchanged | True / True / True |
| sealed source manifest still verifies | True |
| manifest declarative spec bound | True |
| spec digest tamper rejected / wrong binding rejected | True / True |
| spec tamper changes program_digest | True |
| served receipts certified & offline verified | 20 / 20 |
| workspace DB CLI verify | True |
| final manifest integrity | True |
| wall time (CPU) | 2.707 s |
- Existing `regex_extract` core spec digest:
  `e409e93dfb4917f1f0ebf7aa55e0ba14e7a77ee196af51f22a7a2c54e607d708` (matches sealed
  `e409e93dfb4917f1f0ebf7aa55e0ba14e7a77ee196af51f22a7a2c54e607d708`).
- Program digest: `85252b54751e4c8bfc3f84c225cff6108c7bd3aa15af5d7776f6622f04a605d8`.
Invariants: 
| field | value |
|---|---|
| builtins_eval_exec_not_used | True |
| existing_all_core_specs_digest_unchanged | True |
| existing_date_arith_digest_unchanged | True |
| existing_json_query_digest_unchanged | True |
| existing_regex_extract_digest_unchanged | True |
| existing_unit_convert_digest_unchanged | True |
| golden_corpus_regex_receipts_verified | True |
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
