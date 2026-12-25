# Impact track — AG News cross-family confirmation (Qwen2.5-0.5B-Instruct)

Written before touching Qwen confirmation or fresh-OOD splits. Method and
frozen data inventories are identical to the SmolLM2 AG News impact track;
only the host-specific bus layer changes (R0 lock: Qwen 24 layers, d=896,
bus layer 18).

## Frozen target and splits
- Skill: `hf_public_agnews_instruct` — identical core/skill and split hashes as
  the SmolLM2 track (`organforge/skills/public_data/agnews.json`, leakage 0).
- Conditions: `base organ sham null`; seeds 0/1/2.
- Eval: `--eval-split confirmation --max-eval-items 128` and
  `--eval-split fresh_ood --max-eval-items 128`,
  `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`.

## Frozen model and method
- Model: `Qwen2.5-0.5B-Instruct`, bus layer 18, device `cuda`.
- Trainer: `ce_e2e`, 512 train items, 300 steps, lr 0.02, rank 8,
  `inference_delta_scale = 10.0`, prefill_only, chat template on,
  completion-only parse, max_new 2.

## Dev evidence (diagnostic only)
Seed 0, 128 held-out dev items: base 61.72% → organ 85.16% (+23.44 pp,
exact McNemar p = 1e-6), null = base, sham 56.25%, invariants pass,
verified offline (`artifacts/todo7/probe_agnews_qwen_dev/run.db`).

## Gate rule (TODO7 Rule 3)
Per seed: `organ - max(base, sham) >= 0.10`, exact McNemar organ vs base
`p < 0.01`, net corrected > 0; `null == base`; sham collapses toward chance;
invariants pass and receipts verify offline. Any post-hoc change voids the
receipt.
