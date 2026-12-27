# TODO10 W5 R4b — Declarative core expansion (`date_arith`): PASS
Sealed evidence: `artifacts/todo9/t9_27_declarative_expansion/run.db`
(receipt `a5eb88357fbd21407fb683d06d11a2e80a52feeb370147e0705771eebf66a85e`), `workspace/db.sqlite`,
`control_program_manifest.json`.
The existing `date_arith` exact core is expressed as a JSON-only
`organforge-declarative-core-v1` spec (`spec_sha256=86a00d14c8da75f136a362827a0c87d69ab1df3305572535b03594fabf84104a`) with safe date
operations (`parse_date`, `date_add`, `date_sub`, `date_diff`) in the fixed
whitelisted interpreter. No existing core spec digest or manifest changed.
| check | result |
|---|---|
| spec validator safe | True |
| solver prompt categories | systematic 154, generated 1000, malformed 29 |
| solver prompts / mismatches | 1183 / 0 |
| dual-path solved prompts / mismatches | 1159 / 0 |
| cert valid cases / both certified | 600 / 600 |
| cert mutations / both rejected | 3000 / 3000 |
| cert mismatches | 0 |
| golden corpus date valid verified | 2/2 |
| golden corpus date mutations rejected | 16/16 |
| malicious specs rejected (validator / executor) | 11/11 / 11/11 |
| forbidden static calls / imports | 0 / 0 |
| builtins eval/exec monkeypatched execution | True |
| injection prompt equivalent/rejected | True / True |
| existing date_arith digest unchanged | True |
| existing unit_convert digest unchanged | True |
| sealed source manifest still verifies | True |
| manifest declarative spec bound | True |
| spec digest tamper rejected / wrong binding rejected | True / True |
| spec tamper changes program_digest | True |
| served receipts certified & offline verified | 20 / 20 |
| workspace DB CLI verify | True |
| final manifest integrity | True |
| wall time (CPU) | 2.707 s |
- Existing `date_arith` core spec digest:
  `03e4ef343c408a6fc6c2156e27e602af8e51f10e88907158157bce7a23e3a9d4` (matches sealed
  `03e4ef343c408a6fc6c2156e27e602af8e51f10e88907158157bce7a23e3a9d4`).
- Program digest: `3bed15ec913211f3905cdbd2cc27fd249e1edea86205174b32e0f13727b6b7e4`.
Invariants: 
| field | value |
|---|---|
| builtins_eval_exec_not_used | True |
| existing_all_core_specs_digest_unchanged | True |
| existing_date_arith_digest_unchanged | True |
| existing_unit_convert_digest_unchanged | True |
| golden_corpus_date_receipts_verified | True |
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
