# TODO4 F5/F6 — Exploratory trials and HOLD

All trials used the canonical runner and are `EXPLORATORY`.

| Trial | Skill | Bus layer | Train/Eval items | Steps | Base | Organ | Lift | Invariants | Wall time |
|---|---|---|---|---|---|---|---|---|---|
| T1 | hf_repeat_instruct | 28 | 4 / 4 | 10 | 0.0% | 0.0% | 0.0 pp | pass | 35.5 s |
| T2 | hf_arithmetic_instruct | 14 | 4 / 4 | 10 | 75.0% | 75.0% | 0.0 pp | pass | 35.5 s |

Both passed smoke invariants and receipt verification. Neither showed signal.
F6 decision: **HOLD** — no candidate is promoted to pre-registered confirmation
because no exploratory trial showed positive signal. Details:
`artifacts/todo4/f5_summary.json` and `artifacts/todo4/f5/`.
