# TODO9 close report — OrganForge v9: Reversible Capability Programs

## Baseline
- Revision: `f88d0f87780163918b7d394998efab4bde0b1153` (plan, parent `e340faf` / `todo8-close`)
- Date: 2026-12-26
- `organforge prove --json`: overall PASS, 7 checks
- `python tools/verify_artifacts.py`: 205 checked, 0 failed
- `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`: 587 passed, 89 skipped
- `python -m organforge.experiments.defect_check`: PASSED (7 checks)
- GPU: NVIDIA GeForce RTX 3080, 10240 MiB, 9886 MiB free; PyTorch 2.16.0 CUDA available
- Cached hosts: SmolLM2-135M-Instruct, SmolLM2-360M, SmolLM2-135M,

## Headline

One frozen host running a certified, reversible capability program: small injected controllers steer *control*, exact cores execute *computation*, and derivation verifiers plus sealed receipts carry *evidence*. Every gain has a `run.db` or workspace `db.sqlite`, BaseMut=0, and bit-identical revert.

## Track results

### T9-1 certified hybrid
- Host `SmolLM2-135M-Instruct`, `OrganHook(rule=per_step)`, rank 8 (0.006851% of host).
- `z8_ledger`: dev organ 0.0000, OOD base 0.0000, organ 0.0000, hybrid certified 1.0000 at coverage 0.0000; receipt `artifacts/todo9/t9_1_hybrid/z8_ledger/run.db`.
- `z4_kv_arith`: dev organ 0.0000, OOD base 0.0000, organ 0.0000, hybrid certified 1.0000 at coverage 0.0000; receipt `artifacts/todo9/t9_1_hybrid/z4_kv_arith/run.db`.
- `ast_boolean`: dev organ 0.5000, OOD base 0.0000, organ 0.3125, hybrid certified 1.0000 at coverage 0.1562; receipt `artifacts/todo9/t9_1_hybrid_bool/ast_boolean/run.db`.
- Official exact-core ceiling: BBH boolean test 1.0000 (n=250), GSM8K full test 0.9136 (n=1319); `artifacts/todo9/t9_1_exact_core_public/run.db`.

### T9-2 capability library + adversarial truth
- `Qwen0.5B`: 1/3 organs admitted (HOLD), false fires 0 on other-task dev / 0 on 120 neutral chats / 0 on 120 mixed prompts; `artifacts/todo9/t9_2_library_qwen/workspace/db.sqlite`.
  - Rejected `trec`: own-task recall 0.422 < floor 0.9
  - Rejected `dbpedia`: own-task recall 0.555 < floor 0.9
- `SmolLM2`: 1/2 organs admitted (HOLD), false fires 0 on other-task dev / 0 on 120 neutral chats / 0 on 120 mixed prompts; `artifacts/todo9/t9_2_library_smollm2/workspace/db.sqlite`.
  - Rejected `trec`: own-task recall 0.508 < floor 0.9
- Truth attacks: **PASS**, `artifacts/todo9/t9_2_truth_attacks/run.db`.

### T9-3 minimal, portable, scaling frontier
- Dev-only grid: 12 cells (`full`), fit `lift ≈ b0 + b1*log10(host_params) + b2*log10(socket_params) + b3*log10(labels)`, coefficients `[0.732706, -0.146058, 0.050051, 0.173017]`, R²=0.5035.
- same-family portability `SmolLM2-135M-Instruct`→`SmolLM2-360M`: **HOLD**, lift +0.0000; source lift +0.0000, width 576→960, cross-width projection residual 1.0. zero-shot transfer HOLD: rank-matched principal subspaces differ; see geometric_boundary.subspace_cosine_min
- cross-family portability `SmolLM2-135M-Instruct`→`Qwen2.5-0.5B-Instruct`: **HOLD**, lift +0.0000; source lift +0.0000, width 576→896, cross-width projection residual 1.0. zero-shot transfer HOLD: rank-matched principal subspaces differ; see geometric_boundary.subspace_cosine_min
- Bounded minimal confirmation (2 labels, rank 2, 128 items): HOLD, 0.2188→0.3125 (+9.38 pp, below 0.10 floor); `artifacts/todo9/t9_3_minimal_confirmation/run.db`.

## Integrity gate

- Overall: `PASS` (see `artifacts/todo9/integrity_gate.json`).
- Commands: `organforge prove --json`, `python tools/verify_artifacts.py`, `PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`, `python -m organforge.experiments.defect_check`, `python tools/verify_todo9.py`.

## Honest boundaries

- Control and computation stay separated: a ≤0.01% zero-init socket steers the frozen host; exact cores execute certified algorithms.
- No threshold loosening, no tuning on confirmation/OOD/full_test, no host weight mutation, no history reinit, no simulated success.
- Panel rejections and verifier coverage limits are published with their exact failing criteria in the track reports.
