# TODO10 W14 T9_37 — Reasoner/verifier loop: PASS
Sealed evidence: `artifacts/todo9/t9_37_reasoner_verifier_loop/run.db`
(receipt `197fce42872fca1cc3b1c1b911f845f740596821dbaca4042adef08229ad6ebf`), `trace_proof.json`. Manifest-driven
delegate (`solve`), verify/repair (`verify(candidate)`), gsm8k gold-rationale
verification, capability cards/tool schemas, and domain-separated Merkle trace
aggregation are verified against sealed golden corpora.
| check | result |
|---|---|
| capability cards / tool schemas | 13 cores / 4 tools |
| cards generated from manifest | True |
| sealed oracle replay valid / mutated match | 50/50 valid, 178/178 mutated |
| sealed oracle replay mismatches | 0 |
| verify(candidate) valid accepted | 20/20 |
| verify(candidate) mutated rejected | 80/80 |
| verify(candidate) wrong acceptances | 0 |
| gsm8k gold rationale valid accepted | 2/2 |
| gsm8k mutated rationale rejected | 8/8 |
| adversarial candidates rejected | 8/8 |
| deterministic abstain reasons | True |
| mock baseline success | 2/22 |
| mock delegation success | 22/22 (wrong certified 0) |
| mock repair success | 22/22 (intercepted 22/22, wrong certified 0) |
| trace entries / root | 403 / `1af172979b97a7a5266d433c59b20e0b42ef41062d8ece26a06cbc33f0bd6960` |
| trace proof verifies offline | True |
| trace tamper rejected | 6/6 |
| wall time (CPU) | 1.903 s |
Invariants: 
| field | value |
|---|---|
| abstain_reasons_deterministic | True |
| adversarial_candidates_all_rejected | True |
| capability_cards_and_tool_schema_ok | True |
| cards_generated_from_manifest | True |
| gsm8k_gold_rationale_mutated_rejected | True |
| gsm8k_gold_rationale_valid_accepted | True |
| mock_success_improves_over_baseline | True |
| replay_matches_sealed_oracle | True |
| source_manifest_still_verifies | True |
| trace_proof_verifies_offline | True |
| trace_tamper_all_rejected | True |
| verify_candidate_mutated_all_rejected | True |
| verify_candidate_valid_all_accepted | True |
| zero_wrong_candidate_acceptances | True |
| zero_wrong_certified_claims | True |
