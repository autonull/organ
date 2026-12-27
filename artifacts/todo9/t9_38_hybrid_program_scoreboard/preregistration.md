# T9_38 pre-registration — hybrid capability program + real-model public scoreboard

**Plan:** TODO11 W15 (P0), probe `t9_38_hybrid_program_scoreboard`.
**Written before any confirmation/OOD evaluation and before sealing T9_38.**

## Frozen inputs
- Host: `SmolLM2-135M-Instruct` (frozen, bus layer 28, CUDA).
- Public skill: `hf_public_agnews_instruct` on sealed `agnews.json`
  (train 512 / confirmation 128; split hashes from
  `organforge/skills/public_data/manifest.json`; confirmation untouched by
  T9_38 dev work).
- Trainer recipe: `ce_e2e`, rank 8, lr 0.02, steps 300, train 512,
  delta scale 10.0, `prefill_only`, chat template on, completion-only parse,
  max_new 2, seed 0.
- Conditions: `base organ sham null prompt_only matched_lora`.
- Exact core panel: 13 sealed exact cores (`calendar_arith` included) using
  sealed golden prompts plus fixed declarative/ops prompts; exact outputs must
  be `exact_certified` / `per_answer`.
- Hybrid manifest: one `ControlProgramManifest` with 13 exact core refs plus
  one `neural_skills` entry bound to the trained socket SHA-256, skill spec
  SHA-256, host fingerprint reference, split SHA-256, and gate verdict.
- Routing: deterministic, at most one arm active; learned skill proposals are
  labeled `statistical_skill` / `statistical_only` and never certified.

## Gate and kill rule
- Primary statistical gate (AG News confirmation, n=128):
  `organ - max(base, sham, prompt_only) >= 0.10`, exact McNemar organ-vs-base
  `p < 0.01`, `net_corrected > 0`, `null == base`, `sham <= base + 0.05`.
  `matched_lora` must pass or be published as an explicit HOLD with the exact
  reason/metric.
- Hybrid program gate: exact panel 100% certified, 0 wrong certified claims,
  `BaseMut=0`, bit-identical revert, 13-core manifest/runtime legacy v10
  digests unchanged, one manifest/receipt verifies both neural skill and exact
  core paths, statistical outputs never mislabeled certified.
- Kill rule: legacy break, host mutation, wrong certified claim, mislabeled
  statistical output, leaked/OOD-tuned split, or unverifiable artifact.
- Budget: CPU exact panel + <=15 min GPU total for the public scoreboard.
