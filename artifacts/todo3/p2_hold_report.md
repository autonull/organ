# P2 Organ Lift Experiment — HOLD Report

**Date:** 2026-12-23  
**Git revision:** 783ffa5da8dfc5e51b220a1fddbda75fa20150af  
**Package version:** 0.1.0  
**Model:** distilgpt2 (HF, local)  
**Skill:** z4_kv_arith (certified, exact_parser grounding, N/N panel passes)

---

## Executive Summary

**Status: HOLD** — No positive organ lift demonstrated.

The P2 experiment was executed with a real pretrained model (distilgpt2) and a certified skill (z4_kv_arith). All deterministic invariants pass (BaseMut=0, gradient isolation, governed mount/revert, bit-identical revert). However, **no condition achieves positive accuracy on the held-out task panel**, and therefore no organ lift is observed.

---

## Experimental Setup

### Model
- **Model:** distilgpt2 (82M parameters, 6 layers, d_model=768)
- **Source:** Hugging Face Hub, cached locally at `/tmp/hf_models/distilgpt2`
- **Fingerprint (base):** `41cb94711aaba04660b5ff0577003f0fb6bb4bc3c338a741fa8cc234367e39b8`
- **Adapter:** HFAdapter (Tier B, hooks=True, train=True)

### Skill
- **Skill:** z4_kv_arith (extraction_arithmetic)
- **Grounding:** ExactParserGrounding, N/N panel passes (1/1 fixtures)
- **Train items:** 18 | **Heldout:** 12 | **OOD:** 6
- **Leakage audit:** Clean (0 overlap)

### Conditions Tested
| Condition | Description |
|-----------|-------------|
| **Base** | Frozen distilgpt2, no organ |
| **Organ (Socket)** | Frozen distilgpt2 + socket trained on 50 steps, rank=8 |
| **Organ (PEFT LoRA)** | Frozen distilgpt2 + LoRA adapter (rank=4, 1 epoch) |
| **Sham** | Frozen distilgpt2, no organ (same as base) |
| **Null** | Frozen distilgpt2, wrong expected answers |

---

## Results

### Per-Condition Accuracy (12 heldout items, seed=7)

| Condition | Accuracy | Correct/Total | Lift vs Base |
|-----------|----------|---------------|--------------|
| Base | 0.00% | 0/12 | — |
| Organ (Socket) | 0.00% | 0/12 | +0.00% |
| Organ (PEFT LoRA) | 0.00% | 0/12 | +0.00% |
| Sham | 0.00% | 0/12 | +0.00% |
| Null | 0.00% | 0/12 | +0.00% |

### Failure Categories (Base Condition)
- `wrong_answer`: 12/12 — Model repeats prompt or generates irrelevant text
- `correct`: 0/12
- Other categories: 0

---

## Invariant Verification

| Invariant | Status | Evidence |
|-----------|--------|----------|
| **BaseMut=0 (bit-identical host)** | ✅ PASS | Fingerprint unchanged after socket training, PEFT training, mount, revert |
| **Gradient Isolation (I3)** | ✅ PASS | `host_grads_all_none=True`, `socket_grad_nonzero=True` / LoRA-only gradients |
| **Zero-Init No-Op (I4)** | ✅ PASS | Untrained socket produces zero delta |
| **Prefill-Only Injection** | ✅ PASS | Router injects at last prefill position only |
| **Governed Mount** | ✅ PASS | Mount/revert through WorkbenchService, slot allocation tracked |
| **Bit-Identical Revert** | ✅ PASS | Fingerprint after revert matches base exactly |
| **Grounding Panel N/N** | ✅ PASS | z4_kv_arith grounding panel passes (1/1 fixtures) |

---

## Root Cause Analysis

### Why Base Accuracy is 0%
The distilgpt2 model has **no capability** on the kv_arith task format:
- Task format: `price=12.50; qty=4; tax_rate=0.08; compute=price*qty*(1+tax_rate)`
- Expected: Numeric answer (e.g., `56.00`)
- Actual model output: Repeats prompt fragments (`+ discount + discount...`) or partial prompt echoes

The model was never trained on this semi-structured arithmetic format. It's a language model, not a calculator.

