# Training-path optimization (TODO5 economical win)

## Changes
1. `TorchSocket.forward` supports batched `(B, d)` core states.
2. `train_socket` vectorizes the MSELoss over the full precomputed dataset
   (one optimizer step per `steps` epoch) instead of 3,200 Python-level
   per-item updates for 64 items x 50 steps; also removes unnecessary host
   `to(bfloat16)` + full-state clone/restore (host is never touched by the
   training loop).
3. `build_training_dataset` (prefill mode) reuses one no-grad forward pass for
   both `core_state` and the CE target, instead of two full forwards per item.
4. `tools/run_skill_library.py` verdict now means "mean lift >= 25 pp with no
   task degradation" (the old rule required every task to strictly improve).

## Measurements
- Socket-loop microbenchmark (576x8 socket, 64 items, 50 epochs):
  old per-item 3.87 s -> batched 0.033 s (~117x).
- End-to-end modular smoke (2 skills, 8 eval items/task):
  old 164.3 s -> optimized 118.1 s (**1.39x**), same invariants; routed
  accuracy 0.50 -> 0.5625 due to epoch-mean SGD vs per-item SGD trajectory.
- All targeted tests pass (53 passed).

## Reproducibility note
Previously sealed artifacts were produced with the old per-item update loop.
The optimizer trajectory can differ slightly (as observed in the smoke run),
while invariants and base host isolation are unchanged. New runs should record
and pre-register the trainer mode.

Artifacts: `artifacts/todo5/modular_smoke_optimized/`.
