# TODO8 §2 — Deterministic socket B-init (dev selection)

`TorchSocket` keeps `A=0` (zero-init no-op, I4) and random small `B` so
gradients flow to `A`. TODO7 used `B ~ N(0, 0.01)` from the seed RNG, causing
large SmolLM2 seed variance (AG News confirmation 48.44–73.44% across seeds).
TODO8 adds `b_init` with two deterministic options (`fixed`: fixed-seed normal,
`orthonormal`: QR-orthonormalized fixed-seed rows) and tests them on the frozen
128-item dev split before any confirm/full-test touch.

Protocol: `ce_e2e`, 512 train, 300 steps, lr 0.02, rank 8, scale 10,
`--conditions controls`, seeds 0/1/2, `--device auto`.

## SmolLM2-135M-Instruct (bus 28)

| `b_init` | Seed 0 organ | Seed 1 organ | Seed 2 organ | Spread | Base / Null |
|---|---:|---:|---:|---:|---:|
| `random` (TODO7) | 62.50% | 50.00% | 65.62% | 15.62 pp | 25.78% / 25.78% |
| `fixed` | 50.78% | 50.78% | 50.78% | 0.00 pp | 25.78% / 25.78% |
| `orthonormal` | 41.41% | 41.41% | 41.41% | 0.00 pp | 25.78% / 25.78% |

## Qwen2.5-0.5B-Instruct (bus 18)

| `b_init` | Seed 0 organ | Seed 1 organ | Seed 2 organ | Spread | Base / Null |
|---|---:|---:|---:|---:|---:|
| `random` (TODO7) | 85.16% | 85.94% | 85.94% | 0.78 pp | 61.72% / 61.72% |
| `fixed` | 86.72% | 86.72% | 86.72% | 0.00 pp | 61.72% / 61.72% |

## Decision
Freeze `b_init=fixed` for T1 onward. It removes seed variance on both host
families (0.00 pp spread), beats `random` on Qwen dev (+1.04 pp mean), and
trades −8.60 pp mean dev accuracy on SmolLM2 for exact seed reproducibility.
`orthonormal` is rejected (weaker dev signal). Sham still varies with
`sham_seed` by design, so sham-collapse controls remain informative.

All 15 dev receipts carry `run.db` and verify offline; invariants pass on all.
Reproduce: `artifacts/todo8/dev_b_init/run_sweep.sh` and the Qwen loop recorded
in `artifacts/todo8/dev_b_init_qwen/`.
