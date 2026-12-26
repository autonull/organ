# TODO8 — Simultaneous two-organ admission pre-registration

Written before running the dev-selected two-organ recipe on confirmation splits.

## Dev-selected recipe
- Host: Qwen2.5-0.5B-Instruct (24 layers, bus 18), `--device auto`, seed 0.
- Dev sweep (`artifacts/todo8/t3_multitask/dev_trec_qwen/`): rank 16, scale 10
  gave TREC dev 90.62% (116/128, p=0.0), clearing the `InterferencePanel`
  own-task recall floor of 0.90; rank 8 scale 10 was 89.06%.
- Organ 1: `hf_public_agnews_instruct`, `ce_e2e` rank 8, scale 10, 512 train,
  300 steps, lr 0.02, `b_init=fixed`.
- Organ 2: `hf_public_trec_instruct`, `ce_e2e` rank 16, scale 10, 512 train,
  300 steps, lr 0.02, `b_init=fixed`.
- Law18Gate `p_min` and per-slot `tau` selected on dev cosine similarity only;
  `mus` set from service-computed bus-layer prototypes.
- `InterferencePanel` admission on measured dev own-task recall, false fires on
  existing task dev, false fires on 100 neutral chat prompts, route steal,
  neutral KL.

## Confirmation protocol
- Evaluate both task confirmation splits (128 items each) through
  `WorkbenchService` with both organs mounted, plus 100 neutral chat prompts.
- Gate: `InterferencePanel.accepted == True`, `base_mut_zero`,
  `gradient_isolation`, `at_most_one_slot`, `bit_identical_revert`, `revert_ok`,
  offline `organforge verify <workspace/db.sqlite>`.
- Primary task accuracy reported per task with exact McNemar p vs base; no
  tuning on confirmation.
