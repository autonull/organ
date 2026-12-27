# TODO12.md — OrganForge v12: Adaptive Certified Capability for Small Models

**Plan revision:** v12.2 (ambitious, conditioned, consolidated; continues TODO11 sealed state)
**Prepared:** 2026-12-27
**Status:** **DRAFT / PLANNED** — no v12 probe is pre-registered or executed.
Each probe must add its own pre-registration, artifact ID, expected-verdict row,
and sealed evidence before any claim.
**Continues:** `README.md`, `TODO1.md`–`TODO11.md`
**Sealed baseline:** TODO11 close (`7b652bd`, TODO10 reconciliation `9971791`,
draft `1d2cb5f`, revised `8697ee5`) — 7 TODO11 probes (`t9_38`–`t9_44`) PASS,
292 sealed artifacts, 707 passing tests (89 skipped), TODO9/TODO10/TODO11 gates
PASS, `organforge prove` PASS, and offline verification PASS.
**Scope:** `organforge/` + `tools/`. Primary target remains modest hardware
(≤1.5B cached hosts, RTX 3080 10 GB, CPU fallback), expanded to a measured host
matrix where evidence exists. **No unreverted host mutation; no history reinit;
no prose-only claims; no threshold loosening on sealed runs. Energy budget
≤15 min GPU per probe unless a narrower probe budget is stated.**
**Authority:** `TODO11.md` remains the sealed ledger through `t9_44`. TODO12
reserves **`t9_45+`**. Never reuse sealed `t9_14`–`t9_44`. No sealed verdict
from TODO1–TODO11 is re-litigated or changed.

---

## 0. North star and v12 target result

**North star:** make a small language model on modest hardware behave like a
**portable, verifiable cognitive coprocessor** — not by pretending the model is
larger, but by giving it certified computation, safe self-extension, promoted
composition, calibrated restraint, durable memory, reversible adaptation, and
bounded agency across tools and models. The target is maximum useful capability
per parameter, per watt, and per dollar, with evidence that transfers across
hosts.

**Central v12 result:** one manifest/runtime and one digest-bound promotion
contract let a small model:
1. admit verifier-checked extensions without self-admission,
2. prove usefulness on broader public tool/agent panels with exact and
   statistical evidence kept separate,
3. promote multi-skill composition and calibrated abstention only when controls
   prove lift,
4. remember and retrieve over longer horizons with auditable provenance,
5. optionally adapt host behavior reversibly where controls justify it,
6. act and ground in wider environments within policy, budget, and undo bounds,
7. reproduce the whole result offline on modest hardware with one command.

| Metric class | Required gate / reporting |
|---|---|
| Admission / promotion governance | Human preregistration or precommitted policy; independent oracle/control matrix; differential/dual/fuzz or statistical gates; digest-bound `candidate → promoted/rejected/revoked` ledger; proposals never self-admit; tamper/replay rejected |
| Exact certified capability | 1.000 accuracy on covered exact items; 0 wrong certified; derivation replay + dual agreement; accepted extension replayable and digest-bound; publish coverage/abstention |
| Statistical skill / composition | `organ − max(base, sham) ≥ effect_floor`, exact McNemar `p < alpha`, `net_corrected > 0`, `null == base`, `sham ≤ base + 0.05`; base-right preservation; false-fire/route-steal separate; statistical outputs never certified |
| External public panel | Offline-frozen BFCL/τ-bench-style and multi-domain held-out panels with split hashes; controls where applicable; report exact-certified and statistical success separately; HOLD allowed with exact metric/boundary |
| Portability / adaptation | One program/manifest verified across a measured host matrix; optional host adaptation is opt-in, bounded, digest-recorded, and bit-identically revertible; exact cores unchanged |
| Horizon memory / retrieval | 0 trusted memory writes without verified bound receipt; poisoning/replay/rollback/expiry/revocation rejected; trace roots verify offline; bounded resources; retrieval never certifies |
| Bounded agency / wild grounding | Staged autonomy levels with policy, budget, undo/kill switch, receipt-bound actions; wild-grounding floor fixed before run; 0 wrong certified; no certified output from wild extraction without exact verifier acceptance |
| Modest-hardware cost / reproducibility | Wall time, trainable params and % host, tokens, latency/cache impact, energy (`joules=null` unless measured); CPU/GPU split; reproduce bundle + one-command demo |

