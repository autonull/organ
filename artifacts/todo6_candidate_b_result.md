# Candidate B result — non-semantic word-length parity on SmolLM2-135M-Instruct

## Goal
Test whether an organ learns a non-semantic rule with a new balanced word list:
even letter count -> A, odd -> B. Skill:
`hf_word_length_parity_instruct` (64 train / 32 held-out / 32 OOD; balanced by
answer, parity, and animal/object category; disjoint word splits).

## Dev smoke (seed 0, 16 held-out items)
- Base 31.25% -> organ 68.75% (+37.50 pp)
- Exact McNemar p = 0.03125 (6 discordant base-wrong -> organ-right; 0 reverse)
- Base-right subset 100%, base-wrong subset 0% -> 54.5%
- All invariants and sealed receipt pass.

## Pre-registered OOD confirmation
`artifacts/todo6/candidate_b_preregistration.md` froze splits, model
fingerprint, config, 3 seeds, effect floor 0.10, and alpha 0.01 before OOD.

| Seed | Base | Organ | Lift | McNemar p | Net fixed | Strict verdict |
|---|---:|---:|---:|---:|---:|---|
| 0 | 12.50% | 50.00% | +37.50 pp | 0.000488 | +12 | PASS |
| 1 | 12.50% | 46.88% | +34.38 pp | 0.000977 | +11 | PASS |
| 2 | 12.50% | 40.63% | +28.13 pp | 0.035156 | +9 | HOLD (p >= 0.01) |

Mean OOD: base 12.50% -> organ 45.83% (+33.33 pp). All invariants and sealed
receipts verify offline. Strict pre-registered result: 2/3 seeds PASS, 1 HOLD
because seed 2 misses alpha 0.01; direction and effect replicate on all 3.

## Interpretation
Non-semantic parity is learnable by a tiny frozen-host socket and transfers to
unseen words. The strict 3-seed verdict is HOLD under alpha 0.01, so do not
promote as a confirmed claim yet; a larger OOD panel or lower-variance training
could settle seed-level significance.

Artifacts: `artifacts/todo6/candidate_b_*`.

## Follow-up v2 — fresh 64-item OOD panel
Pre-registered before running (`artifacts/todo6/candidate_b_v2_preregistration.md`)
on `hf_word_length_parity_fresh_instruct`: same dev-chosen method, fresh 64-word
OOD panel (32 A / 32 B, balanced by category/parity, disjoint from v1 words).

| Seed | Base | Organ | Lift | McNemar p | Net fixed | Strict verdict |
|---|---:|---:|---:|---:|---:|---|
| 0 | 9.375% | 48.44% | +39.06 pp | 0.0 | +25 | **PASS** |
| 1 | 9.375% | 48.44% | +39.06 pp | 0.0 | +25 | **PASS** |
| 2 | 9.375% | 59.38% | +50.00 pp | 0.0 | +32 | **PASS** |

All 3 seeds pass effect floor 0.10 and alpha 0.01; all invariants and sealed
receipts verify offline. Candidate B is now strictly confirmed on fresh OOD.

Artifacts: `artifacts/todo6/candidate_b_v2_*`.
