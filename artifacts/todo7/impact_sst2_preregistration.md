# Impact track — SST-2 confirmation pre-registration

Same frozen method as AG News impact track; written before touching SST-2
confirmation or fresh-OOD splits.

## Frozen target and splits
- Skill: `hf_public_sst2_instruct` (`stanfordnlp/sst2`; answer format disclosed
  in manifest: A=negative, B=positive, single letter; official test split has
  unlabeled `-1` entries, so dev/confirmation/fresh_ood are disjoint draws from
  the official labeled validation split).
- Frozen inventories: `organforge/skills/public_data/sst2.json`
  (512 train / 128 dev / 128 confirmation / 128 fresh_ood; id + normalized
  content overlap = 0 across all splits).

## Frozen model and method
- Model: `SmolLM2-135M-Instruct`, bus layer 28, device `cuda`.
- Trainer: `ce_e2e`, 512 train items, 300 steps, lr 0.02, rank 8,
  `inference_delta_scale = 10.0`, prefill_only, chat template on,
  completion-only parse, max_new 2.
- Conditions: `base organ sham null`; seeds 0/1/2.
- Eval: `--eval-split confirmation --max-eval-items 128`,
  `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`.
- Prompt-only secondary: `hf_public_sst2_fewshot_instruct`, base condition.

## Dev evidence (diagnostic only)
Seed 0, 128 held-out dev items: base 51.56% → organ 77.34% (+25.78 pp,
exact McNemar p = 5.1e-5), null = base, sham 50.0%, invariants pass,
verified offline (`artifacts/todo7/probe_sst2_canonical_dev/run.db`).

## Gate rule (TODO7 Rule 3)
Per seed: `organ - max(base, sham) >= 0.10`, exact McNemar organ vs base
`p < 0.01`, net corrected > 0; `null == base`; sham collapses toward chance;
invariants pass and receipts verify offline. Any post-hoc change voids the
receipt.
