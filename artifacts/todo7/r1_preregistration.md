# R1 pre-registration — promote preserve-capability gate (controls)

Written before running the R1 control conditions (sham / null / prompt-only).
The organ, probe, threshold, skill, split, and base/organ results are frozen
from TODO6 Candidate A v7; no tuning or re-selection is allowed.

## Frozen target
- Skill: `hf_semantic_label_fresh3_instruct` (64-word OOD panel, disjoint).
- Host: `Qwen2.5-0.5B-Instruct`, bus layer 22 (same as sealed v7).
- Organ: Candidate A v7 residual socket, rank 8, lr 0.01, 50 steps,
  `--train-filter base_wrong --max-train-items 64`, batched trainer.
- Probe: `artifacts/todo6/candidate_a_v7_probe_dev/best_probe.json`
  SHA-256 `7d50853536ff7bfd7958a70b1c29ea057ddba1100a2969293ab97108ac47ffe4`,
  threshold `4.914898872375488`.
- Inference: chat template on, completion-only parse, max_new 2, prefill_only,
  inference delta scale 1000, seeds 0/1/2.

## Conditions (new control receipt)
- `base`: frozen host, no organ.
- `organ`: trained socket + frozen error-probe gate (`--error-probe-*`).
- `sham`: magnitude-matched random socket, same frozen probe gate.
- `null`: zero-init socket, same frozen probe gate (no-op sanity).
- Prompt-only (secondary): frozen 4-shot skill variant
  `hf_semantic_label_fresh3_fewshot_instruct`, base condition only, same OOD
  panel and seed. Examples are fixed from the train split; no runner changes.

## Promotion rule (pre-registered)
Primary gate unchanged from TODO7 Rule 3:
1. For each seed, `organ - max(base, sham) >= 0.10` and exact McNemar
   organ vs base `p < 0.01`, with net corrected items > 0.
2. `null` matches `base` exactly (zero-socket no-op).
3. `sham` collapses toward chance (sham lift vs base < 0.10; no organ-level lift).
4. Invariants pass and sealed receipt verifies offline.
5. Prompt-only is reported as a secondary comparison and must not be confused
   with the primary gate.
PASS promotes Candidate A v7 to a shipped capability; otherwise it remains an
honest HOLD/experimental gate.
