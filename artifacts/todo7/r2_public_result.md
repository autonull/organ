# R2 — Public-benchmark smoke verdict: HOLD (boundary)

## What was implemented
- `organforge/skills/hf_public.py`: frozen public-slice skills with loader,
  per-target parser, target-format disclosure, disjoint
  train/dev/confirmation/fresh-OOD splits, id + normalized-content leakage
  audit (= 0), and frozen few-shot variants for the prompt-only baseline.
- `tools/build_public_slices.py`: deterministic builder for frozen slices
  under `organforge/skills/public_data/`:
  - `hf_public_sst2_instruct` (64/64/64/64)
  - `hf_public_agnews_instruct` (64/64/64/64)
  - `hf_public_bbh_boolean_instruct` (64/64/64/58)
  - `hf_public_gsm8k_instruct` (single-token numeric subset, Qwen tokenizer,
    64/64/64/64)
- Runner supports `--eval-split confirmation|fresh_ood` and records the
  skill target/answer-format block in the manifest.

## Smoke screen (exploratory; Rule 2)
Command shape: `--max-train-items 16 --max-eval-items 8 --train-steps 10
--max-new 2 --inference-delta-scale 1000 --conditions base organ --purpose
exploratory`, one seed, chat template, completion-only parsing, prefill_only.

| Target | Host | Base | Organ | Lift | Net fixed | p (McNemar) | Invariants | Wall | Bundle |
|---|---|---:|---:|---:|---:|---:|---|---:|---|
| SST-2 | SmolLM2-135M-Instruct | 75.0% | 62.5% | −12.5 pp | −1 | 1.0 | pass | 297 s | `artifacts/todo7/smoke_sst2/run.db` |
| AG News | SmolLM2-135M-Instruct | 37.5% | 37.5% | 0.0 pp | 0 | 1.0 | pass | 305 s | `artifacts/todo7/smoke_agnews/run.db` |
| BBH boolean_expressions | SmolLM2-135M-Instruct | 87.5% | 62.5% | −25.0 pp | −2 | 0.5 | pass | 286 s | `artifacts/todo7/smoke_bbh/run.db` |
| GSM8K single-token | Qwen2.5-0.5B-Instruct | 0.0% | 0.0% | 0.0 pp | 0 | 1.0 | pass | 330 s | `artifacts/todo7/smoke_gsm8k/run.db` |

## Verdict and boundary
**HOLD — all three target classes are smoke-dead on the pre-specified tiny
panel.** Per Rule 2 / R2 stop rule, no target gets a pre-registered OOD
confirmation and no prompt-only/LoRA follow-up is justified on noise.

Named boundaries:
- SST-2: base already above the 15–70% headroom band on this slice (75%);
  socket injection degraded base-right items (3 broken / 2 fixed).
- AG News: base is in the headroom band (37.5%) but the 16-item / 10-step
  smoke produced exactly zero net corrections.
- BBH boolean_expressions: base is near ceiling on this slice (87.5%) and
  socket injection broke 2 base-right items.
- GSM8K single-token subset: base 0/8 and organ 0/8 — no signal to escalate;
  algorithmic exact-core fallback is needed if this target is revisited.

All four smoke bundles verify offline with `organforge verify <bundle>`.
Cost: ~5 min wall each on CPU (16 threads available), 0 trainable host params
(socket only), no GPU/joule meter.

## Next per plan
Skip R2 confirmation and matched-LoRA. Go to R3 using the verified semantic
skill (R2 HOLD) and R4 growth.
