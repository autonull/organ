# Candidate A v5 pre-registration — conservative abstention on fresh 64-word OOD

Written **before** touching the fresh2 OOD panel. Threshold selected on dev by
a stated rule (not on OOD).

## Frozen task and splits
- Skill: `hf_semantic_label_fresh2_instruct` (same animal->A / object->B task
  and v1 train/dev items; 64-word OOD panel from new words disjoint from all
  prior semantic and parity word inventories).
- Train split: 64 items; SHA-256 =
  `37ab1fb5ccd27a8ead178b0cca42735fed3b69a9c6dbfb2708d3d2969e464038`
- Held-out dev split: 32 items; SHA-256 =
  `86777eee5e35969f16b48ffcf0addc0768a544f2d0651e41e54f475780234f2f`
- Fresh2 OOD split (untouched): 64 items; SHA-256 =
  `4a7baf203b74f07cfb23e5f1e7d3edea514d941b9065e403de32029dd1192426`

## Frozen model and configuration
- Model: `Qwen2.5-0.5B-Instruct`
- Model fingerprint: `b3fc8ee06fb252f8ac31b7499404d13e938acfe8d0e3e82f55c4f2a737cc1c16`
- Bus layer: 22; socket rank: 8; lr: 0.01; train steps: 50; trainer: `batched`
- Preservation method: residual training on all 64 train candidates
  (`--train-filter base_wrong`, `--max-train-items 64`, no right-zero target
  weight) + conservative confidence gate
- Gate threshold selection rule (dev only): smallest threshold in the held-out
  dev sweep with base-right subset = 100% and base-wrong subset >= 50%;
  from `candidate_a_v4_explore/gate_sweep.json` weight 0.0 this is
  **0.3766498565673828** (fires 9/32 dev, base-wrong 57.1%, base-right 100%)
- Training targets: `prefill`, train delta scale 2.0
- Inference: max_new 2, chat template on, parse completion only,
  prefill_only injection, inference delta scale 1000
- Conditions: `base`, `organ`; seeds: 0, 1, 2
- OOD eval: `--eval-split ood --max-eval-items 64`
- Confirmation rule: `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`

## Prior evidence
Dev full 32 items (weight 0.0, threshold 0.37665): base 78.13% -> organ 90.63%
(+12.5 pp), base-right 100%, base-wrong 57.1%. A v4 exploratory probe on the
already-seen v2 OOD panel gave +21.9 pp (p=0.039), base-right 94.4%; that probe
was diagnostic only and is not used as confirmation.

## Success rule
All 3 fresh2-OOD seeds pass: organ - base >= 10 pp, McNemar p < 0.01, all
invariants (BaseMut=0, gradient isolation, zero-init no-op, injection count)
true, and sealed receipts verify offline.