The README §20 non-claims remain binding: no consciousness, AGI,
general-intelligence, unrestricted-skill, fabricated-energy, or unsealed claim.

---

## 1. Assumption audit: what stays hard, what gets conditioned

The previous v11/v12 discipline made results trustworthy. v12 keeps the
soundness core hard and relaxes **defaults** only when a probe supplies
evidence, bounds, and reversal. No relaxation is claimed before sealing.

| Current assumption | v12 conditioned relaxation | Guardrails that remain hard | Probe |
|---|---|---|---|
| Host weights are permanently frozen (`BaseMut=0`) | Opt-in **reversible host adaptation** for statistical skills only: zero-init adapters/LoRA or equivalent, bounded parameter/energy budget, recorded weight-diff digest | Exact cores/certification never depend on adapted weights; bit-identical revert proof; host grads `None` before/after; unadapted baseline preserved; 0 wrong certified; legacy manifests unchanged | T9_49 |
| At most one skill/core/pipeline active per request | **Promoted multi-arm composition** (arbitration, pipelines, parallel fan-out/merge) with receipt-bound decisions and deterministic fallback | Promotion only after controls/effect/McNemar; 0 wrong certified; route-steal/false-fire separate; failed promotion keeps one-active default | T9_47 |
| Human preregistration per core is a manual bottleneck | **Programmatic promotion for precommitted low-risk candidate classes** under verifier authority; candidate generation may be automated, admission cannot be self-granted | New exact cores still require human preregistration + independent oracle + dual/differential/fuzz; digest-bound policy, revocation, audit trail; tamper/replay rejected | T9_45 |
| Execution is always local/offline | **Online acquisition/anchoring permitted at run time**, with frozen snapshots/digests so verification stays offline-authoritative | No network or DB required for `organforge verify`; fail-closed on missing snapshot; split/data/license hashes recorded | T9_46, T9_48 |
| No arbitrary code execution; only bounded DSL | **Capability-scoped sandboxed code/tool execution** with typed inputs, resource/filesystem/network caps, deterministic replay for certified subset; non-deterministic outputs remain uncertified | Sandbox isolation, static+dynamic checks, kill switch/revocation, receipts bind inputs/scope; exact certification only for replayable deterministic subset | T9_50 |
| GUIDED is the only autonomy default | **Staged autonomy** L0 suggest → L1 approve → L2 bounded auto → L3 supervised, each opt-in and policy-scoped | 0 unauthorized side effects; expiry/revocation/idempotency; undo/kill switch; action gateway receipts; user-visible budget | T9_50 |
| Cached hosts ≤1.5B / RTX 3080 | **Measured host matrix** across 135M–7B, CPU/GPU/quantized/edge classes where available; portable manifest and host fingerprint | Report per-host controls and cost envelope separately; no claim outside measured matrix; energy `null` unless measured | T9_49, T9_51 |
| One request/single process serving | **Concurrent/batched serving** with isolation, cache verification, and proof preservation | Race/tamper/isolation tests; stale/tampered cache rejected; offline verify unchanged; per-request receipts deterministic | T9_51 |
| Evaluation focused on selected panels | **Multi-domain held-out transfer suite + ablations** over public tool/agent, exact, statistical, memory, and adaptation surfaces | Frozen splits, preregistered hypotheses, no benchmark tuning, publish negative results/HOLD, separated evidence classes | T9_46, T9_51 |
| Static manifests/registries | **Versioned promotion/migration/revocation lineage** for programs, skills, specs, and anchors | Legacy v9/v10/v11 manifests/receipts unchanged or migration-tested; rollback/revocation replayable | T9_45, T9_48 |

**Never relaxed:** 0 wrong certified exact answers; replay-verified derivation;
dual disagreement/error abstains; evidence-class separation; offline
verification authority; tamper/replay/swap/revocation rejection; dev-only
calibration; no threshold loosening on sealed runs; honest HOLD/non-claims.

---

## 2. Reconsolidation and prioritization decisions

v12 consolidates related work so one contract and harness unlock several
capabilities without duplicating loops.

