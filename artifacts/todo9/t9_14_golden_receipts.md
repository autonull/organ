# TODO10 W0-T7 — Golden receipt corpus: PASS
Sealed evidence: `artifacts/todo9/t9_14_golden_receipts/run.db`
(receipt `eb214c0f0e7038ed5ff71cba898ac1c4902d2e2d6a84976665855e1df5db45a8`), `corpus_manifest.json`, and frozen
`corpus/valid/*.json` + `corpus/mutated/*.json`.
Valid receipts are frozen from N4 (20 single-step receipts covering all 10
cores) and N5 (30 pipeline receipts covering all 3 chain types). Mutated
receipts cover the N4/N5 tamper types plus rehashed semantic tamper variants
where the outer `receipt_sha256` is recomputed.
| metric | value |
|---|---|
| valid receipts verified | 50 / 50 |
| mutated receipts rejected | 178 / 178 |
| cores represented | 10 (ast_boolean, bbh_boolean, date_arith, gsm8k_arith, json_query, py_ast_eval, regex_extract, unit_convert, z4_kv_arith, z8_ledger) |
| chain types represented | 3 (convert_then_eval, extract_then_date, json_then_convert) |
| single-step mutation types | answer_change, answer_change_rehashed, core_spec_hash, derivation_hash, derivation_swap, derivation_swap_rehashed, host_fingerprint, prompt_swap |
| pipeline mutation types | program_digest, receipt_sha256, step_answer_change, step_core_spec_hash, step_derivation_swap, step_derivation_swap_rehashed |
| offline verify seconds / wall time | 0.06504 / 6.605967 |
| CLI spot check | valid=True, mutated rejected=True |
Invariants: 
| field | value |
|---|---|
| all_10_cores_represented | True |
| all_3_chains_represented | True |
| all_mutated_rejected | True |
| all_valid_verified | True |
| cli_mutation_rejected | True |
| cli_verify_ok | True |
| no_failures | True |
| runs_under_10s_cpu | True |
CI regression test: `tests/unit/evidence/test_golden_receipts.py`.
