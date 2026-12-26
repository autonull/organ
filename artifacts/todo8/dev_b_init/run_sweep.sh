#!/usr/bin/env bash
set -euo pipefail
for b in random fixed orthonormal; do
  for s in 0 1 2; do
    echo "$b $s"
  done
done | xargs -P 3 -n 2 bash -c '
  b="$0"; s="$1"
  python tools/run_experiment.py \
    --model-id SmolLM2-135M-Instruct --device auto --bus-layer 28 \
    --skill-id hf_public_agnews_instruct --trainer ce_e2e \
    --max-train-items 512 --train-steps 300 --rank 8 --lr 0.02 \
    --inference-delta-scale 10 --max-new 2 --use-chat-template \
    --parse-completion-only --conditions controls --purpose exploratory \
    --eval-split heldout --seed "$s" --b-init "$b" \
    --output "artifacts/todo8/dev_b_init/${b}_seed${s}" \
    > "artifacts/todo8/dev_b_init/${b}_seed${s}.log" 2>&1
'
