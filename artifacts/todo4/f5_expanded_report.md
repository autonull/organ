# TODO4 F5/F6 expanded exploration (continuation)

All trials are EXPLORATORY unless labeled confirmation. Canonical runner used
throughout; every trial passed invariants and receipt verification.

## Key finding: injection delta magnitude
On `SmolLM2-135M-Instruct` / `hf_arithmetic_instruct`, hidden-state norm at
layer 28 is ~667 while the trained socket delta norm is ~0.033. Original
inference scale 10 changes logits by only ~0.024 (no argmax change). Sweeping
scale exposed usable signal.

## Scale/rule sweep (seed 0, 4-item dev subset: heldout 004,007,001,002)
Artifact: `artifacts/todo4/f5/scale_sweep_seed0.json`
- `prefill_only` scales 100/300/3000/10000: fixed item `arith-instruct-2000-004`
  (base output explanatory text -> `8 * 10 = 80.`), subset lift +25 pp.
- `prefill_only` scale 1000: unstable on this subset (item 004 not fixed).
- `per_step` scale 100/300: same item fixed; scale >=1000 breaks multiple items
  because training targets only cover the prompt-prefill position.
- Item `arith-instruct-2000-007` (`0 * 9`, base `0 * 9 = 9`) cannot be fixed by
  prefill-only: first token `0` is already correct; error occurs at a later token.

## Multi-seed held-out exploitation (selected candidate: prefill_only, scale 100)
Full 16 train items, 50 steps, 8 held-out items, max_new=16:
- seed 0: base 75% -> organ 87.5% (+12.5 pp)
- seed 1: base 75% -> organ 87.5% (+12.5 pp)
- seed 2: base 75% -> organ 87.5% (+12.5 pp)
- Same item (`arith-instruct-2000-004`) fixed in all seeds.
Artifacts: `artifacts/todo4/f5/t7_scale100_seed{0,1,2}/`
Caveat: held-out panel was used during exploration, so this is selection, not confirmation.

## Additional screening
- `hf_repeat_instruct` base 0% (outputs assistant persona, not char).
- `hf_completion_instruct` base 0% (exact-match too strict / format mismatch).
- `hf_next_word` on base `SmolLM2-135M`: base ~17% on 6 held-out; scale
  100/1000/3000 produced no positive lift (scale >=1000 corrupts all outputs).
- `hf_completion` on base SmolLM2-135M / distilgpt2: base 0% on screened items.
Artifacts: `artifacts/todo4/f5/base_screen.json`, `artifacts/todo4/f5/t8_*`.
- `per_step` injection support added to hook/runner; expected injection
  invariant fixed for per-step mode.

## Pre-registered confirmation (F6) — HOLD
Pre-registration: `artifacts/todo4/f6_preregistration.md`
(OOD split, 8 items, seeds 0/1/2, base/organ/sham/null, scale 100, prefill_only,
effect floor +0.10).
Result on every seed: base = organ = sham = null = 87.5% (7/8), lift 0.0.
The single OOD failure is `19 - 20 = 1` (expected `-1`): first token `19` is
already correct; error is later, outside prefill-only reach.
Verdict: **HOLD** — candidate not promoted. Receipts verified for all seeds.

## Next direction
Prefill-only single-token targeting cannot fix errors after the first generated
token. A future exploratory direction is multi-position targets / decode-state
training (teacher-forced or generation-trajectory) before revisiting
confirmation. No claim is promoted from this work.
