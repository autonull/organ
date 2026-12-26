# TODO8 T2 — Shipped product path

Entry point: `tools/run_service_impact.py` (`--host`, `--skill-id`,
`--trainer ce_e2e`, `--output`). `WorkbenchService.train` delegates to
`train_socket_e2e` when `trainer="ce_e2e"`; all other canonical invariants
(`base_mut_zero`, `gradient_isolation`, `zero_init_noop`,
`bit_identical_revert`, `revert_ok`, `gate_threshold_matches_routing`) are
enforced in service and sealed in the workspace DB.

Lifecycle: `load_model → train(ce_e2e) → infer(base) → mount_organ(±error_probe)
→ infer(organ) → revert_organ → infer(revert) → seal → offline verify`.

## Service/runner parity (512 frozen full_test items, seed 0, fixed B)

| Host (bus) | Service base → organ | Runner base → organ | Δ organ | Verdict | Workspace DB |
|---|---:|---:|---:|---|---|
| SmolLM2-135M-Instruct (28) | 26.56% → 54.69% | 26.56% → 54.69% | **0.00 pp** | PASS | `artifacts/todo8/t2_service/smollm2_gpu/workspace/db.sqlite` |
| Qwen2.5-0.5B-Instruct (18) | 59.38% → 83.40% | 59.38% → 83.40% | **0.00 pp** | PASS | `artifacts/todo8/t2_service/qwen2.5_gpu/workspace/db.sqlite` |

Parity gate ≤1 pp is met exactly on both hosts. Revert is bit-identical on all
512 items; `organforge verify <workspace/db.sqlite>` passes on both.

## Efficiency fixes discovered on the product path
- `_check_fingerprint` hashed all host weights on every `infer()` call
  (~50 min for a 512-item Qwen lifecycle). Cached by mutation sequence,
  invalidated on load/train/mount/revert.
- Service now uses `--device auto` (GPU by default); previously it ran on CPU.
- `OrganHook` inference delta wrapped in `no_grad` (fixed ~400 KB/gen autograd
  graph leak); chunked CE backward (`chunk=64`) caps full-vocab logits memory.

## Impact bundle
`artifacts/todo8/impact_bundle/` contains the one-command reproduce script,
host fingerprints, skill/split hashes, gated error-probe configs, and the two
verified workspace DBs.
