# Impact track — first public-benchmark PASS (AG News)

## What changed
TODO7 R2 smoke used gradient-proxy target deltas (`train_socket` on 16 train
items, 10 steps, inference scale 1000) and found no signal. The impact track
adds `organforge/train/socket_e2e.py`: end-to-end training of the same
zero-init rank-8 `TorchSocket` with full-vocabulary answer-token CE through the
frozen upper layers and lm_head, with train/inference scale matched (10.0),
512 official train items, 300 steps, lr 0.02, GPU (`--device cuda`).
Host weights stay frozen (BaseMut=0, gradient isolation, zero-init no-op).
Runner supports `--trainer ce_e2e` and `--device cuda`; all canonical
evaluation, sham/null controls, McNemar gating, and offline receipt sealing
are unchanged.

## AG News — SmolLM2-135M-Instruct (bus layer 28)
Pre-registration: `artifacts/todo7/impact_agnews_preregistration.md`.
Frozen splits: 512 train / 128 dev / 128 confirmation / 128 fresh_ood,
leakage 0 (`organforge/skills/public_data/agnews.json`).

Dev diagnostic (seed 0): base 25.78% → organ 62.50% (+36.72 pp, p=0.0),
null = base, sham 17.19%.

### Confirmation (128 items, 3 seeds)

| Seed | Base | Organ | Sham | Null | Lift | McNemar p | Net fixed | Base-right | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 21.88% | 62.50% | 17.19% | 21.88% | +40.62 pp | 0.0 | +52 | 71.4% | PASS |
| 1 | 21.88% | 48.44% | 6.25% | 21.88% | +26.56 pp | 9.6e-5 | +34 | 28.6% | PASS |
| 2 | 21.88% | 73.44% | 19.53% | 21.88% | +51.56 pp | 0.0 | +66 | 89.3% | PASS |

### Untouched fresh OOD (128 items, 3 seeds)

| Seed | Base | Organ | Sham | Null | Lift | McNemar p | Net fixed | Base-right | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 30.47% | 67.97% | 19.53% | 30.47% | +37.50 pp | 0.0 | +48 | 71.8% | PASS |
| 1 | 30.47% | 52.34% | 3.13% | 30.47% | +21.88 pp | 0.001762 | +28 | 38.5% | PASS |
| 2 | 30.47% | 61.72% | 24.22% | 30.47% | +31.25 pp | 0.0 | +40 | 69.2% | PASS |

- Prompt-only secondary (frozen 4-shot variant, base condition, confirmation
  split, 3 seeds): **20.31%** — below bare base (21.88%) and far below organ.
- All invariants pass; `null == base` on every seed; `sham` collapses or
  degrades; all 6 confirmation + fresh-OOD bundles verify offline.
- Cost: ~76 s wall per seed on RTX 3080, 147,456 socket params (0.11% of host),
  joules = null on this host.

## SST-2 — SmolLM2-135M-Instruct (honest HOLD)
Pre-registration: `artifacts/todo7/impact_sst2_preregistration.md`.
Dev (seed 0): base 51.56% → organ 77.34% (+25.78 pp, p=5.1e-5).
Confirmation (128 items, 3 seeds): base 53.91%, organ 68.75% / 52.34% /
60.94%, p = 0.014454 / 0.726562 / 0.374174 → **HOLD on all 3 seeds**
(seed variance; no confirmation PASS). Null == base, invariants pass, bundles
verify offline. No tuning on confirmation; recorded as a boundary.

## Cross-family portability (Qwen2.5-0.5B-Instruct, bus layer 18) — PASS
Identical skill/split hashes and `ce_e2e` method; host-specific bus layer 18.
- Confirmation (128, 3 seeds): base 44.53% → organ 84.38–89.84%
  (+39.8 to +45.3 pp), p = 0.0, base-right 93.0–94.7%.
- Fresh OOD (128, 3 seeds): base 49.22% → organ 82.81–87.50%
  (+33.6 to +38.3 pp), p = 0.0, base-right 93.7–95.2%.
- 6/6 PASS, null==base, sham collapses, all invariants pass, bundles verify.
Report: `artifacts/todo7/impact_agnews_qwen_result.md`.

## Verdict
**First public-benchmark PASS with sealed receipts:** AG News on the official
frozen split, 3/3 seeds on confirmation and 3/3 on untouched fresh OOD,
beating base, sham, null, and prompt-only. SST-2 HOLD is published honestly.
Socket trainable params are 0.11% of host; host weights never change.
