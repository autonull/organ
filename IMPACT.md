# OrganForge v8 — Impact

**Headline:** A rank-8 zero-init socket (9,216–14,336 trainable params, 0.0029–0.0069%
of a frozen host) trained by end-to-end answer CE through frozen upper layers
induces a real, reusable public-benchmark capability with bit-identical revert.

## Shipped capability — AG News full official test (7,344 disjoint items)
| Host (bus) | Base → Organ | Lift over max(base, sham) | Exact McNemar p | Prompt-only | Matched-LoRA r=8 | Base-right | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| SmolLM2-135M-Instruct (28) | 24.21% → **50.71%** | +25.64 pp | 0.0 | 24.81% | 46.06% | 75.03% | **PASS 3/3** |
| Qwen2.5-0.5B-Instruct (18) | 58.47% → **85.59%** | +27.12 pp | 0.0 | 36.97% | 0.83% (collapsed) | 94.90% | **PASS 3/3** |
| Qwen2.5-1.5B-Instruct (21) | 79.69% → 89.84% (confirmation) | +10.15 pp | 0.00235 | — | — | — | **PASS** |
| Qwen2.5-1.5B-Instruct (21) | 82.56% → 88.71% (full_test, 7,344) | +6.16 pp over base (+69.39 pp over sham) | 0.0 | — | — | 95.81% | HOLD (below 0.10 floor; p=0.0) |

**Simultaneous two-organ composition (previously gated non-goal, now PASS):**
Qwen2.5-0.5B with AG News (rank 8) + TREC (rank 16, dev-selected) mounted
together via Law18Gate + `InterferencePanel`: AG News 44.53% → **88.28%**,
TREC 17.19% → **89.84%**, 0 false fires on other-task dev and 100 neutral
chats, 0 route steal, at-most-one-slot, bit-identical revert, offline-verified
(`artifacts/todo8/t3_multitask/multi_organ_qwen_confirm/workspace/db.sqlite`).

Sham collapses (`≤ base + 0.05`), `null == base`, `base_mut_zero`,
`gradient_isolation`, `zero_init_noop`, `injection_count` pass on every run.
Receipts: `artifacts/todo8/t1_full_{smollm2,qwen}/seed{0,1,2}/run.db` and
`artifacts/todo8/t6_portability/host_compare_host_Qwen2p5p1p5p_Instruct/run.db`.

## Capability hardening
- **Dev-selected error-probe gate** closes SmolLM2 base-right degradation to
  92.86% (confirmation) / 97.44% (fresh OOD) while preserving +21.87 / +14.84 pp
  (`t1_gated_smollm2/`); Qwen gated base-right 98.25% / 100.0% (`t1_gated_qwen/`).
- **Zero-shot transfer (no target-task training):** AG News-trained socket on
  TREC `full_test` (113): 0.00% → **21.24%**, p=0.0 (`bet_b_confirm/trec_full/`).
- **Multi-task:** SST-2 full labeled validation (872): 50.00% → **61.35%** with
  dev probe, p=0.0 (`t3_multitask/sst2_fullval_gated/`); TREC 0.78% → 63.28%;
  DBpedia 4.69% → 37.50%.
- **Shipped service path:** `tools/run_service_impact.py` matches runner accuracy
  to **0.00 pp** on both hosts, with bit-identical revert and offline-verified
  workspace DBs (`artifacts/todo8/impact_bundle/`).

## Honest boundaries
- **Multi-token generative steering:** named mechanism wall
  (`artifacts/todo8/t4_bold.md`): prefill-only single-position steering changes
  surface format across 32 generated tokens but does not induce reliable
  multi-token algorithmic reasoning (BBH certified derivations 65.62% → 43.75%;
  GSM8K dev 1.56% → 3.12%, p=0.6875).
- **Simultaneous multi-organ composition:** admitted on Qwen2.5-0.5B for
  AG News + TREC (own-task recall 0.90625 ≥ 0.90); still rejected on
  SmolLM2 AG News + SST-2 (own-task recall 0.594 < 0.90). Composition is gated
  by the measured `InterferencePanel`, not by construction.
- **Negative/asymmetric zero-shot transfer:** AG News → SST-2 −14.11 pp;
  TREC → AG News HOLD (p=0.4807).
- **Algorithmic tasks:** socket steering HOLD on BBH boolean and GSM8K
  single-token; certified exact-core fallback solves 58/58 and 55/64 respectively
  (`artifacts/todo8/t5_exact_core.md`), with BaseMut=0 intact.
- **Matched-LoRA** collapsed on Qwen at lr 0.002 and trailed the socket on
  SmolLM2 by 4.65 pp at 100× more trainable params; no full-test tuning.

## Reproduce and verify offline
```bash
python tools/run_service_impact.py --host SmolLM2-135M-Instruct \
  --skill-id hf_public_agnews_instruct --trainer ce_e2e --bus-layer 28 \
  --eval-split full_test --max-eval-items 512 --b-init fixed --device auto \
  --output artifacts/todo8/impact_bundle/run_smollm2
organforge prove --json
python tools/verify_artifacts.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q
python -m organforge.experiments.defect_check
organforge verify artifacts/todo8/impact_bundle/workspace_smollm2.db
organforge verify artifacts/todo8/impact_bundle/workspace_qwen2.5.db
```
Full ledger: `RESULTS.md`. Pre-registrations: `artifacts/todo8/*preregistration.md`.
