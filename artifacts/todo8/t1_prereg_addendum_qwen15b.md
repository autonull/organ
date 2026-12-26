# TODO8 T1 addendum — Qwen2.5-1.5B-Instruct full official test

Written before touching `full_test` on this host. Extends
`artifacts/todo8/t1_preregistration.md` to the third host family.

- Host: `Qwen2.5-1.5B-Instruct` (28 layers, d=1536, bus layer 21 derived from
  `config.json` by `round(0.75 * num_hidden_layers)`), `--device auto`.
- Skill/splits: identical `hf_public_agnews_instruct` inventory and hashes
  (`full_test` = 7,344 items, leakage audit 0).
- Frozen method: `ce_e2e`, rank 8, `b_init=fixed`, 512 train, 300 steps,
  lr 0.02, scale 10.0, prefill_only, chat template, completion-only parse,
  max_new 2, `--conditions controls`, `--purpose confirmation`,
  `--effect-floor 0.10 --mcnemar-alpha 0.01
  --prereg-path artifacts/todo8/t1_prereg_addendum_qwen15b.md`, seed 0.
- Gate: organ − max(base, sham) ≥ 0.10, exact McNemar p < 0.01, net corrected
  > 0, null == base, sham ≤ base + 0.05, invariants pass, receipt verifies
  offline. No tuning on full_test.
