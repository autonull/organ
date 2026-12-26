# TODO10 W0-T6 — Dual independent exact-core paths: PASS
Sealed evidence: `artifacts/todo9/t9_15_dual_core_check/run.db`
(receipt `c426e58355ecf59ec347bf9a4d90257609986ca2d3a95fb6408f2a30601d19e1`), `report.json`.
`organforge/grounding/dual_core.py` adds a second pure-stdlib path per core
(exact Fraction/recursive-descent arithmetic, shunting-yard boolean stack,
independent ledger/kv replay, civil-date arithmetic, flattened JSON lookup,
regex `finditer`, and derivation-step replay). `certify_core` compares primary
and dual answers and abstains with `dual_core_disagreement` (or
`dual_core_error:...`) on any mismatch or error. Core specs and digests are
unchanged.
| metric | value |
|---|---|
| generated prompts per core | 2000 (20000 total) |
| eval cases (curriculum + N4/N5 receipts) | 2432 |
| dual disagreements | 0 |
| certification failures on eval + generated | 0 |
| mutation-fuzz attempts / rejected | 40000 / 40000 |
| synthetic forced disagreements abstaining | 10 / 10 |
| wall time (CPU) | 6.373889 s |
## Per-core results
| core | generated certified | eval certified | dual disagreements | mutations rejected |
|---|---|---|---|---|
| ast_boolean | 2000 / 2000 | 786 / 786 | 0 | 4000 / 4000 |
| bbh_boolean | 2000 / 2000 | 2 / 2 | 0 | 4000 / 4000 |
| date_arith | 2000 / 2000 | 12 / 12 | 0 | 4000 / 4000 |
| gsm8k_arith | 2000 / 2000 | 2 / 2 | 0 | 4000 / 4000 |
| json_query | 2000 / 2000 | 12 / 12 | 0 | 4000 / 4000 |
| py_ast_eval | 2000 / 2000 | 12 / 12 | 0 | 4000 / 4000 |
| regex_extract | 2000 / 2000 | 12 / 12 | 0 | 4000 / 4000 |
| unit_convert | 2000 / 2000 | 22 / 22 | 0 | 4000 / 4000 |
| z4_kv_arith | 2000 / 2000 | 786 / 786 | 0 | 4000 / 4000 |
| z8_ledger | 2000 / 2000 | 786 / 786 | 0 | 4000 / 4000 |
Invariants: 
| field | value |
|---|---|
| 2000_generated_per_core | True |
| all_10_cores_covered | True |
| all_eval_and_generated_certified | True |
| all_forced_disagreements_abstain | True |
| mutation_rejection_100pct | True |
| no_failures | True |
| zero_dual_disagreements | True |
