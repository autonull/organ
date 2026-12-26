# TODO9 T9-2 pre-registration: reversible capability library + adversarial truth

Frozen thresholds (no relaxation):
- `InterferencePanel` (`organforge/evidence/interference.py`):
  own-task recall ≥ 0.90, false-fire = 0 exactly on other-task prompts and
  neutral chats, neutral_chat_n ≥ 100 (T9-2 target ≥ 200), route-steal ≤ 0,
  neutral KL ≤ 0.
- `Law18Gate`: at-most-one-slot; dev-only `p_min` and `tau` selection.
- Invariants: `BaseMut=0`, bit-identical revert, sealed workspace `db.sqlite`
  verifying via `verify_bundle` and `organforge verify`.
- Target: ≥4 organs on Qwen2.5-0.5B-Instruct, ≥2 on SmolLM2-135M-Instruct,
  mixed unlabeled stream ≥200 prompts and ≥200 neutral chats.
- Any rejection publishes the exact failing criterion from `PanelResult.reasons`.
