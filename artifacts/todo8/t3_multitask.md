# TODO8 T3 — Multi-task classification and multi-organ routing

Pre-registration: `artifacts/todo8/t3_preregistration.md`.

## SST-2 / SmolLM2-135M-Instruct (bus 28)
Dataset fact correction: `stanfordnlp/sst2` has **872 labeled validation rows**
(HF `test` of 1,821 has label −1); TODO8's "1,823 labeled" is corrected to
872. Full official validation split used (superset of dev/confirmation/fresh_ood).

| Arm | Base | Organ | Sham | Null | Lift vs max(base,sham) | p | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| Ungated (`full_validation`, 872) | 50.00% | 58.83% | 49.54% | 50.00% | +8.83 pp | 0.000425 | HOLD (below 0.10 floor) |
| Dev-selected error-probe gate (`full_validation`, 872) | 50.00% | **61.35%** | 49.43% | 50.00% | **+11.35 pp** | **0.0** | **PASS** |

Probe: `artifacts/todo8/probes/smollm2_sst2/` (threshold 3.0625, fires on
62/62 base-wrong and 0/66 base-right dev items). Bundles:
`artifacts/todo8/t3_multitask/sst2_fullval{, _gated}/run.db`.

## Extra single-token slices (unified loader, no new parser code)
| Skill | Base | Organ | Sham | Null | Lift | p | Bundles |
|---|---:|---:|---:|---:|---:|---:|---|
| TREC (6 classes, 128 confirmation) | 0.78% | **63.28%** | 0.78% | 0.78% | +62.50 pp | 0.0 | `t3_multitask/trec_confirm*/run.db` |
| DBpedia (14 classes, 128 confirmation) | 4.69% | **37.50%** | 0.00% | 4.69% | +32.81 pp | 0.0 | `t3_multitask/dbpedia_confirm*/run.db` |

## Simultaneous two-organ admission: PASS (Qwen2.5-0.5B, AG News + TREC)
Pre-registration: `artifacts/todo8/multi_organ_preregistration.md`; dev-selected
TREC rank 16 / scale 10 (`dev_trec_qwen/r16_s10`: 90.62% dev, p=0.0).
`artifacts/todo8/t3_multitask/multi_organ_qwen_confirm/summary.json`:

| Task | Base → Organ (both mounted) | Revert | Slot |
|---|---:|---:|---:|
| AG News (128 confirmation) | 44.53% → **88.28%** | 44.53% | 1 |
| TREC (128 confirmation) | 17.19% → **89.84%** | 17.19% | 2 |

`InterferencePanel` **accepted**: own-task recall 0.90625 ≥ 0.90, 0 false fires
on existing task dev, 0 false fires on 100 neutral chats, 0 route steal,
neutral KL 0. `at_most_one_slot`, `base_mut_zero`, `bit_identical_revert`,
`revert_ok` all True; workspace DB `workspace/db.sqlite` verifies offline.

## Two-organ Law18Gate + InterferencePanel: HOLD boundary (SmolLM2, AG News + SST-2)
`artifacts/todo8/t3_multitask/multi_organ_v3/summary.json`:
- Law18Gate cosine routing (dev-selected `p_min`, `tau`): **0 false fires** on
  other-task dev prompts (64/64) and **0 false fires** on 100 neutral chats;
  no route steal; `at_most_one_slot = True`.
- `base_mut_zero = True`, `bit_identical_revert = True`, `revert_ok = True`
  (base → organ → revert exact on both task slices).
- `InterferencePanel` **rejected** the second mount: SST-2 own-task recall
  0.594 < 0.90 floor. Per the T3 stop rule, the boundary is published and the
  single-organ AG News capability stays shipped (no simultaneous multi-organ
  composition claim).
