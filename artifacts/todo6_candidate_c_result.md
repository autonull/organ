# Candidate C result — optimized 8-skill library rerun

## Setup
- Command: `python tools/run_skill_library.py --config-version todo6-v2
  --output artifacts/todo6/skill_library_8_v2`
- Model: `SmolLM2-135M-Instruct`, bus layer 28, seed 0, rank 8, 50 steps,
  batched trainer, 8 tasks / 8 held-out items each (64 mixed requests).
- Old provenance preserved: `artifacts/todo5/skill_library_8/` untouched; new
  run records `config_version: todo6-v2` in manifest and summary.

## Result
| Metric | Value |
|---|---:|
| Base accuracy | 12.50% |
| Routed accuracy | **50.00%** |
| Mean lift | **+37.50 pp** |
| Socket parameter share | 0.0548% |
| Bit-identical revert | true |
| Sealed verdict | **PASS** |
| Receipt verified offline | true |
| Wall time | 306.0 s (~5.1 min) |

Per-task: +50, +37.5, +25, +50, +50, +37.5, 0, +50 pp; no task degraded
(Task 7 flat 50% -> 50%). All invariants true: BaseMut=0, gradient isolation,
zero-init no-op, exactly one injection per request, bit-identical revert.

Artifacts: `artifacts/todo6/skill_library_8_v2/`.

## Follow-up v3 — larger-n eval (16 items/task)
Command: `python tools/run_skill_library.py --config-version todo6-v3
--per-task-items 16 --output artifacts/todo6/skill_library_8_v3`

| Metric | Value |
|---|---:|
| Base accuracy | 14.06% |
| Routed accuracy | **49.22%** |
| Mean lift | **+35.16 pp** |
| Sealed verdict | **PASS** |
| Revert bit-identical | true |
| Wall time | 400.9 s (~6.7 min) |

Per-task (n=16 each): lifts +43.8, +37.5, +6.3, +43.8, +43.8, +43.8, +6.3,
+56.3 pp; no task degraded. Exact McNemar p per task: 0.0156, 0.0313, 1.0,
0.0156, 0.0156, 0.0156, 1.0, 0.00391 (Task 8 reaches p < 0.01). All invariants
and sealed receipt verify offline.

Artifacts: `artifacts/todo6/skill_library_8_v3/`.
