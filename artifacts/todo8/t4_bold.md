# TODO8 T4-BOLD — Generative steering: named mechanism wall

Pre-registration: `artifacts/todo8/t4_bold_preregistration.md` (written before
any multi-token eval touch). Because no dev signal appeared, the pre-registered
stop rule fires: **HOLD, publish the named wall, no confirmation/OOD touch, no
flag promotion.**

## What was attempted
`train_socket_e2e(target_mode="answer_sequence")`: one prefill-only delta at
the last prompt position, supervised with full-vocabulary CE over **every
teacher-forced answer token** through the frozen upper layers. Two certified
multi-token targets, both on 128-item dev splits (SmolLM2-135M, bus 28,
`b_init=fixed`, rank 8, 300 steps):

1. BBH `boolean_expressions` certified ASTderivations (~15–25 tokens,
   independently verified by shunting-yard evaluator, 64 train / 64 dev).
2. GSM8K official multi-token rationales (calculator annotations stripped,
   ending `The answer is <number>.`, 512 train / 128 dev).

## Dev evidence (all sealed, invariants pass)

| Arm | Train | `answer_final_weight` | Base (dev) | Organ (dev) | Δ | Exact McNemar p | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| BBH certified derivation | 64 | 1 | 65.62% | 43.75% | −21.88 pp | 0.0094 (worse) | HOLD |
| BBH certified derivation | 64 | 10 | 65.62% | 43.75% | −21.88 pp | 0.0094 (worse) | HOLD |
| GSM8K rationale | 512 | 5 | 1.56% | 3.12% | +1.56 pp | 0.6875 | HOLD |
| BBH boolean, `first_token` CE, `max_new=8` | 64 | — | 70.31% | 67.19% | −3.12 pp | 0.7744 | HOLD |
| BBH derivation, **closed-loop per-step** injection | 64 | 1 | 65.62% | 56.25% | −9.38 pp | 0.3449 | HOLD |
| GSM8K rationale, **closed-loop per-step** injection | 512 | 5 | 1.56% | 3.12% | +1.56 pp | 0.6875 | HOLD |
| BBH derivation, **closed-loop per-step**, final weight 50 | 64 | 50 | 65.62% | 48.44% | −17.19 pp | 0.0895 | HOLD |

Bundles: `artifacts/todo8/t4_bold_dev/{smollm2_v2,bbh_w10,gsm8k_w5,first_token_maxnew8}/run.db`
and `artifacts/todo8/closed_loop_dev/{bbh_s10,gsm8k_s10,bbh_w50}/run.db`.

Qualitative mechanism: on BBH the socket learned to **change the output
trajectory** (from `'True'` to `'not (False or False and False) is True'`), but
the induced format is expression echoing rather than certified evaluation, and
the final boolean degrades. Upgrading to **closed-loop per-step injection**
(`OrganHook(rule="per_step")` + teacher-forced per-step CE) induced the exact
certified derivation format (`'not False = True\nnot False or False and False
= False\nAnswer: False'`), proving a rank-8 socket controls an autoregressive
trajectory step by step — yet the computed boolean still degrades (56.25% vs
65.62%, p=0.3449). On GSM8K the socket changes rationale style without
improving the final number beyond noise.

## Named wall
**A rank-8 socket controls an autoregressive trajectory's format, but not its
algorithmic computation.** Prefill-only steering controls the first-token
distribution and changes surface format across 32 tokens; upgrading to a
closed-loop per-step controller reproduces the exact certified derivation
format step by step, yet still degrades the computed answer on BBH (56.25% /
48.44% vs 65.62% base) and gives no GSM8K signal. Gradient supervision through
frozen upper layers does not teach the frozen host to execute a multi-step
algorithm; a separate certified exact-core execution path (T5) is the correct
fallback for algorithmic tasks.

This is a dev-only verdict. No confirmation, fresh-OOD, or GSM8K full-test
split was touched for this claim.
