# TODO10 W12 R4h — Declarative boolean curriculum expansion: PASS
Sealed evidence: `artifacts/todo9/t9_34_declarative_boolean_expansion/run.db`
(receipt `2aad98180a97633c7cd87a3b3e1df5951f5674c12369c6cbaabfba4d80143f67`), `workspace/db.sqlite`,
`control_program_manifest.json`, plus frozen offline `receipts/valid/` (4) and
`receipts/mutated/` (14).
Existing `ast_boolean` (`spec_sha256=ac44243ad8229d04e4f660a955ff516e9e608e56581d53833cc7ccb9e2622bfa`) and
`bbh_boolean` (`spec_sha256=1a37870ff5b666e6fe70806456b3e76189b756b800c6b8adafceea43aad51674`) are expressed in
the JSON-only safe DSL using a safe boolean tokenizer with two independent
evaluators (recursive descent + shunting-yard) and generic line selection; no
`ast` import and no eval/exec/compile. Existing core-spec digests and the sealed
t9_16 manifest are unchanged.
| check | result |
|---|---|
| spec validator safe (both cores) | True / True |
| ast_boolean prompts / mismatches | 652 / 0 (systematic 138, generated 500, malformed 14) |
| bbh_boolean prompts / mismatches | 562 / 0 (systematic 44, generated 500, malformed 18) |
| dual-path solved prompts / mismatches | 1185 / 0 |
| cert valid cases / both certified | 600 / 600 |
| cert mutations / both rejected | 4200 / 4200 |
| cert mismatches | 0 |
| existing boolean golden receipts verified | 4/4 |
| existing boolean golden mutations rejected | 32/32 |
| frozen new receipts verified | 4/4 |
| frozen new mutations rejected | 14/14 |
| malicious specs rejected (validator / executor) | 30/30 / 30/30 |
| forbidden static calls / imports | 0 / 0 |
| builtins eval/exec monkeypatched execution | True |
| injection prompts equivalent/rejected | True / True |
| existing ast_boolean digest unchanged | True |
| existing bbh_boolean digest unchanged | True |
| all existing core digests unchanged | True |
| sealed source manifest still verifies | True |
| manifest declarative cores bound | True |
| spec digest tamper / wrong binding / cross binding rejected | True / True / True |
| spec tamper changes program_digest | True |
| served receipts certified & offline verified | 20 / 20 |
| workspace DB CLI verify | True |
| final manifest integrity | True |
| wall time (CPU) | 11.328 s |
- Existing `ast_boolean` digest: `930d8d4ab747a3425df2e5f2cd71fbacecd33155d8bd8e66941891d58d162ad8`.
- Existing `bbh_boolean` digest: `cb6e97a5101c6860d52c7f73fe829b5d457141691297f1f8f6c09be9255a3985`.
- Program digest: `27f5eab037f486461815d371a3106f3445e5cdd68a00743222f05b0d3f92caba`.
- Certifier note: semantic/structural mutation corpus rejected by both; the declarative certifier is stricter than the incumbent on cosmetic intermediate-line edits.
Invariants: 
| field | value |
|---|---|
| builtins_eval_exec_not_used | True |
| existing_all_core_spec_digests_unchanged | True |
| existing_all_core_specs_digest_unchanged | True |
| existing_ast_boolean_digest_unchanged | True |
| existing_bbh_boolean_digest_unchanged | True |
| frozen_boolean_cli_verify | True |
| frozen_boolean_receipts_verified | True |
| golden_corpus_boolean_mutations_rejected | True |
| golden_corpus_boolean_valid_verified | True |
| injection_prompts_equivalent_and_rejected | True |
| malicious_specs_all_rejected | True |
| manifest_cross_core_binding_rejected | True |
| manifest_declarative_cores_bound | True |
| manifest_spec_digest_tamper_rejected | True |
| manifest_tamper_changes_program_digest | True |
| manifest_tamper_is_structural_valid_but_semantic_detected | True |
| manifest_wrong_core_binding_rejected | True |
| mutations_rejected_by_both | True |
| sealed_source_manifest_still_verifies | True |
| served_receipts_certified_verified | True |
| specs_valid_and_safe | True |
| static_no_forbidden_calls_or_imports | True |
| valid_derivations_certified_by_both | True |
| workspace_db_offline_verify | True |
| zero_certifier_mismatches | True |
| zero_dual_path_mismatches | True |
| zero_solver_mismatches | True |
