# OrganForge Results Ledger

Plan: `TODO7.md` (v7). One row per sealed verdict. Every row has a bundle path and a
working offline verify command (`organforge verify <bundle>`).

| Track | Task | Host | Base→Organ | Lift | p (McNemar) | Verdict | Bundle | Verify |
|---|---|---|---|---|---|---|---|---|
| TODO5/R1 | Semantic skill (32 unseen words, OOD) | SmolLM2-135M-Instruct | 21.9%→68.8% (mean) | +46.9 pp | 0.00235 / 1.5e-5 / 6.1e-5 (seeds 0/1/2) | PASS | `artifacts/todo4/f6_semantic_ood_seed0/run.db` (and seed1/2) | `organforge verify artifacts/todo4/f6_semantic_ood_seed0/run.db` |
| TODO6/R4 | 8-skill library (16 items/task) | SmolLM2-135M-Instruct | 14.06%→49.22% | +35.16 pp | per-task 0.00391–1.0; Task 8 0.00391 | PASS | `artifacts/todo6/skill_library_8_v3/run.db` | `organforge verify artifacts/todo6/skill_library_8_v3/run.db` |
| TODO6/R1 | Candidate A v7 error-probe gate (fresh3 OOD, seed 0) | Qwen2.5-0.5B-Instruct | 51.56%→75.00% | +23.44 pp | 6.1e-5 | PASS (controls pending R1) | `artifacts/todo6/candidate_a_v7_ood_seed0/run.db` | `organforge verify artifacts/todo6/candidate_a_v7_ood_seed0/run.db` |
| TODO6/R1 | Candidate A v7 error-probe gate (fresh3 OOD, seed 1) | Qwen2.5-0.5B-Instruct | 51.56%→75.00% | +23.44 pp | 0.000275 | PASS (controls pending R1) | `artifacts/todo6/candidate_a_v7_ood_seed1/run.db` | `organforge verify artifacts/todo6/candidate_a_v7_ood_seed1/run.db` |
| TODO6/R1 | Candidate A v7 error-probe gate (fresh3 OOD, seed 2) | Qwen2.5-0.5B-Instruct | 51.56%→75.00% | +23.44 pp | 0.000275 | PASS (controls pending R1) | `artifacts/todo6/candidate_a_v7_ood_seed2/run.db` | `organforge verify artifacts/todo6/candidate_a_v7_ood_seed2/run.db` |
| TODO6/R2 | Candidate B v2 word-length parity (fresh OOD, 64 items) | SmolLM2-135M-Instruct | 9.38%→48.44–59.38% | +39.1–50.0 pp | 0.0 (all seeds) | PASS | `artifacts/todo6/candidate_b_v2_ood_seed0/run.db` (and seed1/2) | `organforge verify artifacts/todo6/candidate_b_v2_ood_seed0/run.db` |
| TODO7/R1 | Candidate A v7 gate controls (fresh3 OOD, 3 seeds) | Qwen2.5-0.5B-Instruct | 51.56%→75.00% (sham/null 51.56%) | +23.44 pp | 6.1e-5 / 0.000275 / 0.000275 | PASS (promoted) | `artifacts/todo7/r1_controls_seed0/run.db` (and seed1/2) | `organforge verify artifacts/todo7/r1_controls_seed0/run.db` |
| TODO7/R1 | Prompt-only few-shot secondary (fresh3 OOD, 3 seeds) | Qwen2.5-0.5B-Instruct | 68.75% base (organ 75.00%) | organ +6.25 pp vs prompt-only | — | Secondary | `artifacts/todo7/r1_promptonly_seed0/run.db` | `organforge verify artifacts/todo7/r1_promptonly_seed0/run.db` |
| TODO7/R1 | Gated service mount/route/revert demo | Qwen2.5-0.5B-Instruct | 51.56%→75.00% | +23.44 pp | 6.1e-5 | PASS | `artifacts/todo7/r1_gated_service_demo/workspace/db.sqlite` | `organforge verify artifacts/todo7/r1_gated_service_demo/workspace/db.sqlite` |
| TODO7/R3 | Cross-family semantic gate (fresh4 OOD, seed 0) | SmolLM2-135M-Instruct | 20.31%→31.25% (sham/null 20.31%) | +10.94 pp | 0.0654 | HOLD | `artifacts/todo7/r3_confirm_seed0/run.db` | `organforge verify artifacts/todo7/r3_confirm_seed0/run.db` |
| TODO7/R3 | Cross-family semantic gate (fresh4 OOD, seed 1) | SmolLM2-135M-Instruct | 20.31%→26.56% (sham 18.75%) | +6.25 pp | 0.3438 | HOLD | `artifacts/todo7/r3_confirm_seed1/run.db` | `organforge verify artifacts/todo7/r3_confirm_seed1/run.db` |
| TODO7/R3 | Cross-family semantic gate (fresh4 OOD, seed 2) | SmolLM2-135M-Instruct | 20.31%→28.13% (sham 26.56%) | +7.81 pp | 0.3833 | HOLD | `artifacts/todo7/r3_confirm_seed2/run.db` | `organforge verify artifacts/todo7/r3_confirm_seed2/run.db` |
| TODO7/R4 | 16-skill library (16 items/task) | SmolLM2-135M-Instruct | 16.41%→48.44% | +32.03 pp | per-task 0.00391–1.0 (see report) | PASS | `artifacts/todo7/r4_skill_library_16/run.db` | `organforge verify artifacts/todo7/r4_skill_library_16/run.db` |
| TODO7/R4 | Length extrapolation L≤4→L8/L16 parity (seed 0) | SmolLM2-135M-Instruct | 1.56%→49.22% (sham/null 1.56%) | +47.66 pp | 0.0 | PASS (gate; format/prior boundary) | `artifacts/todo7/r4_ext_confirm_seed0/run.db` | `organforge verify artifacts/todo7/r4_ext_confirm_seed0/run.db` |
| TODO7/R4 | Length extrapolation L≤4→L8/L16 parity (seed 1) | SmolLM2-135M-Instruct | 1.56%→46.88% (sham 2.34%) | +45.31 pp | 0.0 | PASS (gate; format/prior boundary) | `artifacts/todo7/r4_ext_confirm_seed1/run.db` | `organforge verify artifacts/todo7/r4_ext_confirm_seed1/run.db` |
| TODO7/R4 | Length extrapolation L≤4→L8/L16 parity (seed 2) | SmolLM2-135M-Instruct | 1.56%→50.00% (sham 4.69%) | +48.44 pp | 0.0 | PASS (gate; format/prior boundary) | `artifacts/todo7/r4_ext_confirm_seed2/run.db` | `organforge verify artifacts/todo7/r4_ext_confirm_seed2/run.db` |
| TODO6/R1 | Service mount/router/revert demo | SmolLM2-135M-Instruct | 25.0%→50.0% | +25.0 pp | 0.5 / 1.0 per task (n=4) | PASS (smoke) | `artifacts/todo6/service_demo/workspace/db.sqlite` | `organforge verify artifacts/todo6/service_demo/workspace/db.sqlite` |
| TODO7/R2 | SST-2 public smoke (8 dev, 1 seed) | SmolLM2-135M-Instruct | 75.0%→62.5% | −12.5 pp | 1.0 | HOLD (smoke) | `artifacts/todo7/smoke_sst2/run.db` | `organforge verify artifacts/todo7/smoke_sst2/run.db` |
| TODO7/R2 | AG News public smoke (8 dev, 1 seed) | SmolLM2-135M-Instruct | 37.5%→37.5% | 0.0 pp | 1.0 | HOLD (smoke) | `artifacts/todo7/smoke_agnews/run.db` | `organforge verify artifacts/todo7/smoke_agnews/run.db` |
| TODO7/R2 | BBH boolean_expressions smoke (8 dev, 1 seed) | SmolLM2-135M-Instruct | 87.5%→62.5% | −25.0 pp | 0.5 | HOLD (smoke) | `artifacts/todo7/smoke_bbh/run.db` | `organforge verify artifacts/todo7/smoke_bbh/run.db` |
| TODO7/R2 | GSM8K single-token smoke (8 dev, 1 seed) | Qwen2.5-0.5B-Instruct | 0.0%→0.0% | 0.0 pp | 1.0 | HOLD (smoke) | `artifacts/todo7/smoke_gsm8k/run.db` | `organforge verify artifacts/todo7/smoke_gsm8k/run.db` |

R0 baseline receipt: `artifacts/todo7/r0_baseline.md`. Host configs locked:
Qwen2.5-0.5B-Instruct 24 layers, d=896 (bus layer 18); SmolLM2-135M-Instruct 30 layers,
d=576 (bus layer 28).
