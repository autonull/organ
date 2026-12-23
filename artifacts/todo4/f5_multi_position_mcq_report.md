# TODO4 continuation — multi-position targets and MCQ task variation

## Implemented
- `target_mode="multi_position"`: teacher-forced answer-position CE target deltas
  (one `(core_state, target_delta)` per answer token) in canonical runner.
- `parse_completion_only` option for per-item grading.
- New exploratory skill `hf_arithmetic_mcq_instruct` (multiple-choice arithmetic,
  grounding panel 3/3, leakage-free), registered in `hf_instruct`.
- Unit tests added for multi-position dataset and MCQ skill.

## Exploratory results (SmolLM2-135M-Instruct, seed 0)
All runs passed invariants and receipt verification.

### Multi-position + per_step on held-out hf_arithmetic_instruct
`max_train_items=8`, `train_steps=20`, `max_new=16`:

| Scale | Base | Organ | Lift | Notes |
|---|---|---|---|---|
| 100 | 75% | 87.5% | +12.5 pp | fixes item 004 only |
| 300 | 75% | 87.5% | +12.5 pp | fixes item 004 only |
| 1000 | 75% | 87.5% | +12.5 pp | fixes item 004; item 005 text changes but remains correct |

Item 007 (`0 * 9`, answer `0`) remains wrong: its answer is one token, so
teacher-forced multi-position collapses to prefill-only; the error occurs on the
model's own generated trajectory (`0 * 9 = 9`), not on the teacher-forced path.
Conclusion: multi-position teacher forcing does not add value for single-token
answers; decode-trajectory targets would be needed.

### MCQ task variation
`hf_arithmetic_mcq_instruct`, `max_new=8`, full 16 train items, 20 steps,
`parse_completion_only=True`:
- scale 100/300: 25% -> 25% (0 lift)
- scale 1000: 25% -> 37.5% (+12.5 pp, 1 item) — model mostly emits biased `B)`/`C)`
  prefixes and is near chance; not promoted.

Artifacts: `artifacts/todo4/f5/t9_*`, `artifacts/todo4/f5/t12_*`.

## Status
No new candidate promoted. Best candidate remains prefill-only arithmetic
scale 100, already HELD at pre-registered OOD confirmation. Next technical gap
is training on generated decode trajectories, not teacher-forced answer tokens.