| Previous item | Consolidated v12 probe |
|---|---|
| Declarative admission + promotion lifecycle | **T9_45** `t9_45_verifier_authority_admission` — reusable promotion/admission contract + `gsm8k_arith` verifier candidate |
| Public BFCL/τ-bench panel + learned abstention | **T9_46** `t9_46_public_panel_abstention` — offline multi-domain panel + calibrated restraint |
| Composition promotion | **T9_47** `t9_47_composition_promotion` — reuses promotion contract and panel/control harness |
| Horizon memory/retrieval | **T9_48** `t9_48_horizon_memory_retrieval` — reuses actions/memory, anchors, DAG, receipts |
| Reversible host adaptation + cross-host portability | **T9_49** `t9_49_reversible_adaptation_portability` — conditioned relaxation of permanent freeze and fixed host assumptions |
| Wild grounding + bounded autonomy/sandboxed execution | **T9_50** `t9_50_bounded_agency_grounding` — perceive and act under explicit floor, policy, budget, undo/revocation |
| Final integration/cost/demo | **T9_51** `t9_51_v12_close` — multi-domain scorecard, concurrency/cost envelope, reproduce bundle, `run_v12_demo.py` |

**Priority order:** T9_45 (contract unlock, CPU-fast) → T9_46 (external
validity) → T9_47/T9_49 (high-leverage promotion + portability; may share
harness work after T9_45/T9_46) → T9_48 → T9_50 → T9_51 close. T9_51 requires
all prior probes PASS or explicit HOLD; HOLD never upgrades to PASS.

**Shared components (no duplicated loops):**
- One promotion/admission path: new `capability/promotion.py` + existing
  `grounding/self_extension.py`; same ledger shape for specs, composition,
  abstention, adapters, and policy classes.
- One certifier/runtime path: `grounding/cpr.py` + `capability/runtime.py`.
- One scoreboard/control/transfer harness: extend existing
  `tools/run_hybrid_program_scoreboard.py`, `tools/t11_data.py`, split hashing,
  and TODO8 public skills.
- One trust/action/memory/adaptation stack: `evidence/*`,
  `capability/signing.py`, `capability/anchors.py`, `capability/actions.py`,
  `capability/cache.py`.
- One gate/report/demo layer: `tools/verify_todo12.py` calls TODO9/TODO10/TODO11
  gates; `tools/make_t12_reports.py` and `tools/run_v12_demo.py` reuse existing
  helpers and reproduce bundles.

---

## 3. Progress and remaining-work map

**Current v12 progress:** drafting only. No wave is implemented or sealed.

| Wave / probe | Status | Sealed evidence | Intended result |
|---|---|---|---|
| W20 `t9_45_verifier_authority_admission` | PLANNED | — | Digest-bound promotion/admission contract; `gsm8k_arith` declarative verifier candidate admitted only through oracle/differential/dual/fuzz/prereg gates |
| W21 `t9_46_public_panel_abstention` | PLANNED | — | Offline BFCL/τ-bench-style + multi-domain transfer panel and learned abstention/error-probe promotion with separated evidence |
| W22 `t9_47_composition_promotion` | PLANNED | — | Dedicated simultaneous multi-skill composition promotion with control matrix and deterministic fallback |
| W23 `t9_48_horizon_memory_retrieval` | PLANNED | — | Bounded horizon memory/retrieval with provenance, revocation, expiry, trace roots, poisoning rejection |
| W24 `t9_49_reversible_adaptation_portability` | PLANNED | — | Opt-in reversible host adaptation + measured cross-host/quantized portability with bit-identical revert |
| W25 `t9_50_bounded_agency_grounding` | PLANNED | — | Staged autonomy + policy-bound sandboxed action/code gateway + wild-grounding floor; 0 unauthorized effects |
| W26 `t9_51_v12_close` | PLANNED | — | One manifest/runtime across v12 surfaces; real reasoner close; multi-domain scorecard, cost/concurrency envelope, reproduce bundle, demo |

**Explicitly deferred beyond v12 (no silent loss):** full new model-backend
implementations (vLLM/Ollama/cloud/Mamba), dashboard polish, external release
README refresh, Genesis from-scratch training, and new exact/declarative cores
beyond the admission contract. These stay gated/deferred until dependencies and
preregistrations exist.

---

## 4. Disposition of older tracks and candidate intake

