# TODO8 Bet B — Zero-shot cross-task socket transfer pre-registration

Written before touching any full-test or full-validation split for transfer
claims. Dev/confirmation probe: `artifacts/todo8/bet_b_transfer/report.json`
(AG News-trained socket, 128-item confirmation splits) showed:
- TREC: 0.78% → 15.62% (+14.84 pp, p=2.1e-5, sham=null=base)
- DBpedia: 4.69% → 4.69% (no transfer)
- SST-2: 53.91% → 38.28% (−15.62 pp, negative transfer)

## Frozen targets and splits
- Source socket: `hf_public_agnews_instruct`, 512 official train items,
  `ce_e2e`, rank 8, `b_init=fixed`, 300 steps, lr 0.02, scale 10.0,
  prefill_only, chat template, completion-only parse, max_new 2, SmolLM2-135M
  bus 28, seed 0. **No target-task training.**
- Target 1 (positive signal): `hf_public_trec_instruct`, `full_test` =
  113 official test items disjoint from TREC train/dev/confirmation/fresh_ood.
- Target 2 (negative boundary): `hf_public_sst2_instruct`, `full_validation` =
  872 labeled official validation rows (superset of dev/confirmation/fresh_ood).
- Reverse probe: source `hf_public_trec_instruct` → `hf_public_agnews_instruct`
  `confirmation` (128).
- All core splits leakage-free (`organforge/skills/public_data/manifest.json`).

## Frozen protocol and gate
- Conditions `base organ sham null`; `--purpose confirmation`
  `--effect-floor 0.10 --mcnemar-alpha 0.01
  --prereg-path artifacts/todo8/bet_b_preregistration.md`.
- Primary gate (TODO7 Rule 3 + TODO8 hardening): organ − max(base, sham) ≥ 0.10,
  exact McNemar p < 0.01, net corrected > 0, null == base, sham ≤ base + 0.05,
  invariants pass, receipt verifies offline.
- Negative transfer on SST-2 is published as a boundary (no tuning to fix it).
- Mechanism note: the socket may transfer an output-format/label-letter
  prior rather than topic semantics; this is an empirical question, not a
  pre-registered claim.
