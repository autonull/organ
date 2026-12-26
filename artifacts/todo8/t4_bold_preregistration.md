# TODO8 T4-BOLD — Generative steering pre-registration

Written before any multi-token evaluation. This is an attempt to **break the
anticipated T4 mechanism wall** ("prefill-only steering reaches the first-token
distribution, not autoregressive trajectories") with a decisive, sealed test.

## Frozen target and splits
- Skill: `hf_public_bbh_boolean_rationale_instruct` (official
  `lukaemon/bbh:boolean_expressions`, 250 labeled items).
- Target is a **multi-token certified derivation** (~15–25 tokens), produced by
  the AST evaluator and verified line-by-line against the independent
  shunting-yard evaluator in `organforge/grounding/exact_core_solver.py`,
  ending with `Answer: True|False`.
- Frozen splits (byte-identical to `organforge/skills/public_data/bbh_boolean.json`):
  64 train, 64 dev, 64 confirmation, 58 fresh_ood; id + normalized content
  overlap = 0 (`leakage_free = True`).
- Headline eval split: `full_test` = confirmation ∪ fresh_ood = **122 untouched
  official items**, disjoint from train and dev. All 250 official items are
  reported separately for completeness.

## Frozen method (generative capability recipe)
- `ce_e2e` with `target_mode=answer_sequence`: prefill-only delta injected at
  the last prompt position, full-vocabulary CE over **every teacher-forced
  answer token** through the frozen upper layers (single injection, whole
  trajectory supervised).
- Socket: `TorchSocket(d_model, rank=8, b_init=fixed)`, `A=0`.
- Train: 64 official train items, 300 steps, Adam lr 0.02, deterministic
  minibatch 16, scale 10.0, prefill_only.
- Eval: chat template, completion-only parse of final `Answer: True|False`,
  `max_new=32`, greedy. Secondary metric: derivation matches the certified
  AST chain.
- Conditions (`--conditions full`): `base organ sham null prompt_only matched_lora`.
  Matched-LoRA uses the same `answer_sequence` objective, rank 8, lr 0.002,
  300 steps. Prompt-only is the frozen 2-example rationale few-shot variant.
- Hosts: `SmolLM2-135M-Instruct` bus 28 (primary); `Qwen2.5-0.5B-Instruct`
  bus 18 (cross-family if primary passes). `--device auto`.
- Seeds: 0/1/2 (all five seed roles recorded); deterministic `b_init=fixed`
  allows `--replicate-from` for seeds 1/2 with fresh sham.

## Primary gate (TODO7 Rule 3 + TODO8 §2 hardening)
Per seed on `purpose=confirmation` with `--effect-floor 0.10
--mcnemar-alpha 0.01 --prereg-path artifacts/todo8/t4_bold_preregistration.md`:
- `organ − max(base, sham) ≥ 0.10`
- exact McNemar organ vs base `p < 0.01`, `net_corrected_items > 0`
- `null == base`, `sham ≤ base + 0.05`
- `base_mut_zero`, `gradient_isolation`, `zero_init_noop`, `injection_count`,
  matched-LoRA invariants pass, every receipt verifies offline.

## Stretch and stop rules
- If primary passes on both hosts: attempt GSM8K full official test (1,319
  items) with multi-token rationale targets under a separate pre-registration.
- If primary fails: publish the exact number and a named mechanism wall (no
  tuning on confirmation/fresh_ood; no flag promotion on noise).