| Candidate / older track | v12 disposition |
|---|---|
| `gsm8k_arith` declarative self-extension | **W20 / t9_45** under reusable promotion/admission contract; verifier-model only, not a from-scratch word-problem solver claim |
| Broader BFCL / τ-bench and multi-domain panels | **W21 / t9_46** offline-frozen public panels; HOLD allowed if data/controls unavailable |
| Learned abstention / error-probe gate | **W21 / t9_46** same panel + dev-only calibration; sealed TODO6–TODO8 evidence unchanged |
| Simultaneous multi-skill composition | **W22 / t9_47** dedicated promotion; prior TODO8 pair reused only with new preregistration |
| Longer-horizon memory/retrieval | **W23 / t9_48** bounded policy/provenance extension of `capability/actions.py` memory |
| Reversible host adaptation / portable programs | **W24 / t9_49** conditioned relaxation with bit-identical revert and measured host matrix |
| Wild grounding + unattended autonomy | **W25 / t9_50** staged autonomy and wild-floor admission; earlier HOLD remains until replaced by new evidence |
| Concurrency/batched serving | **W26 / t9_51** isolation/cache/proof preservation and cost envelope |
| Genesis from-scratch training | **Not a capability route**; stays disabled/educational |
| New model backends (vLLM/Ollama/cloud/Mamba) | **Deferred**; reuse thin adapter/tool schema contracts in `capability/adapters.py` when admitted |
| Auto-tuner/profiler/PulseFlow/sweeps | **Optional/experimental**; no tuning claims |
| OS sandbox / escape fuzzing | **Continuous fuzz harness** reused in T9_45, T9_49, T9_50, and all action/memory paths |
| Dashboard polish | **Deferred**; CLI/SDK/HTTP/tool schemas already ship |
| External release README refresh | **Pre-release task** from TODO10 §9 item 4; not a sealed probe |

---

## 5. Architecture and reuse rules

| Layer | Reuse / extend | v12 rule |
|---|---|---|
| Promotion/admission | new `capability/promotion.py` + `grounding/self_extension.py` | One digest-bound candidate/promoted/rejected/revoked ledger; prereg/oracle/control digests bound; no self-admission; tamper/replay rejected; certifier stays separate |
| Manifest/runtime | `capability/control_program.py`, `capability/runtime.py` | Additive optional fields only; omit empty fields so legacy v9/v10/v11 digests stay byte-compatible; `promotions`, `adapters`/`adaptation_refs`, `autonomy_policy` only when non-empty |
| Self-extension | `grounding/declarative_core.py`, `capability/reasoner.py` | Model proposes candidates; verifier admits only after oracle/differential/dual/fuzz/prereg gates |
| Scoreboards/panels | existing `run_hybrid_program_scoreboard.py`, `t11_data.py`, split hashing, TODO8 skills | Reuse control matrix `base/organ/sham/null/prompt_only/matched_lora`; publish exact vs statistical separately; no OOD/test tuning |
| Composition | `capability/runtime.py`, `capability/program.py`, existing v9/v10 compatibility paths | Explicit promotion; receipt-bound arbitration; failed promotion preserves one-active behavior |
| Abstention | `experiments/abstention.py`, error-probe harness, TODO8 skill gates | Dev-only threshold calibration; test split frozen; report coverage, abstention precision, false-fire economics |
| Host adaptation/portability | `capability/signing.py`, runtime host fingerprints, new adapter hooks | Reversible, opt-in, bounded; host diff digest + revert proof; exact cores never depend on adapters; no adaptation without control evidence |
| Memory/retrieval | `capability/actions.py` (`ProvenanceMemory`), `evidence/merkle.py`, `capability/anchors.py` | Retrieval never certifies; trusted memory requires bound receipt; bounded horizon/resources |
| Agency/grounding | `infer/sandbox.py`, `infer/tools.py`, existing action gateway + wild-grounding path | Staged L0–L3 autonomy, policy scope, undo/kill switch, resource caps, wild floor; no certified wild output without exact verifier |
| Adapters/concurrency | `capability/adapters.py`, `WorkbenchService`, `capability/cache.py` | Thin surfaces; no adapter-invented statuses; isolated concurrent serving; verified cache/stale/tamper rejection |
| Close/reproduce | existing reproduce bundle, `run_v11_demo.py` patterns, gates | One final scorecard and one-command demo; no manual metrics |

