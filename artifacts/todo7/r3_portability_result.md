# R3 — Cross-family portability: HOLD (boundary)

R2 was a public-benchmark HOLD, so R3 ported the verified semantic skill
(`hf_semantic_label_fresh4_instruct`, 64 new disjoint OOD words) to the other
host family, SmolLM2-135M-Instruct (bus layer 28), with the learned
base-error-probe gate.

- Pre-registration: `artifacts/todo7/r3_preregistration.md`.
- Dev diagnosis (held-out 32): base 15.63% → organ-always 46.88% → probe-gated
  53.13% (base-right 100%, 27/32 fired).
- Frozen probe: `artifacts/todo7/r3_probe_dev/best_probe.json` (SHA-256
  `850ac8733d734e2572dccd3a181a67163453ad44644c37b3056b22830d0a433b`, threshold
  `2.2305965423583984`).

## Fresh4 OOD confirmation (64 items, 3 seeds)

| Seed | Base | Organ | Sham | Null | Lift | McNemar p | Net fixed | Base-right | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 20.31% | 31.25% | 20.31% | 20.31% | +10.94 pp | 0.0654 | +7 | 84.6% | HOLD |
| 1 | 20.31% | 26.56% | 18.75% | 20.31% | +6.25 pp | 0.3438 | +4 | 76.9% | HOLD |
| 2 | 20.31% | 28.13% | 26.56% | 20.31% | +7.81 pp | 0.3833 | +5 | 38.5% | HOLD |

## Verdict and boundary

**HOLD on the second host family.** Direction is positive (+6.3 to +10.9 pp)
and null==base holds, but the pre-registered gate fails: no seed reaches
α=0.01, seed 0 is below the 0.10 effect floor, and base-right preservation
degrades on OOD (up to 61.5% of base-right items broken). The dev-selected
probe did not transfer to fresh4 OOD. Per R3 stop rule, record the boundary
and do not force it.

All bundles verify offline:
`artifacts/todo7/r3_confirm_seed{0,1,2}/run.db`.
