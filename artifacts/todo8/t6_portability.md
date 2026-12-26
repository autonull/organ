# TODO8 T6 — Efficiency, portability, and cost

## Host portability (locked recipe, AG News confirmation 128, seed 0)
Bus layer derived from each host's `config.json` (`SmolLM2`: n_layers−2;
`Qwen2.5`: round(0.75·n_layers)). Same skill/split hashes, `ce_e2e`, rank 8,
`b_init=fixed`, 512 train, 300 steps, lr 0.02, scale 10.0.

| Host (layers, d, bus) | Base → Organ | Sham | Lift | p | Wall time | Verdict |
|---|---:|---:|---:|---:|---:|---|
| SmolLM2-135M-Instruct (30, 576, 28) | 21.88% → 51.56% | 19.53% | +29.69 pp | 0.0 | 74.6 s | PASS |
| Qwen2.5-0.5B-Instruct (24, 896, 18) | 44.53% → 88.28% | 44.53% | +43.75 pp | 0.0 | 95.6 s | PASS |
| Qwen2.5-1.5B-Instruct (28, 1536, 21) | 79.69% → 89.84% | 15.62% | +10.15 pp | 0.00235 | 148.9 s | PASS |

## Dev-only rank sweep (AG News heldout 128, seed 0)
| Rank | SmolLM2 organ (dev) | Qwen0.5B organ (dev) | SmolLM2 params (% host) |
|---:|---:|---:|---:|
| 2 | **64.84%** | 80.47% | **2,304 (0.00171%)** |
| 4 | 61.72% | 79.69% | 4,608 (0.00343%) |
| 8 (frozen) | 50.78% | **86.72%** | 9,216 (0.00685%) |
| 16 | 60.16% | 83.59% | 18,432 (0.01370%) |

Dev-only bus-layer sweep: SmolLM2 L24 63.28%, L26 43.75%, L28 50.78%,
L29 64.84%; Qwen0.5B L14 83.59%, L16 85.94%, L18 86.72%, L19 85.94%.
Locked layers are retained (no dev retune of the published capability).

## Dev-only data/steps sweep (SmolLM2, rank 8, heldout 128)
| Train items | Organ | Steps | Organ |
|---:|---:|---:|---:|
| 16 | 60.16% | 50 | 23.44% |
| 32 | 48.44% | 100 | 35.16% |
| 64 | 44.53% | 300 (frozen) | 50.78% |
| 128 | 44.53% | | |
| 512 (frozen) | 50.78% | | |

## Cost table (full official AG News test, 7,344 items)
| Metric | SmolLM2-135M | Qwen2.5-0.5B |
|---|---:|---:|
| Trainable socket params (rank 8) | 9,216 (0.00685%) | 14,336 (0.00290%) |
| Host params | 134,515,008 | 494,032,768 |
| Train tokens (512 prompts × 300 steps) | 512 prompts repeated 300× (full-batch) | same |
| Wall time per full-test seed (controls + prompt-only + matched-LoRA) | 5,261 s | 3,978 s |
| Energy (joules) | null (no meter) | null (no meter) |
| Deterministic init sensitivity (`b_init=fixed`) | 0.00 pp | 0.00 pp |

Efficiency fixes: `OrganHook` `no_grad` (removed ~400 KB/gen autograd graph
leak), chunked CE backward (`chunk=64`, peak 3.67→2.54 GB on Qwen), cached
host fingerprint in `WorkbenchService` (invalidated on mutations), `--device
auto` on the service path.

Pre-registered minimal-resource confirmation (`bet_d_preregistration.md`) on
`full_test` is in `artifacts/todo8/bet_d_confirm/`.
