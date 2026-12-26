# TODO8 close report

## Headline outcome
A rank-8 zero-init socket (`2·rank·d_model` = 9,216 params on SmolLM2,
0.00685%; 14,336 on Qwen0.5B, 0.00290%), trained by `ce_e2e` full-vocabulary
answer CE through frozen upper layers with `b_init=fixed`, is a shipped,
reusable capability on frozen hosts with BaseMut=0 and bit-identical revert.

- **AG News full official test (7,344 disjoint items, leakage 0):**
  SmolLM2-135M 24.21% → 50.71% (+25.64 pp over max(base, sham), p=0.0, 3/3
  seeds PASS); Qwen2.5-0.5B 58.47% → 85.59% (+27.12 pp, p=0.0, 3/3 PASS).
- **Qwen2.5-1.5B** confirmation PASS (+10.15 pp, p=0.00235); full_test
  82.56% → 88.71% (+6.16 pp, p=0.0, 95.81% base-right) **HOLD under the 0.10
  effect floor** — published honestly as a host-strength boundary.
- **Service parity:** `tools/run_service_impact.py` matches runner accuracy to
  **0.00 pp** on both hosts; bit-identical revert; offline-verified workspace DBs.
- **Zero-shot cross-task transfer:** AG News-trained socket → TREC `full_test`
  0.00% → 21.24% (+21.24 pp, p=0.0, no target-task training).
- **Simultaneous two-organ composition (gated non-goal unlocked):**
  Qwen0.5B AG News + TREC PASS under `Law18Gate` + `InterferencePanel`,
  44.53% → 88.28% and 17.19% → 89.84%, 0 false fires on other-task dev and
  100 neutral chats, at-most-one-slot, bit-identical revert. SmolLM2 AG News +
  SST-2 remains HOLD (own-task recall 0.594 < 0.90).
- **Multi-task:** SST-2 full labeled validation (872) gated PASS 50.00% →
  61.35% (p=0.0); TREC 0.78% → 63.28%; DBpedia 4.69% → 37.50%.
- **Exact-core mechanism upgrade:** `hf_exact_z8_ledger` / `hf_exact_z4_kv_arith`
  HF wrappers certified (panel N/N, leakage 0, all derivations verify); exact
  fallback solves BBH 58/58 and GSM8K 55/64 where socket steering is HOLD.

## Named boundaries (published, no tuning)
- **Multi-token generative steering (`t4_bold.md`):** a closed-loop per-step
  rank-8 controller reproduces the exact certified derivation format across 32
  tokens, but does not teach algorithmic computation (BBH 65.62% → 56.25% /
  48.44%; GSM8K dev 1.56% → 3.12%, p=0.6875).
- **Negative/asymmetric zero-shot transfer:** AG News → SST-2 −14.11 pp;
  reverse TREC → AG News HOLD (p=0.4807).
- **Matched-LoRA:** collapsed on Qwen at lr 0.002 (0.83%); trailed socket on
  SmolLM2 by 4.65 pp at 100× more trainable params.

## Corrections recorded
- TODO7 sealed reports listed `147,456` socket params; the correct count for
  `TorchSocket(rank=8)` is `2·8·d_model` = 9,216 (SmolLM2) / 14,336 (Qwen0.5B).
  TODO7 artifacts are left untouched; all v8 docs use the corrected count.
- TODO8's "1,823 labeled SST-2 validation" is corrected to 872 labeled rows
  (HF test split of 1,821 is unlabeled).
- AG News official 7,600 test → 7,344 `full_test` after carving 256 and
  removing content duplicates; leakage audit 0.

## Integrity gate at close
Run after all tracks, before tagging:
```bash
organforge prove --json
python tools/verify_artifacts.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q
python -m organforge.experiments.defect_check
```
Results at close: `organforge prove` PASS (7/7), `verify_artifacts.py`
checked **205, failed 0**, pytest **587 passed, 89 skipped**, `defect_check`
DEFECT CHECK PASSED. Every new receipt carries `run.db` or workspace
`db.sqlite` and verifies offline. No history reinit. Close tag: `todo8-close`.