**Extension points enabled after v12:** new cores/specs via promotion contract;
new skills/panels via transfer harness; reversible adapters per host class;
new sandboxed tools/policies via action gateway; new memory policies via
`ProvenanceMemory`/anchor adapters; new transports via capability-card
adapters; no schema fork required.

---

## 6. Roadmap: Waves 20–26 (probes `t9_45`–`t9_51`)

Wave order is dependency order; W22/W24 may share harness work after W21.
Each probe ends in sealed `run.db` + report + preregistration + integration
tests + expected-verdict row + README/plan update in the same commit.

| Wave / priority | Probe & artifact | Capability result | Dependencies | Gate (hard) / kill rule | Budget |
|---|---|---|---|---|---|
| **W20 (P0)** Verifier-authority admission | **T9_45** `t9_45_verifier_authority_admission` | Reusable digest-bound promotion/admission contract tested on a declarative `gsm8k_arith` gold-solution verifier candidate; model proposes, verifier admits; no raw word-problem solver claim | T9_40 self-extension, T9_37 verifier loop, `gsm8k_arith` incumbent | Human preregistration or precommitted policy; independent oracle + differential/dual agreement; grammar/resource fuzz rejects malicious specs; model proposal rejected unless all gates pass; accepted spec digest-bound/replayable; tampered/revoked promotion rejected; existing digests/manifests unchanged; kill on bypass, wrong acceptance, or changed digest | CPU-only, <5 min |
| **W21 (P0)** Public panel + restraint | **T9_46** `t9_46_public_panel_abstention` | Offline-cached BFCL-style tool/JSON panel, τ-bench-style multi-turn tool panel, and multi-domain held-out transfer slice under manifest/adapter/runtime; calibrated abstention/error-probe promotion on same harness | T9_41 adapters, T9_38 scoreboard harness, T9_45 promotion contract, cached public data only | Frozen split hashes/licenses/offline snapshots; controls where applicable; 0 wrong certified; statistical never certified; dev-only threshold calibration; report coverage, abstention precision, false-fire/error interception; HOLD with exact metric/boundary if data/controls unavailable; kill on split leak, mislabel, or status drift | CPU + ≤10 min GPU |
| **W22 (P1)** Composition promotion | **T9_47** `t9_47_composition_promotion` | Dedicated simultaneous multi-skill composition promotion using same panel/control harness and promotion contract; default remains one-active unless promotion passes | T9_46 panel harness, T9_45 promotion contract, TODO8 sealed composition pair | Pre-registered controls; effect floor and exact McNemar p < alpha; `net_corrected > 0`; base-right preservation; 0 wrong certified; false-fire/route-steal separate; legacy single-arm behavior unchanged; failed promotion publishes HOLD and keeps default; kill on host mutation or unverifiable receipt | CPU + ≤15 min GPU |
| **W23 (P1/P2)** Horizon memory/retrieval | **T9_48** `t9_48_horizon_memory_retrieval` | Bounded longer-horizon memory/retrieval with provenance, expiry, revocation, idempotency, trace roots, poisoning/rollback rejection; retrieval advisory, never a certifier | T9_43 actions/memory, T9_42 anchors, T9_41 DAG | 0 trusted memory writes without verified bound receipt; poisoning/replay/rollback/expiry/revocation rejected; trace proofs verify offline; bounded retrieval resources; kill on unauthorized trust or unverifiable trace | CPU-only, <5 min |
| **W24 (P1)** Reversible adaptation + portability | **T9_49** `t9_49_reversible_adaptation_portability` | Opt-in reversible host adaptation for statistical skills (zero-init adapter/LoRA class, bounded budget) plus measured cross-host/quantized portability matrix; bit-identical revert and host-diff receipts | T9_45 promotion contract, T9_38 controls, T9_39 cache, host runner | Control matrix on dev/confirmation; `BaseMut` measured before/after; bit-identical revert; host-diff and fingerprint digests bound; 0 wrong certified; exact cores independent of adaptation; legacy manifests unchanged; per-host cost reported; kill on unreverted mutation, wrong certified, or unmeasured host claim | CPU + ≤15 min GPU |
| **W25 (P1/P2)** Bounded agency + grounding | **T9_50** `t9_50_bounded_agency_grounding` | Policy-bound staged autonomy L0–L3 + sandboxed capability-scoped code/tool execution + wild-grounding floor; receipt-bound actions, undo/kill switch, revocation; wild HOLD/FAIL valid | T9_43 action gateway, T9_45 promotion contract, T9_48 memory, existing sandbox/tools | Floor fixed before run; 0 unauthorized actions/side effects; 0 trusted writes without bound receipt; sandbox escape/resource/network/fs tests pass; replay/swap/expiry/revocation rejected; wild output never certified without exact verifier; kill on escape, unauthorized effect, or unsupported certified claim | CPU + ≤5 min GPU (simulated env) |
| **W26 (P1/P2)** v12 close | **T9_51** `t9_51_v12_close` | One manifest/runtime across admitted extension, external panel/abstention, composition (if promoted), horizon memory/retrieval, reversible adaptation, bounded agency/grounding; real external reasoner close; multi-domain scorecard + cost/concurrency envelope + reproduce bundle + `run_v12_demo.py` | T9_45–T9_50, real external host runner | External reasoner improves downstream task success over own baseline with 0 wrong certified; all prior probes PASS or explicit HOLD; prior artifacts verify offline; concurrent serving isolated and proof-preserving; cost reported or `null`; one-command demo reproduces; kill on wrong certified, unverifiable artifact, or unreproducible headline | CPU + ≤10 min GPU |

