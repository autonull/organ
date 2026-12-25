# R1 — Promote preserve-capability gate: PASS

Pre-registration: `artifacts/todo7/r1_preregistration.md` (frozen Candidate A v7
organ, probe, threshold, skill, fresh3 OOD panel, Qwen2.5-0.5B-Instruct, bus
layer 22; no tuning).

## Controls on fresh3 OOD (64 items; seeds 0/1/2)

| Seed | Base | Organ | Sham | Null | Organ−max(base,sham) | McNemar p (organ vs base) | Net fixed | Verdict |
|---|---:|---:|---:|---:|---:|---:|---:|---|
| 0 | 51.56% | 75.00% | 51.56% | 51.56% | +23.44 pp | 6.1e-5 | +15 | PASS |
| 1 | 51.56% | 75.00% | 51.56% | 51.56% | +23.44 pp | 0.000275 | +15 | PASS |
| 2 | 51.56% | 75.00% | 51.56% | 51.56% | +23.44 pp | 0.000275 | +15 | PASS |

- Null is exactly base on all seeds (zero-socket no-op sanity).
- Sham collapses to base/chance (0.5156; lift 0.0; never organ-level).
- Organ base-right preservation: 100% / 97.0% / 97.0%; invariants pass.
- Bundles: `artifacts/todo7/r1_controls_seed{0,1,2}/run.db`, verified offline.

## Prompt-only secondary comparison (frozen 4-shot skill variant)

`hf_semantic_label_fresh3_fewshot_instruct`, base condition, same OOD panel,
seeds 0/1/2 (identical deterministic base): **68.75%** vs organ **75.00%**
(organ − prompt-only = +6.25 pp). Prompt-only is a secondary baseline only; the
primary gate is organ vs max(base, sham).

Bundles: `artifacts/todo7/r1_promptonly_seed{0,1,2}/run.db`.

## Service-path mount / route / revert demo with gate

`tools/run_gated_service_demo.py` trains the v7 socket through
WorkbenchService, mounts it with the frozen probe gate, routes 64 fresh3 OOD
items, reverts, and verifies the sealed workspace bundle.

- Base 51.56% → gated 75.00% (+23.44 pp), net +15, exact McNemar p = 6.1e-5.
- Gate fired 18/64 items; routing matched probe threshold on every item.
- Base-right preserved 100%; revert bit-identical; base_mut_zero,
  gradient_isolation, zero_init_noop all pass.
- Verdict: **PASS**. Bundle:
  `artifacts/todo7/r1_gated_service_demo/workspace/db.sqlite`
  (`organforge verify` OK). Wall time ~1383 s CPU.

## Verdict

**PASS — Candidate A v7 preserve-capability gate is promoted as the first
shipped capability.** All primary and control gates hold on sealed bundles.
