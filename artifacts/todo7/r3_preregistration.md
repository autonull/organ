# R3 pre-registration — cross-family portability on fresh4 OOD (SmolLM2)

Written before touching the fresh4 OOD panel. Probe/threshold chosen on
held-out dev only (see `artifacts/todo7/r3_probe_dev/error_probe_sweep.json`).

## Frozen task and splits
- Skill: `hf_semantic_label_fresh4_instruct` (fresh4 = 64 new words disjoint
  from all prior semantic and parity inventories; id/content leakage 0).
- Train split: 64 items; SHA-256 `bbc3b1d088cb56867f9e8393f9bdd51401b0ec5ae0782b5f53e739fe930c495e`
- Held-out dev split: 32 items; SHA-256 `eec59809f31415a8d54acc9b9eff030e6417d2c7da4743f00bd3f1c3584d39f2`
- Fresh4 OOD split (untouched until confirmation): 64 items; SHA-256 `36c8de8e41d008351cc9c98c4d85ca8573e583e92255395036332189602758b5`

## Frozen model and configuration
- Model: `SmolLM2-135M-Instruct`, bus layer 28 (host-specific).
- Organ: residual socket, rank 8, lr 0.01, 50 steps, batched trainer,
  `--train-filter base_wrong --max-train-items 64`, train delta scale 2.0.
- Probe: `artifacts/todo7/r3_probe_dev/best_probe.json`
  SHA-256 `850ac8733d734e2572dccd3a181a67163453ad44644c37b3056b22830d0a433b`
  (hidden last-token logistic probe, l2=10.0, pos_weight=3.0, threshold
  `2.2305965423583984`; trained on 64 train candidates: 55 wrong / 9 right).
- Dev diagnosis: base 15.63% → organ-always 46.88% → gated 53.13%
  (base-right 100%, base-wrong 44.4%, 27/32 fired). Diagnostic only.
- Inference: chat template, completion-only parse, max_new 2, prefill_only,
  inference delta scale 1000, seeds 0/1/2.
- Conditions: `base organ sham null`.
- Confirmation rule: `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`.
- Fresh4 OOD eval: `--eval-split ood --max-eval-items 64`.

## Promotion/gate rule
Same primary gate as TODO7 Rule 3: per seed `organ - max(base, sham) >= 0.10`,
exact McNemar organ vs base `p < 0.01`, net corrected > 0; `null == base`;
sham collapses toward chance; invariants pass and receipts verify offline.
