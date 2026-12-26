# TODO8 T1 — Headline hardening pre-registration

Written before touching the full official AG News test inventory for any
claim. Method frozen on held-out dev (`artifacts/todo8/dev_b_init/` and
`artifacts/todo8/dev_b_init_qwen/`).

## Frozen target and splits
- Skill: `hf_public_agnews_instruct`; answer format disclosed in the prompt:
  A=World, B=Sports, C=Business, D=Sci/Tech, single letter.
- Unified inventories: `organforge/skills/public_data/manifest.json`.
- Core splits (id + normalized content overlap = 0): 512 train, 128 dev,
  128 confirmation, 128 fresh_ood — byte-identical to the TODO7 frozen items.
- Headline eval split: `full_test` = 7,344 items (official 7,600 AG News test
  minus 256 carved confirmation/fresh_ood and any content duplicates),
  disjoint by id and normalized content from train/dev/confirmation/fresh_ood.
  This split is untouched until the sealed T1 runs below.

## Frozen method (canonical capability recipe)
- Trainer: `ce_e2e` (full-vocabulary answer CE through frozen upper layers).
- Socket: `TorchSocket(d_model, rank=8)`, `A=0`, `b_init=fixed` (deterministic
  B projection selected on dev to remove seed variance).
- Train: 512 official train items, 300 steps, Adam lr 0.02.
- Injection: `prefill_only`, last prompt position, train/inference scale 10.0.
- Eval: chat template, completion-only parse, max_new 2, greedy.
- Conditions (`--conditions full`): `base organ sham null prompt_only matched_lora`.
  Primary gate uses `base organ sham null`; prompt-only (frozen 4-shot variant)
  and matched-LoRA (rank 8, 512 items, 300 steps, lr 0.002) are secondary
  comparisons in the same receipt.
- Seeds: 0/1/2 (all five seed roles recorded per receipt).
- Hosts: `SmolLM2-135M-Instruct` bus layer 28; `Qwen2.5-0.5B-Instruct`
  bus layer 18; `--device auto` (CUDA on this workstation).
- Optional base-right preservation arm: dev-selected learned linear error
  probe (`LinearErrorProbe`), threshold fixed on dev only; evaluated on the
  carved confirmation + fresh_ood splits as a separate sealed receipt.

## Gate rule (TODO7 Rule 3 + TODO8 §2 hardening)
Per seed, on `purpose=confirmation` with `--effect-floor 0.10
--mcnemar-alpha 0.01 --prereg-path artifacts/todo8/t1_preregistration.md`:
- `organ − max(base, sham) ≥ 0.10`
- exact McNemar organ vs base `p < 0.01`, `net_corrected_items > 0`
- `null == base` (exact)
- `sham ≤ base + 0.05` (explicit sham collapse check)
- `base_mut_zero`, `gradient_isolation`, `zero_init_noop`, `injection_count`,
  matched-LoRA invariants pass, and every receipt verifies offline.

No tuning on full_test, confirmation, or fresh_ood. Any post-hoc method change
voids the receipt.