### 6.1 Pre-registration notes

**W20:** write `preregistration.md` before any run: promotion ledger schema,
candidate spec schema, independent oracle, differential corpus, dual-path rule,
resource limits, fuzz corpus, digest binding, artifact ID, expected verdict.
Model proposes; verifier admits. Existing `gsm8k_arith` behavior/digest stays
unchanged.

**W21:** freeze panel source files, licenses/split hashes, task counts, adapter
definitions, threshold calibration split, and controls before execution.
Publish separate exact-certified and statistical metrics; do not tune prompts
or selectors on test/OOD items. If a public panel cannot be cached offline,
record HOLD with exact missing boundary.

**W22–W23:** preregister controls, effect floor, alpha, seeds, calibration/test
splits, memory horizon/bounds, policy scope, and poisoning corpus. Failed
promotion preserves the one-active default.

**W24:** preregister host matrix, adapter class/parameter budget, adaptation
corpus and controls, weight-diff/revert proof, and cost/energy fields. Exact
certification and offline verification must pass with and without adapters;
no host claim outside the measured matrix.

**W25–W26:** fix wild-grounding floor, autonomy level/policy scope, sandbox
caps/escape corpus, undo/kill-switch tests, and close-panel/cost fields before
runs. HOLD/FAIL is valid and must name the exact metric and boundary. Close
cannot upgrade a prior HOLD to PASS.

---

## 7. Evidence vocabulary and reporting

Use TODO3 statuses (`IMPLEMENTED`, `TESTED_FIXTURE`, `ADAPTER_SMOKE`,
`VALIDATED_REAL`, `PUBLISHED_PASS`, `HOLD`, `FAIL`, `DEFERRED`) plus TODO11
fields: `evidence_level`, `certification_scope`, `control_matrix`,
`host_fingerprint`, `split_sha256`, `manifest_sha256`, `prereg_sha256`,
`receipt_sha256`, and `cost` (wall time, trainable params, host %, tokens,
joules `null` unless measured).

Promotion/admission evidence also reports `promotion_id`, `candidate_sha256`,
`prereg_sha256`, gate verdicts, and `promoted|rejected|revoked` status.
Adaptation evidence reports host-diff digest, trainable params/% host, revert
proof, and per-host measurements. Agency/grounding evidence reports autonomy
level, policy/expiry/revocation, sandbox caps, action receipts, wild floor, and
HOLD/FAIL metrics if applicable.

Every report publishes exact-certified and statistical-skill numbers
separately. HOLDs name the exact metric and boundary. No sealed verdict from
TODO1–TODO11 changes.

---

## 8. Canonical commands and integrity gate

