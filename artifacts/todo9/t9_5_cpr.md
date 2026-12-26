# TODO10 P0 — Certified Program Router (CPR): PASS

Sealed evidence: `artifacts/todo9/t9_5_cpr/workspace/db.sqlite`
(receipt `1b2ffec8e544b7491a4aacc17a42be501e859fd0cf518caf743332cccfbabc74`, `organforge verify` OK). Program manifest:
`artifacts/todo9/t9_5_cpr/control_program_manifest.json`, `program_digest=3afaa0de466dff3e45a18baa35b641aa154d2f336014b9ed43fef162fa293e6f`.

## Claim and mechanism
One rank-8 zero-init socket (`4616` params,
`0.003419%` of the host), trained with `ce_e2e`
`target_mode=first_token` on `256` dev-only
calibration labels (≤256), emits one selector token (`A..E` → 5 exact cores,
`Q` → `QUIET_HOST`). Exact cores compute and certify; the socket never emits
an algorithm.

## Sealed metrics

| field | value |
|---|---|
| verified_coverage | 0.995 |
| verified_covered / n_core | 199 / 200 |
| accuracy_on_covered | 1.0 |
| selector_hits | 199 |
| unverified_delegations (abstained) | 1 |
| wrong_certified_answers | 0 |
| false_fire_on_neutral (N=200) | 0 |
| mixed_false_fires (N=200) | 0 |
| mixed_core_misroutes (selector-level) | 0 |
| route_steal_max_drop | 0.0 |
| interference_panel_accepted | True |
| ablation competing sockets admitted | 1 / 5 |
| ablation total calibration | 255 |
| host | SmolLM2-135M-Instruct L28 |
| host_fingerprint | c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0 |
| wall_time_s | 156.392 |

## Core table
| core | selector | core_spec_sha256 | certified / n | certified accuracy |
|---|---|---|---|---|
| ast_boolean | C | `930d8d4ab747a342…` | 40 / 40 | 1.000 |
| bbh_boolean | D | `cb6e97a5101c6860…` | 40 / 40 | 1.000 |
| gsm8k_arith | E | `293593be8a02ec48…` | 39 / 40 | 0.975 |
| z4_kv_arith | B | `f9bac03355419e43…` | 40 / 40 | 1.000 |
| z8_ledger | A | `be6e8db48f5b7b19…` | 40 / 40 | 1.000 |

## Ablation and boundaries
- N separately mounted sockets at the same calibration budget
  (255 labels total): **1/5**
  admitted by the frozen `InterferencePanel`; the shared selector admits **5/5**
  exact cores. See `admission` reasons in `t9_5_cpr/report.json`.
- One GSM8K test prompt (`The great dragon, Perg...`) was routed to `B`
  (`z4_kv_arith`) instead of `E`. The routed core verifier rejected the
  derivation, so the receipt abstained (`QUIET_HOST`): 0 wrong certified
  answers, 0 false fires on neutral/mixed streams, verified coverage 0.995.
- Invariants: 
| field | value |
|---|---|
| ablation_decisive | True |
| at_most_one_core | True |
| base_mut_zero | True |
| bit_identical_revert | True |
| interference_panel_accepted | True |
| oracle_level_covered | True |
| route_steal_zero | True |
| verified_coverage_gate | True |
| zero_false_fires | True |
