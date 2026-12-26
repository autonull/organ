#!/usr/bin/env bash
set -euo pipefail
python tools/run_service_impact.py --host SmolLM2-135M-Instruct --skill-id hf_public_agnews_instruct \
  --trainer ce_e2e --bus-layer 28 --eval-split full_test --max-eval-items 512 \
  --seed 0 --b-init fixed --device auto --output artifacts/todo8/impact_bundle/run_smollm2
python tools/run_service_impact.py --host Qwen2.5-0.5B-Instruct --skill-id hf_public_agnews_instruct \
  --trainer ce_e2e --bus-layer 18 --eval-split full_test --max-eval-items 512 \
  --seed 0 --b-init fixed --device auto --output artifacts/todo8/impact_bundle/run_qwen
organforge verify artifacts/todo8/impact_bundle/workspace_smollm2.db
organforge verify artifacts/todo8/impact_bundle/workspace_qwen2.5.db
