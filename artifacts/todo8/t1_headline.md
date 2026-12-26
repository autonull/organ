# TODO8 T1 — Headline hardening (full official AG News test)

Pre-registration: `artifacts/todo8/t1_preregistration.md` (hash sealed in every
receipt). Unified slice manifest: `organforge/skills/public_data/manifest.json`.

## Frozen full-test inventory
- Official AG News test = 7,600 labeled items.
- `full_test` = **7,344 items**, disjoint by id and normalized content from
  512 train / 128 dev / 128 confirmation / 128 fresh_ood (256 carved into
  confirmation/fresh_ood plus content-duplicate filtering).
- `split_hashes` recorded in `agnews.json` and `manifest.json`;
  `leakage_audit.total_split_overlap = 0` (`leakage_free = True`).

## Frozen method
`ce_e2e`, `TorchSocket(rank=8, b_init=fixed)`, 512 train, 300 steps, lr 0.02,
scale 10.0, prefill_only, chat template, completion-only parse, max_new 2,
`--conditions full` (`base organ sham null prompt_only matched_lora`),
`--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`.
`b_init=fixed` was selected on dev (`artifacts/todo8/dev_b_init.md`): zero
seed variance on both hosts. Seeds 1/2 on the full split use
`--replicate-from` to replay deterministic non-sham conditions from an
independent full run while evaluating `sham` freshly (item-hash verified);
independent 3-seed confirmation receipts are also sealed to prove determinism.

## SmolLM2-135M-Instruct (bus 28, 7,344 items)
Independent full run: `artifacts/todo8/t1_full_smollm2/seed2/run.db`.
Deterministic replicates with fresh sham: `seed0/run.db`, `seed1/run.db`
(all three receipts pass; organ/base/null/prompt_only/matched_lora identical
to 4 decimals, sham = 17.05% / 5.99% / 25.07%).

| Condition | Accuracy | Lift vs base | McNemar p (vs base) | Base-right | Base-wrong |
|---|---:|---:|---:|---:|---:|
| base | 24.21% | — | — | 100.00% | 0.00% |
| organ | **50.71%** | **+26.50 pp** | **0.0** | 75.03% | 42.94% |
| sham (seed 0/1/2) | 17.05 / 5.99 / 25.07% | ≤ +0.86 pp | ≥ 0.2568 | — | — |
| null | 24.21% | 0.00 pp | 1.0 | 100.00% | 0.00% |
| prompt_only (4-shot) | 24.81% | +0.60 pp | 0.4307 | 17.49% | 27.15% |
| matched_lora (r=8, lr=0.002) | 46.06% | +21.85 pp | 0.0 | 46.34% | 45.98% |

- Primary gate: `organ − max(base, sham) = +25.64 pp ≥ 10 pp`; exact McNemar
  p = 0.0; net corrected = +1,946; `null == base`; `sham ≤ base + 0.05`;
  all invariants pass; **PASS**.
- Socket trainable params = 9,216 (0.00685% of 134,515,008 host params);
  matched-LoRA = 921,600 (0.685%). Socket beats matched-LoRA by +4.65 pp at
  100× fewer trainable params with bit-identical revert.
- Base-right preservation = 75.03% (444 of 1,778) without the gate; the
  dev-selected error-probe arm (T1 Arm B) closes most of the remaining
  degradation.

### T1 Arm B — dev-selected error-probe gate (SmolLM2, seed 0)
Probe trained on 128 dev hidden states (`artifacts/todo8/probes/smollm2_agnews/`):
threshold 3.4253 fires on 95/95 base-wrong and 0/33 base-right dev items.
Evaluated on the carved confirmation and fresh_ood splits (untouched during
probe selection), `--conditions controls --purpose confirmation`:

| Split | Base | Organ (gated) | Sham | Null | Lift | p | Base-right preserved | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| confirmation (128) | 21.88% | 43.75% | 24.22% | 21.88% | +21.87 pp | 0.0 | 92.86% | PASS |
| fresh_ood (128) | 30.47% | 45.31% | 25.78% | 30.47% | +14.84 pp | 2.1e-5 | 97.44% | PASS |

Bundles: `artifacts/todo8/t1_gated_smollm2/{confirmation,fresh_ood}_seed0/run.db`.

## Qwen2.5-0.5B-Instruct (bus 18, 7,344 items)
Independent full run: `artifacts/todo8/t1_full_qwen/seed0/run.db`.
Deterministic replicates with fresh sham: `seed1/run.db`, `seed2/run.db`
(all three receipts pass; organ/base/null/prompt_only/matched_lora identical
to 4 decimals, sham = 53.04% / 47.36% / 25.63%).

| Condition | Accuracy | Lift vs base | McNemar p (vs base) | Base-right | Base-wrong |
|---|---:|---:|---:|---:|---:|
| base | 58.47% | — | — | 100.00% | 0.00% |
| organ | **85.59%** | **+27.12 pp** | **0.0** | 94.90% | 72.49% |
| sham (seed 0/1/2) | 53.04 / 47.36 / 25.63% | ≤ 0 pp | 0.0 | — | — |
| null | 58.47% | 0.00 pp | 1.0 | 100.00% | 0.00% |
| prompt_only (4-shot) | 36.97% | −21.50 pp | 0.0 | — | — |
| matched_lora (r=8, lr=0.002) | 0.83% | −57.64 pp | 0.0 | — | — |

- Primary gate: `organ − max(base, sham) = +27.12 pp ≥ 10 pp`; exact McNemar
  p = 0.0; net corrected = +1,992; `null == base`; `sham ≤ base + 0.05`;
  all invariants pass; **PASS** (cross-family confirmation).
- Socket trainable params = 14,336 (0.00290% of 494,032,768 host params);
  matched-LoRA = 1,081,344 (0.219%, 75.4× socket). Matched-LoRA collapsed on this host at
  lr 0.002 (0.83%); no hyperparameter tuning on full_test was performed, so
  the number is published as an honest secondary boundary.
- Base-right preservation = 94.90% without a gate.
