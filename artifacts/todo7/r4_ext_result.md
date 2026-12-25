# R4 alternative — Length extrapolation on the parity family: PASS (gate) / boundary on mechanism

Pre-registration: `artifacts/todo7/r4_ext_preregistration.md`. Method frozen on
held-out dev (`artifacts/todo7/r4_ext_dev/summary.json`) and inherited from
verified Candidate B v2; no OOD tuning.

## Splits (leakage audit = 0)
- Train: 64 short synthetic strings, L≤4 (3/4), balanced A/B.
- Dev: 32 short strings, L≤4.
- Fresh OOD L8: 64 strings, lengths 7/8/9; Fresh OOD L16: 64 strings, lengths
  15/16/17; both balanced A/B and disjoint from train/dev and all prior skills.

## Dev screen (seed 0, diagnostic)
Base 18.75% → organ 53.13% (+34.38 pp, p=0.000977); sham/null = base;
base-right 100%; invariants pass.

## Fresh OOD confirmation (128 items, 3 seeds)

| Seed | Base | Organ | Sham | Null | Lift | McNemar p | Net fixed | Base-right | L8 organ | L16 organ | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 1.56% | 49.22% | 1.56% | 1.56% | +47.66 pp | 0.0 | +61 | 100% | 46.88% | 51.56% | PASS |
| 1 | 1.56% | 46.88% | 2.34% | 1.56% | +45.31 pp | 0.0 | +58 | 100% | 45.31% | 48.44% | PASS |
| 2 | 1.56% | 50.00% | 4.69% | 1.56% | +48.44 pp | 0.0 | +62 | 100% | 46.88% | 53.12% | PASS |

All invariants pass; `null == base` on all seeds; sham 1.6–4.7% (collapses
toward chance); every bundle verifies offline with `organforge verify <bundle>`.
Bundles: `artifacts/todo7/r4_ext_confirm_seed{0,1,2}/run.db`.

## Named mechanism boundary (important)
The primary pre-registered gate PASSes, but this is **not** evidence of
length-generalizing parity computation. On dev, organ parses `A` 31/32 times;
on fresh OOD, `A` 122/128 times. Base emits no parseable letter on 122/128 OOD
items, so most of the +47 pp lift is output-format acquisition plus the
majority/even class prior (~50% on balanced A/B labels), not counting letters
at L8/L16. Report the extrapolation accuracy honestly as ~49% (≈ balanced
chance), not as an algorithmic capability.

Cost: ~18 min wall per seed on CPU (128 items × 4 conditions), socket rank 8.
