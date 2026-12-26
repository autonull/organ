#!/usr/bin/env bash
set -euo pipefail
/usr/bin/python tools/run_service_impact.py --host SmolLM2-135M-Instruct --skill-id hf_public_agnews_instruct --trainer ce_e2e --bus-layer 28 --eval-split full_test --max-eval-items 512 --train-steps 300 --rank 8 --lr 0.02 --scale 10.0 --seed 0 --b-init fixed --output artifacts/todo8/t2_service/smollm2_gpu
