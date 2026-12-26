#!/usr/bin/env bash
# TODO9 breadth-first bounded campaign (per-step timeout, low power).
set -u
export PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True
STATUS=artifacts/todo9/breadth_campaign_status.log
mkdir -p artifacts/todo9
: > "$STATUS"

run_step() {
  local name="$1"; local cap="$2"; shift 2
  local log="artifacts/todo9/${name}.log"
  echo "START $name cap=${cap}s $(date -u +%FT%TZ)" | tee -a "$STATUS"
  timeout "$cap" "$@" > "$log" 2>&1
  local rc=$?
  echo "END $name rc=$rc $(date -u +%FT%TZ)" | tee -a "$STATUS"
}

run_step t9_1_hybrid_bool 600 python tools/run_t9_1_hybrid.py \
  --tasks ast_boolean --ce-steps 200 --rl-items 4 --rl-samples 2 \
  --max-new 64 --eval-limit 32 \
  --output artifacts/todo9/t9_1_hybrid_bool

run_step t9_2_library_qwen 900 python tools/run_multi_organ_service.py \
  --host Qwen2.5-0.5B-Instruct --bus-layer 18 \
  --skills hf_public_agnews_instruct hf_public_trec_instruct \
           hf_public_dbpedia_instruct \
  --train-steps 100 --max-train-items 128 \
  --eval-split confirmation --max-eval-items 32 \
  --neutral-chats 120 --mixed-prompts 120 \
  --output artifacts/todo9/t9_2_library_qwen

run_step t9_2_library_smollm2 600 python tools/run_multi_organ_service.py \
  --host SmolLM2-135M-Instruct --bus-layer 28 \
  --skills hf_public_agnews_instruct hf_public_trec_instruct \
  --train-steps 100 --max-train-items 128 \
  --eval-split confirmation --max-eval-items 32 \
  --neutral-chats 120 --mixed-prompts 120 \
  --output artifacts/todo9/t9_2_library_smollm2

run_step t9_2_truth_attacks 300 python tools/run_truth_attacks.py \
  --output artifacts/todo9/t9_2_truth_attacks \
  --manifest artifacts/todo9/t9_2_library_qwen/manifests/agnews.json \
  --host SmolLM2-135M-Instruct --bus-layer 28

run_step t9_3_frontier 900 python tools/run_frontier.py \
  --grid-mode full --labels 2 16 --ranks 1 2 8 \
  --hosts SmolLM2-135M-Instruct Qwen2.5-0.5B-Instruct \
  --train-steps 100 --max-eval-items 32 \
  --output artifacts/todo9/t9_3_frontier

run_step t9_3_portability_same_family 600 python tools/run_portability_v9.py \
  --source SmolLM2-135M-Instruct --target SmolLM2-360M \
  --source-bus 28 --target-bus 30 \
  --train-steps 100 --max-eval-items 32 --calibration-items 16 \
  --output artifacts/todo9/t9_3_portability_same_family

run_step t9_3_portability_cross_family 600 python tools/run_portability_v9.py \
  --source SmolLM2-135M-Instruct --target Qwen2.5-0.5B-Instruct \
  --source-bus 28 --target-bus 18 \
  --train-steps 100 --max-eval-items 32 --calibration-items 16 \
  --output artifacts/todo9/t9_3_portability_cross_family

run_step t9_3_minimal_confirmation 600 python tools/run_experiment.py \
  --model-id SmolLM2-135M-Instruct --bus-layer 28 \
  --skill-id hf_public_agnews_instruct --trainer ce_e2e \
  --max-train-items 2 --rank 2 --train-steps 300 --lr 0.02 \
  --inference-delta-scale 10 --max-new 2 --b-init fixed \
  --use-chat-template --parse-completion-only \
  --conditions full --purpose confirmation \
  --effect-floor 0.10 --mcnemar-alpha 0.01 \
  --prereg-path artifacts/todo9/preregistration.md \
  --eval-split confirmation --max-eval-items 128 --seed 0 \
  --device auto --output artifacts/todo9/t9_3_minimal_confirmation

echo "BREADTH CAMPAIGN DONE $(date -u +%FT%TZ)" | tee -a "$STATUS"
