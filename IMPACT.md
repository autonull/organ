# OrganForge v9 — Impact
## Capability Programs: control and computation stay separated

**v9 framing.** A `CapabilityProgram` binds a frozen host, a zero-init injected
controller (≤0.01% of host), an admission gate, an exact computation core, and
sealed receipts (`organforge/capability/program.py`,
`organforge capability train|mount|route|execute|revert|verify|list`).
Every gain has a `run.db` or workspace `db.sqlite`, BaseMut=0, and bit-identical
revert. Power-conscious breadth-first runs; no threshold loosening.

| v9 result | Number | Sealed evidence |
|---|---|---|
| Oracle curriculum (dual independent oracles, leakage 0) | 2,352 certified items, 1,200 OOD-depth held-out | `artifacts/todo9/t9_1_curriculum/manifest.json` |
| Exact-core ceiling on official BBH boolean test | 250/250 = 100% certified | `artifacts/todo9/t9_1_exact_core_public/run.db` |
| Exact-core ceiling on official GSM8K full test | 1,319 → 91.36% certified (112 rejected, no loosening) | `artifacts/todo9/t9_1_exact_core_public/run.db` |
| Certified hybrid on OOD-depth ledger / kv-arith | 1.000 certified accuracy at 0.000 verified coverage (exact-core fallback); controller-only 0.000 | `artifacts/todo9/t9_1_hybrid/{z8_ledger,z4_kv_arith}/run.db` |
| Certified hybrid on OOD-depth boolean | OOD controller **31.25%** vs base 0.00% (+31.25 pp); hybrid 1.000 certified accuracy at 0.156 verified coverage; dev controller 0.500, 1/8 certified rollouts | `artifacts/todo9/t9_1_hybrid_bool/ast_boolean/run.db` |
| Truth attacks (receipt/manifest tamper, slot-steering, evasion, shift revert) | PASS; 4/4 receipt tamper variants detected, 0 invariant breaches | `artifacts/todo9/t9_2_truth_attacks/run.db` |
| Bounded N-organ library (`InterferencePanel` floor enforced) | Qwen0.5B 1/3, SmolLM2 1/2 admitted; exact failing criteria published; 0 false fires on 120 neutral + 120 mixed prompts; BaseMut=0, bit-identical revert | `artifacts/todo9/t9_2_library_{qwen,smollm2}/workspace/db.sqlite` |
| Dev-only frontier (12 cells, 100-step budget) | best lift +0.0625 (HOLD), fit R²=0.5035 | `artifacts/todo9/t9_3_frontier/report.json` |
| Minimal recipe confirmation (2 labels, rank 2, 128 items) | 21.88% → 31.25% (+9.38 pp, HOLD below 0.10 floor) | `artifacts/todo9/t9_3_minimal_confirmation/run.db` |
| Cross-host zero-shot controller transfer (same and cross family) | HOLD, lift 0.0000; source lift 0.0000 at 100-step budget, width mismatch 576→960/896, projection residual 1.0 | `artifacts/todo9/t9_3_portability_{same,cross}_family/run.db` |

**The central v9 finding:** a 9,216-param rank-8 socket (0.00685% of
SmolLM2-135M-Instruct) learns compact derivation *format* (CE loss 0.111–0.774)
but produced **0 certified rollouts in 72 samples** on arithmetic and **1 in 8**
on boolean. Unseen-depth boolean control did show a real signal
(0.000 → 0.3125 OOD, 1/8 certified rollouts), while arithmetic stayed at zero.
The controller cannot compute unseen-depth arithmetic on a frozen host;
delegating computation to verified exact cores delivers oracle-level accuracy
with BaseMut=0. Control and computation must stay separated.

**Honest boundaries:** the ≥4-organ library target and ≥+10 pp minimal
full-test target are HOLD under the power-conscious budget; panel rejections
and the verifier's GSM8K coverage limit are published with exact criteria.
TODO8's public-benchmark headline below is retained unchanged.

---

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
