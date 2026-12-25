# Impact track — AG News confirmation pre-registration

Written before touching the confirmation or fresh-OOD splits. Method frozen on
held-out dev (`artifacts/todo7/probe_agnews_canonical_dev/summary.json`).

## Frozen target and splits
- Skill: `hf_public_agnews_instruct` (`ag_news`, official public dataset;
  answer format disclosed in manifest: A=World, B=Sports, C=Business,
  D=Sci/Tech, single letter).
- Frozen inventories: `organforge/skills/public_data/agnews.json`
  (512 train / 128 dev / 128 confirmation / 128 fresh_ood; id + normalized
  content overlap = 0 across all splits).
- Confirmation split (untouched until this run): 128 items, SHA-256 computed
  at run time from `manifest.json` items.
- Fresh OOD split (held back for later if confirmation passes): 128 items.

## Frozen model and method
- Model: `SmolLM2-135M-Instruct`, bus layer 28, device `cuda`.
- Trainer: `ce_e2e` (end-to-end answer-token CE through the frozen upper
  layers and lm_head into a rank-8 zero-init socket; host frozen, BaseMut=0,
  gradient isolation verified).
- Train items: 512 (all train split), steps 300, lr 0.02, rank 8,
  `inference_delta_scale = train injection scale = 10.0`, prefill_only,
  chat template on, completion-only parse, max_new 2.
- Conditions: `base organ sham null`; seeds 0/1/2.
- Eval: `--eval-split confirmation --max-eval-items 128`,
  `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`.
- Prompt-only secondary: `hf_public_agnews_fewshot_instruct`, base condition,
  same split and seeds. Secondary only; never replaces the primary gate.

## Dev evidence (diagnostic only)
Seed 0, 128 held-out dev items: base 25.78% → organ 62.50% (+36.72 pp,
exact McNemar p = 0.0), null = base, sham 17.19%, invariants pass,
verified offline (`artifacts/todo7/probe_agnews_canonical_dev/run.db`).

## Gate rule (TODO7 Rule 3)
Per seed: `organ - max(base, sham) >= 0.10`, exact McNemar organ vs base
`p < 0.01`, net corrected > 0; `null == base`; sham collapses toward chance;
invariants pass and receipts verify offline. Any post-hoc change voids the
receipt.
