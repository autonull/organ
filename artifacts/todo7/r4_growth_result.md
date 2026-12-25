# R4 — Visible growth: 16-skill library: PASS

Doubled TODO6's 8-skill library to 16 additive organs on the frozen
SmolLM2-135M-Instruct host (bus layer 28), batched trainer, seed 0, 16 eval
items/task, rank-8 sockets, prefill-only injection, scale 1000.

| Metric | Value |
|---|---:|
| Skills mounted | 16 |
| Base accuracy (mixed) | 16.41% |
| Routed accuracy (mixed) | 48.44% |
| Mean lift | +32.03 pp |
| No task degraded | yes (min per-task lift 0.0) |
| Total socket params | 147,456 (0.1096% of host) |
| Revert bit-identical | yes |
| Invariants | all pass |
| Verdict | **PASS** |
| Wall time | 834.7 s (CPU) |

Per-task lifts (pp): +43.8, +37.5, +6.2, +43.8, +43.8, +43.8, +6.2, +56.2,
+43.8, +50.0, +37.5, +37.5, 0.0, +31.2, +6.2, +25.0. No task degraded.

Bundle: `artifacts/todo7/r4_skill_library_16/run.db` (verified offline).
Tool: `tools/run_skill_library.py` (extended PAIRS to support 16 skills).
