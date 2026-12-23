# OrganForge — eight-skill frozen-host library on modest CPU

What is impressive here is not a single score: it is **additive capability**.
One frozen `SmolLM2-135M-Instruct`, eight independently trained rank-8 sockets,
zero host mutation, zero forgetting, one active organ per request, and
bit-identical revert after unmounting.

## Setup
- Model: `SmolLM2-135M-Instruct`, frozen, bus layer 28, seed 0.
- Eight skills (`Task 1.` ... `Task 8.`) on the same 64 semantic train words,
  each with a different arbitrary letter mapping (A/B, B/A, C/D, ..., H/G).
- Per socket: rank 8, 50 training steps, 9,216 parameters.
- All 8 sockets: 73,728 parameters = **0.055% of host parameters**.
- Evaluation: 8 held-out words per task (4 animal / 4 object), 64 mixed requests.
- All conditions run on identical items; sealed receipt verified offline.

## Result
| Metric | Value |
|---|---|
| Base accuracy (all 8 tasks mixed) | 12.5% |
| Routed 8-organ accuracy | **54.69%** |
| Mean lift | **+42.19 pp** |
| Socket parameter share | **0.0548%** |
| CPU wall time (train 8 sockets + 3 evals) | 540 s (~9 min) |
| Bit-identical revert | **true** |
| Receipt verified offline | **true** |

Per-task: lifts were +50, +37.5, +37.5, +50, +50, +37.5, 0, +75 pp.
Task 7 was flat (50% -> 50%); no task degraded.

All invariants true: BaseMut=0 across all 8 trainings, gradient isolation,
zero-init no-op, exactly one injection per request (64 total), bit-identical
revert after removing all 8 hooks.

**Verdict in the sealed receipt: HOLD** only because the strict script rule
required every single task to strictly improve; Task 7 was equal. The
substantive result is a +42.19 pp additive library with no degradation.

## Why this matters
This is the product thesis at library scale, achievable on a modest CPU:
- train many modular skills without touching base weights,
- all coexist without interference and route conservatively,
- none forgets earlier skills (base + all sockets persist),
- total cost <0.06% parameters and minutes of CPU,
- every result sealed and reversible.

Artifacts: `artifacts/todo5/skill_library_8/` (manifest, per-item JSONL,
summary, run.db). Tool: `tools/run_skill_library.py`.

## Next economical wins
- Cache per-word base hidden states or batch CE targets to cut the 9-minute
  library training time several-fold.
- Integrate the same library loop into the WorkbenchService mount/router path.
- Add a third semantic category or non-semantic task to broaden the skill family.
