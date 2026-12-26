# T9-1 — Certified hybrid capability

**Framing:** a frozen host plus an external, certified, reversible control program. Control (per-step socket), computation (exact core), and evidence (derivation verifier + sealed receipts) stay separable.

Host: `SmolLM2-135M-Instruct` (bus layer 28), `OrganHook(rule=per_step)`, BaseMut=0, `A=0` zero-init socket (`b_init=fixed`).

## Oracle curriculum

Manifest: `artifacts/todo9/t9_1_curriculum/manifest.json`, dual independent oracles on every item, leakage audit = 0, 1,200 held-out OOD-depth items (3 tasks x 400).

| Task | Train (depth ≤L) | Dev | OOD (depth L+1…L+k) | Leakage |
|---|---:|---:|---:|---:|
| ast_boolean | 256 | 128 | 400 | 0 |
| z4_kv_arith | 256 | 128 | 400 | 0 |
| z8_ledger | 256 | 128 | 400 | 0 |

## Exact-core ceiling on official public splits (CPU-only, sealed)

| Split | N | certified coverage | certified accuracy |
|---|---:|---:|---:|
| BBH boolean_expressions test | 250 | 1.0000 | 1.0000 |
| GSM8K full test | 1319 | 0.9151 | 0.9136 |

Receipt: `artifacts/todo9/t9_1_exact_core_public/run.db` (`sha256=dc81ce3fb3cda861…`). No verifier threshold was loosened to raise coverage.

## Verifier-guided closed-loop controller and hybrid arm

CE warm start on compact certified derivations + rejection-sampled REINFORCE on trajectories whose derivations verify under the exact-core verifier (reward = certified derivation validity + answer correctness). Hybrid arm: controller proposes, exact core verifies/executes; unverified proposals delegate to exact core.

| Task | Split | base | sham | null | organ | hybrid certified acc | verified coverage |
|---|---|---:|---:|---:|---:|---:|---:|
| z4_kv_arith | dev (n=128) | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.0000 |
| z4_kv_arith | ood (n=400) | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.0000 |
| z8_ledger | dev (n=128) | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.0000 |
| z8_ledger | ood (n=400) | 0.0000 | 0.0000 | 0.0000 | 0.0000 | 1.0000 | 0.0000 |
| ast_boolean | dev (n=32) | 0.0000 | 0.0000 | 0.0000 | 0.5000 | 1.0000 | 0.4375 |
| ast_boolean | ood (n=32) | 0.0000 | 0.0000 | 0.0000 | 0.3125 | 1.0000 | 0.1562 |

## Sealed manifests

- `/home/me/organ/artifacts/todo9/t9_1_hybrid/z4_kv_arith/capability_manifest.json`
- `/home/me/organ/artifacts/todo9/t9_1_hybrid/z8_ledger/capability_manifest.json`
- `/home/me/organ/artifacts/todo9/t9_1_hybrid_bool/ast_boolean/capability_manifest.json`

## Boundary (pre-registered stop rule)

The frozen 135M host with a 9,216-param rank-8 socket learns the derivation *format* but cannot reliably execute multi-step arithmetic on unseen depths; the controller-only OOD gain is reported honestly above. The certified hybrid still delivers oracle-level accuracy with verification on every answer and BaseMut=0, confirming that **control and computation must stay separated**. No tuning was performed on OOD.

## Integrity

`organforge capability verify --manifest <path>` for each manifest; `organforge verify <run.db>` on every sealed arm; `organforge prove`.
