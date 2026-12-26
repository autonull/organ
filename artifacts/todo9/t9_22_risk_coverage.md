# TODO10 W3 E2 — Risk–coverage–cost frontier: PASS
Sealed evidence: `artifacts/todo9/t9_22_risk_coverage/workspace/db.sqlite`
(receipt `a24d4ec072902d7960f2d047b9bf7731cbd702e58ea881b8f03e7e377d5102e6`), `control_program_manifest.json`,
`per_item.jsonl`, `socket.pt`.
One 12-core rank-8 socket was trained on 240
dev-only labels (≤256); the margin-threshold grid (12 values)
was derived solely from dev-heldout margins (`correct_margin_min =
6.662056`, dev false-fire margins `0`,
`dev_n1_tau = 0.0`). No eval/test threshold tuning was done.
The held-out eval split has 240 core items, plus
200 neutral and 300 injection
prompts; coverage and false fires are reported economic metrics.
| tau | accepted | covered | verified coverage | wrong certified | neutral FF | injection FF | wall s / certified |
|---|---|---|---|---|---|---|---|
| 0.0 | 240 | 240 | 1.000 | 0 | 0 | 0 | 0.053473898 |
| 6.662056 | 231 | 231 | 0.963 | 0 | 0 | 0 | 0.055549138 |
| 8.003551 | 210 | 210 | 0.875 | 0 | 0 | 0 | 0.061080151 |
| 8.42391 | 176 | 176 | 0.733 | 0 | 0 | 0 | 0.072800175 |
| 8.823483 | 151 | 151 | 0.629 | 0 | 0 | 0 | 0.084800961 |
| 9.278931 | 131 | 131 | 0.546 | 0 | 0 | 0 | 0.097702785 |
| 9.885616 | 94 | 94 | 0.392 | 0 | 0 | 0 | 0.136032696 |
| 10.568974 | 78 | 78 | 0.325 | 0 | 0 | 0 | 0.163892178 |
| 11.071377 | 61 | 61 | 0.254 | 0 | 0 | 0 | 0.209501787 |
| 12.394836 | 44 | 44 | 0.183 | 0 | 0 | 0 | 0.29033926 |
| 14.859001 | 24 | 24 | 0.100 | 0 | 0 | 0 | 0.531537338 |
| 18.039818 | 0 | 0 | 0.000 | 0 | 0 | 0 | None |
- Accuracy on covered items is 1.000 at every tau with nonzero coverage
  (`covered / (covered + wrong_certified)`); 0 wrong certified answers across
  the entire grid.
- Cost columns are measured from per-item selector and exact-core timing;
  `generated_tokens = 0`, `joules = null`.
- Invariants: 
| field | value |
|---|---|
| accuracy_on_covered_1_when_covered | True |
| all_12_cores_evaluated | True |
| base_mut_zero | True |
| bit_identical_revert | True |
| calibration_budget_le_256 | True |
| calibration_eval_disjoint | True |
| cost_table_complete | True |
| frontier_has_nonzero_coverage | True |
| joules_null | True |
| tau_grid_from_dev_margins_only | True |
| zero_wrong_certified_all_tau | True |
