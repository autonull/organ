# TODO8 Bet D — Minimal-resource capability pre-registration

Written before touching `full_test` with any reduced-rank or reduced-data
recipe. Dev-only sweeps (`artifacts/todo8/t6_portability/dev_sweeps.json`,
`data_n*/summary.json`) selected:
- Minimum rank achieving the T1 effect floor on dev: **rank 2** (SmolLM2 dev
  25.78% → 64.84%, +39.06 pp, p=0.0; Qwen dev 61.72% → 80.47%, +18.75 pp,
  p=3.9e-5). Trainable params = 2·rank·d_model = 2,304 (SmolLM2, 0.00171%)
  or 3,584 (Qwen, 0.00073%).
- Minimum labeled train items tested: **16** (SmolLM2 dev 25.78% → 60.16%,
  +34.38 pp, p=1e-6, rank 8, 300 steps).

## Frozen confirmation recipes
1. `minimal_rank`: rank 2, 512 train items, 300 steps, lr 0.02, `b_init=fixed`,
   scale 10.0, prefill_only, chat template, completion-only parse, max_new 2,
   `--conditions controls`, `--purpose confirmation --effect-floor 0.10
   --mcnemar-alpha 0.01 --prereg-path artifacts/todo8/bet_d_preregistration.md`,
   `--eval-split full_test` (7,344 untouched items), seeds 0/1/2 (deterministic
   `b_init=fixed`; seeds 1/2 may use `--replicate-from seed0` with fresh sham).
   Hosts: SmolLM2-135M-Instruct (bus 28), Qwen2.5-0.5B-Instruct (bus 18).
2. `minimal_data`: rank 8, **16** train items, 300 steps, same frozen method
   and gate, SmolLM2 `full_test` seed 0.

## Gate
TODO7 Rule 3 + TODO8 hardening: organ − max(base, sham) ≥ 0.10, exact McNemar
p < 0.01, net corrected > 0, null == base, sham ≤ base + 0.05, all invariants
pass, receipt verifies offline. No tuning on full_test.
