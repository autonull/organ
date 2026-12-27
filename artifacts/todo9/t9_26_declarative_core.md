# TODO10 W4 R4 — Declarative core pilot: PASS
Sealed evidence: `artifacts/todo9/t9_26_declarative_core/run.db`
(receipt `857fb0ec71d6fe90101b700e88f72e0add2331d6df5c15c6e1129b6089e131b6`), `workspace/db.sqlite`,
`control_program_manifest.json`.
The existing `unit_convert` exact core is expressed as a JSON-only
`organforge-declarative-core-v1` spec (`spec_sha256=e475683b7750d22c9f20dd33145f54772a37e5486d6b551eb08ed0fe79ec2bba`), executed by a
fixed whitelisted interpreter with no eval/exec/import/attribute access. The
spec is bound by digest into the optional manifest `declarative_cores` field;
legacy manifests omit the field, so existing core specs and `program_digest`
values are unchanged.
| check | result |
|---|---|
| spec validator safe | True |
| solver prompt categories | systematic 3468, generated 1000, malformed 24 |
| solver prompts / mismatches | 4492 / 0 |
| cert valid cases / both certified | 600 / 600 |
| cert mutations / both rejected | 2400 / 2400 |
| cert mismatches | 0 |
| malicious specs rejected (validator / executor) | 10/10 / 10/10 |
| forbidden static calls / imports | 0 / 0 |
| builtins eval/exec monkeypatched execution | True |
| injection prompt equivalent/rejected | True / True |
| existing unit_convert digest unchanged | True |
| sealed source manifest still verifies | True |
| manifest declarative spec bound | True |
| spec digest tamper rejected / wrong binding rejected | True / True |
| spec tamper changes program_digest | True |
| served receipts certified & offline verified | 20 / 20 |
| workspace DB CLI verify | True |
| final manifest integrity | True |
| wall time (CPU) | 3.701 s |
- Existing `unit_convert` core spec digest:
  `25f57ddba45d5cd88752215a7a0ba58282aa4cf44d0a408efd66202623b25d5c` (matches sealed
  `25f57ddba45d5cd88752215a7a0ba58282aa4cf44d0a408efd66202623b25d5c`).
- Program digest: `90e618449991bf4839665a9c79625d24ae47801b255a9ed2255c4efabf44dd00`.
Invariants: 
| field | value |
|---|---|
| builtins_eval_exec_not_used | True |
| existing_all_core_specs_digest_unchanged | True |
| existing_unit_convert_digest_unchanged | True |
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
| zero_solver_mismatches | True |
