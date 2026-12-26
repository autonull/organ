# TODO8 T5 — Exact-core algorithmic skills (mechanism upgrade)

## Certified HF-compatible exact cores
`organforge/skills/hf_exact_core.py` wraps `z8_ledger` and `z4_kv_arith` from
`organforge/skills/builtin.py` into the HF `Skill` container with chat-friendly
prompts, exact parser grounding (panel N/N), independent stdlib oracle,
derivation verifier, disjoint splits, leakage audit = 0, and `get_skill()`
entries (`hf_exact_z8_ledger`, `hf_exact_z4_kv_arith`). All 100 items per skill
pass derivation verification. Base host weights are never touched (BaseMut=0).

## Socket steering vs exact-core execution (fresh_ood, seed 0)
| Task | Base | Socket organ | Socket sham | Socket verdict | Exact core | Exact-core bundle |
|---|---:|---:|---:|---|---:|---|
| BBH boolean_expressions (58) | 62.07% | 67.24% | 55.17% | HOLD | **100.00% (58/58)** | `t5_exact_core/bbh_boolean_exact/run.db` |
| GSM8K single-token (64) | 0.00% | 14.06% | 0.00% | HOLD | **85.94% (55/64)** certified arithmetic | `t5_exact_core/gsm8k_exact/run.db` |

- BBH exact core: independent AST interpreter + shunting-yard evaluator,
  0 parse failures, 0 evaluator disagreements (`organforge/grounding/exact_core_solver.py`).
- GSM8K exact core: safe AST evaluation of annotated `<<expr=result>>` steps
  with final-number check (3 items lacked annotations, 6 step/final mismatches).
- Both socket arms are sealed by `tools/run_exact_core_eval.py`; exact-core
  arms are sealed as offline-verifiable `run.db` receipts.
- Conclusion: latent single-position steering remains HOLD on algorithmic
  tasks; certified exact-core execution is the correct fallback (separate
  path, no host mutation).