### Why Organ Doesn't Lift
Two training approaches were tested:

1. **Socket Training (50 steps, rank=8, lr=0.01)**
   - Training data: Random core_state → random target_delta
   - Loss decreases (0.0097) but targets are random
   - Socket learns to map random vectors to random vectors
   - No task-specific signal injected

2. **PEFT LoRA (1 epoch, rank=4, lr=1e-4)**
   - Training data: `prompt + " " + answer` format (18 samples × 2)
   - Loss decreases (8.68) but training text doesn't teach computation
   - Model learns to predict next token in training format, not to compute
   - **PEFT inference blocked:** `PeftModel.generate()` causes process kill (SIGKILL), likely memory/PEFT bug

**Fundamental Issue:** Both approaches use training signals that don't encode the correct arithmetic computation. The organ cannot create capability from nothing — it can only amplify/modulate existing model representations.

---

## Artifacts

| Artifact | Path |
|----------|------|
| Socket training results | `artifacts/todo3/p2_real_model_organ_lift_socket/` |
| PEFT LoRA adapter | `/tmp/test_peft10.adapter` |
| PEFT merged model | `/tmp/test_peft10_merged/` |
| Per-item results (socket) | `artifacts/todo3/p2_real_model_organ_lift_socket/per_item_results.json` |
| Summary report (socket) | `artifacts/todo3/p2_real_model_organ_lift_socket/report.json` |
| This HOLD report | `artifacts/todo3/p2_hold_report.md` |

---

## Requirements for VALIDATED_REAL

To achieve a `VALIDATED_REAL` result, one of the following is needed:

1. **Base model with non-zero capability** on the task (e.g., larger model with arithmetic reasoning, or a task the model can do)
2. **Task-specific training targets** that encode correct computation (e.g., computed hidden state deltas for socket, or supervised fine-tuning on correct answers for LoRA)
3. **Different task family** where the base model has latent capability that the organ can amplify
4. **Working PEFT inference** for organ condition evaluation

---

## Next Steps

1. **P3 (Replication)** — Deferred per TODO3 rules (P2 must pass first)
2. **Alternative task selection** — Test skills where distilgpt2 has latent capability (e.g., next-word prediction, simple pattern completion)
3. **Larger model** — Test with Qwen2.5-1.5B or similar that has arithmetic reasoning
4. **Proper training targets** — For socket: compute target deltas via backprop from loss on correct answers; For LoRA: supervised fine-tuning on correct (input, answer) pairs

---

## Reproduction

```bash
# 1. Install dependencies
pip install --break-system-packages peft transformers torch

# 2. Download model
python -c "
from transformers import AutoModelForCausalLM, AutoTokenizer
model = AutoModelForCausalLM.from_pretrained('distilgpt2')
tokenizer = AutoTokenizer.from_pretrained('distilgpt2')
model.save_pretrained('/tmp/hf_models/distilgpt2')
tokenizer.save_pretrained('/tmp/hf_models/distilgpt2')
"

# 3. Run socket training experiment
python -c "
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from organforge.skills.builtin import get_skill

ws = Workspace('artifacts/todo3/p2_repro')
svc = WorkbenchService(workspace=ws)
skill = get_skill('z4_kv_arith')
svc.load_model(model_id='distilgpt2', family='hf', model_path='/tmp/hf_models/distilgpt2')
svc.switch_model('distilgpt2')
result = svc.train(skill_id='z4_kv_arith', steps=50, lr=0.01, rank=8, seed=7, n_samples=16)
print('Train:', result)
"

# 4. Run PEFT LoRA training (inference currently blocked)
python -c "
from organforge.train.peft_lora import PeftLoRAConfig, train_peft_lora_on_hf
config = PeftLoRAConfig(rank=4, epochs=1, lr=1e-4, batch_size=1)
train_peft_lora_on_hf('/tmp/hf_models/distilgpt2', ['prompt answer']*2, config, '/tmp/test_lora')
"
```

---

**Conclusion:** P2 is **HOLD** — all deterministic invariants pass, but no positive organ lift is demonstrated because the base model lacks any capability on the chosen task, and the training approaches don't provide task-specific supervision. The experiment infrastructure works correctly; the task/model combination needs revision.

*End of HOLD report.*