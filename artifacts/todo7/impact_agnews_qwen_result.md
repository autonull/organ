# Impact track — AG News cross-family portability (Qwen2.5-0.5B-Instruct): PASS

Pre-registration: `artifacts/todo7/impact_agnews_qwen_preregistration.md`.
Identical skill, core, split hashes, and `ce_e2e` method as the SmolLM2 AG News
track; only the host-specific bus layer changes (R0 lock: Qwen 24 layers,
d=896 → bus layer 18).

## Dev diagnostic (seed 0, 128 held-out items)
Base 61.72% → organ 85.16% (+23.44 pp, exact McNemar p = 1e-6), null = base,
sham 56.25%, invariants pass (`artifacts/todo7/probe_agnews_qwen_dev/run.db`).

## Confirmation (128 items, 3 seeds)

| Seed | Base | Organ | Sham | Null | Lift | McNemar p | Net fixed | Base-right | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 44.53% | 89.84% | 46.09% | 44.53% | +45.31 pp | 0.0 | +58 | 93.0% | PASS |
| 1 | 44.53% | 89.84% | 53.13% | 44.53% | +45.31 pp | 0.0 | +58 | 93.0% | PASS |
| 2 | 44.53% | 84.38% | 21.88% | 44.53% | +39.84 pp | 0.0 | +51 | 94.7% | PASS |

## Untouched fresh OOD (128 items, 3 seeds)

| Seed | Base | Organ | Sham | Null | Lift | McNemar p | Net fixed | Base-right | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 49.22% | 87.50% | 46.09% | 49.22% | +38.28 pp | 0.0 | +49 | 93.7% | PASS |
| 1 | 49.22% | 87.50% | 42.97% | 49.22% | +38.28 pp | 0.0 | +49 | 93.7% | PASS |
| 2 | 49.22% | 82.81% | 26.56% | 49.22% | +33.59 pp | 0.0 | +43 | 95.2% | PASS |

## Verdict
**PASS on 6/6 sealed runs across confirmation and fresh OOD.** `null == base`
on every seed, sham collapses or degrades, base-right preservation is 93–95%,
all invariants pass, and every bundle verifies offline with
`organforge verify <bundle>`.

Bundles: `artifacts/todo7/impact_agnews_qwen_confirmation_seed{0,1,2}/run.db`
and `artifacts/todo7/impact_agnews_qwen_fresh_ood_seed{0,1,2}/run.db`.
Cost: ~80 s wall per seed on RTX 3080, 147,456 socket params (0.029% of the
494M-param Qwen host), host weights frozen (BaseMut=0).
