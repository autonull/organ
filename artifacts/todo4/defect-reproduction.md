# TODO4 F0 — Defect reproduction (pre-fix)

Captured before fixes in `artifacts/todo4/f0-pre-fix-output.txt`.

## Hook defect (P3)
- Script: old `tools/run_p3_simple.py:make_organ_hook` on `SmallAttentionHost` fixture, two items, each with prefill + decode.
- Output: `P3_HOOK_INJECTION_COUNT_ACROSS_TWO_ITEMS= 1` (expected 2).
- Cause: call counter never reset between items; only the first forward call of the whole evaluation received the delta.

## Seed defect
- Script: construct `TorchSocket` after `torch.manual_seed(0)` vs `torch.manual_seed(1)`.
- Output: `SEED_CONTROLS_SOCKET_INIT: B_differs_when_global_state_differs= True`.
- Cause: `train_socket` called `torch.manual_seed(seed)` after socket construction, so the declared seed did not control socket init.

## Post-fix verification
- Unit tests: `tests/unit/experiments/test_harness_fixes.py` (hook per-item, no double injection, decode skip, zero-init no-op, seed ownership, train_socket RNG isolation, deterministic ordering).
- Minimal real defect check: `python -m organforge.experiments.defect_check` -> all checks true (`artifacts/todo4/defect_check_output.json`):
  - fixture hook per item, fixture socket seed, deterministic repeat, invariants, repeated invariants, receipt created and verified.