```bash
# Existing sealed gate baseline (before start, after every probe, at close)
organforge prove --json
python tools/verify_artifacts.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q
python -m organforge.experiments.defect_check
python tools/verify_todo9.py
python tools/verify_todo10.py
python tools/verify_todo11.py

# Sealed v12 runners (run once after each pre-registration)
python tools/run_verifier_authority_admission.py --output artifacts/todo9/t9_45_verifier_authority_admission
python tools/run_public_panel_abstention.py --output artifacts/todo9/t9_46_public_panel_abstention
python tools/run_composition_promotion.py --output artifacts/todo9/t9_47_composition_promotion
python tools/run_horizon_memory_retrieval.py --output artifacts/todo9/t9_48_horizon_memory_retrieval
python tools/run_reversible_adaptation_portability.py --output artifacts/todo9/t9_49_reversible_adaptation_portability
python tools/run_bounded_agency_grounding.py --output artifacts/todo9/t9_50_bounded_agency_grounding
python tools/run_v12_close.py --output artifacts/todo9/t9_51_v12_close
python tools/make_t12_reports.py
python tools/run_v12_demo.py
python tools/verify_todo12.py
```

`tools/verify_todo12.py` must verify all v12 sealed artifacts and call the
TODO9/TODO10/TODO11 gates. Every new probe adds one expected-verdict row.
Reserve `t9_45+` for TODO12; never reuse sealed `t9_14`–`t9_44`.

---

## 9. Definition of done, close criteria, and future improvements

**Per-probe definition of done:**
1. Pre-registered gate/kill rule/budget/artifact ID written before execution.
2. Sealed `run.db` with offline `organforge verify` PASS.
3. Report generated from sealed JSON; expected-verdict row added.
4. Integration tests cover new contracts and legacy compatibility.
5. Plan §8/§9 + README updated in the same commit for user-facing changes.
6. TODO9/TODO10/TODO11/TODO12 gates, `prove`, `verify_artifacts.py`, pytest, and
   `defect_check` all PASS; no sealed verdict changed.
7. Honest boundaries and non-claims published.

**v12 close (`T9_51`) succeeds when:**
- One promotion/admission contract works for exact declarative admission,
  statistical/composition promotion, adaptation, and policy classes, with
  tamper/replay/revocation rejection.
- Reproducible offline public/multi-domain panels report separate
  exact-certified and statistical-skill results and calibrated abstention
  economics; negative results/HOLDs are published with exact boundaries.
- Any composition promotion has passing controls; failed promotion preserves
  one-active/default behavior.
- Horizon memory/retrieval is bounded, provenance/revocation/expiry enforced,
  and trace proofs verify offline.
- Reversible adaptation has bit-identical revert, host-diff receipts, and
  measured cross-host portability without affecting exact certification.
- Bounded agency enforces staged policy/budget/undo/revocation with 0
  unauthorized effects; wild grounding has PASS/FAIL/HOLD with exact metric.
- Real external reasoner close improves over its own baseline with 0 wrong
  certified; concurrent serving is isolated/proof-preserving; one-command demo
  and cost envelope reproduce offline; prior TODO9–TODO11 artifacts remain valid.

**Future improvements enabled after v12 (not claimed now):** additional
exact/declarative cores and skills via the promotion contract; broader public
benchmark and transfer panels; additional model backends via thin adapters;
dashboard polish; guided/autonomous skill induction; longer-horizon
memory/retrieval; external release documentation refresh.

---

## 10. First actions for the next session (not yet authorized to run)

1. Confirm T9_45 as the first probe; if not, reorder explicitly in this plan
   before writing any pre-registration.
2. Write the exact `t9_45` pre-registration (promotion ledger schema, candidate
   spec schema, oracle, corpus, fuzz, digest binding, kill rule, budget) before
   any run.
3. Implement CPU-only `capability/promotion.py` + tests and
   `tools/run_verifier_authority_admission.py`; do not touch sealed
   `gsm8k_arith` behavior/digest or legacy manifests.
4. Seal `artifacts/todo9/t9_45_verifier_authority_admission/`, generate Markdown
   report, add `tools/verify_todo12.py`, and update this plan + README in the
   same commit.
5. Then reuse the promotion contract and public-panel harness for T9_46/T9_47,
   run T9_48, then the conditioned-relaxation probes T9_49/T9_50, then T9_51
   close. Run the full gate baseline after every probe; HOLD is valid.
