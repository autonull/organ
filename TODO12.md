# TODO12.md — OrganForge v12: A Capability OS for Small Models on Modest Hardware

**Plan revision:** v12.3 (expansive, conditioned, consolidated; continues TODO11 sealed state)
**Prepared:** 2026-12-27
**Status:** **DRAFT / PLANNED** — no v12 probe is pre-registered or executed.
Each probe must add its own pre-registration, artifact ID, expected-verdict row,
and sealed evidence before any claim.
**Continues:** `README.md`, `TODO1.md`–`TODO11.md`
**Sealed baseline:** TODO11 close (`7b652bd`, TODO10 reconciliation `9971791`,
draft `1d2cb5f`, revisions `8697ee5`/`65af4a5`) — 7 TODO11 probes (`t9_38`–
`t9_44`) PASS, 292 sealed artifacts, 707 passing tests (89 skipped),
TODO9/TODO10/TODO11 gates PASS, `organforge prove` PASS, offline verification
PASS.
**Scope:** `organforge/` + `tools/`. Primary target remains modest hardware
(≤1.5B cached hosts, RTX 3080 10 GB, CPU fallback), expanded to a measured host
matrix where evidence exists (135M–7B, CPU/GPU/quantized/edge classes). **No
unreverted host mutation; no history reinit; no prose-only claims; no threshold
loosening on sealed runs. Energy budget ≤15 min GPU per probe unless a narrower
probe budget is stated.**
**Authority:** `TODO11.md` remains the sealed ledger through `t9_44`. TODO12
reserves **`t9_45+`**. Never reuse sealed `t9_14`–`t9_44`. No sealed verdict
from TODO1–TODO11 is re-litigated or changed.

---

## 0. North star and v12 target result

**North star:** make a small language model on modest hardware behave like a
**portable, verifiable capability operating system (Capability OS)** — not by
pretending the model is larger, but by giving it:
- certified exact computation, replayable derivations, and zero wrong certified;
- a **compiler** that turns intent/task descriptions into verifier-admitted
  capability programs (specs, pipelines, routing, policies, adapters);
- a **promotion-and-revocation ledger** so specs, skills, composition,
  abstention, adapters, and packages enter only through evidence;
- **portable signed capability packages** installable/verifiable/revocable
  across models, hosts, and organizations;
- **compounding capability** from verified interactions and horizon memory;
- **bounded agency** in sandboxed tools/environments and honest wild grounding;
- **federated multi-agent/multi-tenant serving** with isolation, delegation,
  and external trust anchors;
- **multi-domain and structured-domain coverage** measured on frozen public
  panels, with exact-certified and statistical-skill results kept separate.

**Central v12 result:** one manifest/runtime, one promotion contract, one
package/registry path, and one scoreboard/cost harness let a small model:
1. compile and admit verifier-checked extensions without self-admission,
2. prove usefulness on broader public and multi-domain transfer panels,
3. promote composition, calibrated abstention, and a cost/latency/energy-aware
   meta-router only when controls prove lift,
4. retain and retrieve over longer horizons and induce verified skills from
   interaction traces,
5. install signed capability packages and optionally adapt reversibly across a
   measured host matrix,
6. act and ground in wider environments under policy, sandbox, budget, undo,
   and revocation bounds,
7. serve multiple agents/tenants concurrently with auditable isolation and
   offline-verifiable trust,
8. reproduce the whole result offline on modest hardware with one command and
   publish a capability-per-parameter/watt/dollar frontier.

| Metric class | Required gate / reporting |
|---|---|
| Admission / promotion governance | Human preregistration or precommitted policy; independent oracle/control matrix; differential/dual/fuzz or statistical gates; digest-bound `candidate → promoted/rejected/revoked` ledger; proposals never self-admit; tamper/replay rejected |
| Exact certified capability | 1.000 accuracy on covered exact items; 0 wrong certified; derivation replay + dual agreement; accepted extension replayable and digest-bound; publish coverage/abstention |
| Capability compiler | Intent/task → candidate manifest/spec/pipeline/routing/policy; verifier authority admits only verified candidates; compiled program replays offline; malicious/unsafe candidates rejected; no claim beyond compiled scope |
| Statistical skill / composition | `organ − max(base, sham) ≥ effect_floor`, exact McNemar `p < alpha`, `net_corrected > 0`, `null == base`, `sham ≤ base + 0.05`; base-right preservation; false-fire/route-steal separate; statistical outputs never certified |
| External multi-domain panel | Offline-frozen BFCL/τ-bench-style and multi-domain held-out panels with split hashes; ablations/controls; exact-certified and statistical success reported separately; HOLD with exact metric/boundary allowed |
| Portability / adaptation / packages | Signed package install/verify/update/revoke offline; one program verified across measured host matrix; adaptation opt-in, bounded, weight-diff-recorded, bit-identically revertible; exact cores unchanged |
| Horizon memory / induction | 0 trusted writes without verified bound receipt; poisoning/replay/rollback/expiry/revocation rejected; trace roots verify offline; induced skills only via verifier authority; bounded resources |
| Bounded agency / grounding | Staged autonomy L0–L3 with policy/budget/undo/kill switch/receipts; sandbox escape/exfiltration/privacy tests pass; wild-grounding floor fixed before run; 0 wrong certified |
| Federated / multi-tenant serving | Concurrent isolated serving with quotas, tenant isolation/privacy, delegated authority/handoff receipts, distributed cache/package verification, transparency log/witness proofs; 0 cross-tenant leakage |
| Structured domain expansion | Replayable verifier/oracle/dual/fuzz gates for structured documents/tables/spreadsheets/schema-bound SQL/deterministic code subset; existing cores unchanged; HOLD allowed if oracle/dual not achieved |
| Modest-hardware cost / reproducibility | Wall time, trainable params and % host, tokens, latency/cache impact, energy (`joules=null` unless measured); CPU/GPU split; Pareto over params/watts/dollars; reproduce bundle + one-command demo |

The README §20 non-claims remain binding: no consciousness, AGI,
general-intelligence, unrestricted-skill, fabricated-energy, or unsealed claim.

---

## 1. Assumption audit: what stays hard, what gets conditioned

v11/v12 discipline made results trustworthy. v12 keeps the soundness core hard
and relaxes **defaults** only when a probe supplies evidence, bounds, and
reversal. No relaxation is claimed before sealing.

| Current assumption | v12 conditioned relaxation | Guardrails that remain hard | Probe |
|---|---|---|---|
| Host weights are permanently frozen (`BaseMut=0`) | Opt-in **reversible host adaptation** for statistical skills only: zero-init adapters/LoRA or equivalent, bounded parameter/energy budget, recorded weight-diff digest | Exact cores/certification never depend on adapted weights; bit-identical revert proof; host grads `None` before/after; unadapted baseline preserved; 0 wrong certified; legacy manifests unchanged | T9_49 |
| At most one skill/core/pipeline active per request | **Promoted multi-arm composition + meta-router** (arbitration, pipelines, parallel fan-out/merge, cost/latency/energy-aware scheduling) with receipt-bound decisions and deterministic fallback | Promotion only after controls/effect/McNemar; 0 wrong certified; route-steal/false-fire separate; failed promotion keeps one-active default; energy never fabricated | T9_47 |
| Manual manifests/routing are hand-authored | **Capability compiler** turns intent/task descriptions into candidate specs/pipelines/routing/policies/adapters; model proposes, verifier admits | Independent oracle/control/fuzz/dual checks; digest-bound candidate; replayable output; no self-admission; existing digests unchanged | T9_45 |
| Human preregistration per core is a manual bottleneck | **Programmatic promotion for precommitted low-risk candidate classes** under verifier authority; candidate generation may be automated, admission cannot be self-granted | New exact cores still require human preregistration + independent oracle + dual/differential/fuzz; digest-bound policy, revocation, audit trail; tamper/replay rejected | T9_45, T9_48 |
| Execution is always local/offline | **Online acquisition/anchoring/package fetch permitted at run time**, with frozen snapshots/digests so verification stays offline-authoritative | No network/DB required for `organforge verify`; fail-closed on missing snapshot; data/license/split hashes recorded | T9_46, T9_49, T9_51 |
| No arbitrary code execution; only bounded DSL | **Capability-scoped sandboxed code/tool execution** with typed inputs, resource/filesystem/network caps, deterministic replay for certified subset; non-deterministic outputs remain uncertified | Sandbox isolation, static+dynamic checks, kill switch/revocation, receipts bind inputs/scope; exact certification only for replayable deterministic subset | T9_50, T9_52 |
| GUIDED is the only autonomy default | **Staged autonomy** L0 suggest → L1 approve → L2 bounded auto → L3 supervised, each opt-in and policy-scoped | 0 unauthorized side effects; expiry/revocation/idempotency; undo/kill switch; action gateway receipts; user-visible budget; prompt-injection/exfiltration tests | T9_50 |
| Passive memory is only storage | **Memory as learning substrate**: verified interaction traces may induce candidate skills/specs/pipelines; promotion/revocation and forgetting/rollback required | Retrieval never certifies; induced artifacts enter only via promotion contract; poisoning/replay/rollback rejected; trace roots verify offline | T9_48 |
| Artifacts are local files/manifests | **Signed portable capability packages + local registry**: manifest, specs, adapters, verifier refs, policies, licenses, checksums, versioning, install/verify/update/revoke offline | Legacy manifests unchanged; tampered/stale/revoked packages rejected; no host claim outside measured matrix; package never forks certifier | T9_49 |
| Cached hosts ≤1.5B / RTX 3080 | **Measured host matrix** across 135M–7B, CPU/GPU/quantized/edge classes where available; portable manifest and host fingerprint | Report per-host controls and cost envelope separately; no claim outside measured matrix; energy `null` unless measured | T9_49, T9_53 |
| One request/single process/single agent serving | **Concurrent multi-agent/multi-tenant federated serving** with isolation, quotas, delegated authority, handoff receipts, distributed verified cache/packages | Cross-tenant leakage 0; race/tamper/isolation tests; stale/tampered cache rejected; offline verify unchanged; per-request receipts deterministic | T9_51 |
| Local-only trust roots | **Transparency log, gossip, witness, and external anchor propagation** across hosts/orgs with offline-verifiable proofs | Fork/equivocation/rollback/wrong/expired keys rejected; offline verify authoritative; revocation lineage replayable | T9_51 |
| Evaluation focused on selected panels | **Multi-domain held-out transfer suite + ablations + structured-domain panels + longitudinal drift/adversarial monitoring** | Frozen splits, preregistered hypotheses, no benchmark tuning, publish negative results/HOLD, separated evidence classes | T9_46, T9_52, T9_53 |
| Static manifests/registries | **Versioned promotion/migration/revocation lineage** for programs, skills, specs, adapters, packages, and anchors | Legacy v9/v10/v11 manifests/receipts unchanged or migration-tested; rollback/revocation replayable | T9_45, T9_49, T9_51 |

**Never relaxed:** 0 wrong certified exact answers; replay-verified derivation;
dual disagreement/error abstains; evidence-class separation; offline
verification authority; tamper/replay/swap/revocation rejection; dev-only
calibration; no threshold loosening on sealed runs; honest HOLD/non-claims.

---

## 2. Reconsolidation and prioritization decisions

v12 uses one promotion contract, one compiler, one package/registry path, one
scoreboard/cost harness, and one trust/action/memory/federation stack.

| Previous item | Consolidated v12 probe |
|---|---|
| Declarative admission + promotion lifecycle + task-to-program synthesis | **T9_45** `t9_45_verifier_authority_capability_compiler` — contract + compiler + `gsm8k_arith` verifier fixture |
| Public BFCL/τ-bench + multi-domain transfer + learned abstention | **T9_46** `t9_46_public_transfer_abstention` — frozen panels + calibrated restraint |
| Composition promotion + cost/latency/energy-aware routing | **T9_47** `t9_47_composition_metarouter` — same panel/control harness + promotion contract |
| Horizon memory/retrieval + verified skill induction | **T9_48** `t9_48_horizon_memory_induction` — memory + induction + revocation/rollback |
| Reversible adaptation + cross-host portability + signed packages/registry | **T9_49** `t9_49_portable_packages_adaptation` — package lifecycle + host matrix + opt-in adaptation |
| Wild grounding + staged autonomy + sandboxed code/tools + adversarial isolation | **T9_50** `t9_50_bounded_agency_sandbox_grounding` — perceive/act safely under policy/budget/undo |
| Multi-agent/federated serving + trust propagation | **T9_51** `t9_51_federated_multitenant_serving` — concurrency, tenancy, delegation, anchors/witnesses |
| Structured domains (documents/tables/spreadsheets/SQL/code subset) | **T9_52** `t9_52_structured_domain_expansion` — via promotion contract/compiler/sandbox/dual path; HOLD allowed |
| Final integration/cost/demo | **T9_53** `t9_53_v12_close` — multi-domain scorecard, Pareto/cost/concurrency envelope, reproduce bundle, `run_v12_demo.py` |

**Priority order:** T9_45 (contract/compiler unlock, CPU-fast) → T9_46 (external
validity) → T9_47/T9_49 (promotion + packages/portability; may share harness
work after T9_45/T9_46) → T9_48 → T9_50 → T9_51 → T9_52 → T9_53 close. T9_53
requires all prior probes PASS or explicit HOLD; HOLD never upgrades to PASS.

**Shared components (no duplicated loops):**
- One promotion/admission/compiler path: new `capability/promotion.py`,
  `capability/compiler.py`, existing `grounding/self_extension.py`.
- One certifier/runtime path: `grounding/cpr.py` + `capability/runtime.py`.
- One scoreboard/control/transfer/ablation harness: extend existing
  `tools/run_hybrid_program_scoreboard.py`, `tools/t11_data.py`, split hashing,
  TODO8 public skills.
- One trust/package/action/memory/federation stack: `evidence/*`,
  `capability/signing.py`, `capability/anchors.py`, `capability/actions.py`,
  `capability/cache.py`, existing `infer/sandbox.py`.
- One gate/report/demo layer: `tools/verify_todo12.py` calls TODO9/TODO10/TODO11
  gates; `tools/make_t12_reports.py` and `tools/run_v12_demo.py` reuse existing
  helpers and reproduce bundles.

---

## 3. Progress and remaining-work map

**Current v12 progress:** drafting only. No wave is implemented or sealed.

| Wave / probe | Status | Sealed evidence | Intended result |
|---|---|---|---|
| W20 `t9_45_verifier_authority_capability_compiler` | PLANNED | — | Promotion/admission contract + task-to-program compiler; `gsm8k_arith` declarative verifier fixture; verifier admits only |
| W21 `t9_46_public_transfer_abstention` | PLANNED | — | Offline BFCL/τ-bench-style + multi-domain transfer panels and learned abstention/error-probe promotion |
| W22 `t9_47_composition_metarouter` | PLANNED | — | Promoted multi-arm composition + cost/latency/energy-aware meta-router with controls/fallback |
| W23 `t9_48_horizon_memory_induction` | PLANNED | — | Bounded horizon memory/retrieval + verified skill induction, provenance, revocation, poisoning rejection |
| W24 `t9_49_portable_packages_adaptation` | PLANNED | — | Signed portable capability packages/registry + measured host matrix + opt-in reversible adaptation |
| W25 `t9_50_bounded_agency_sandbox_grounding` | PLANNED | — | Staged L0–L3 autonomy + sandboxed code/tools + wild-grounding floor + adversarial/privacy tests |
| W26 `t9_51_federated_multitenant_serving` | PLANNED | — | Concurrent isolated multi-agent/multi-tenant serving, delegation/handoff receipts, transparency/gossip/witness proofs |
| W27 `t9_52_structured_domain_expansion` | PLANNED | — | Replayable structured-domain expansion (documents/tables/spreadsheets/SQL/deterministic code subset); HOLD allowed |
| W28 `t9_53_v12_close` | PLANNED | — | One manifest/runtime across v12 surfaces; real reasoner close; Pareto/cost/concurrency scorecard; reproduce bundle; demo |

**Explicitly deferred beyond v12 (no silent loss):** full new model-backend
implementations (vLLM/Ollama/cloud/Mamba), dashboard polish, external release
README refresh, Genesis from-scratch training, and new exact/declarative cores
beyond the admission/compiler contract. These stay gated/deferred until
dependencies and preregistrations exist.

---

## 4. Disposition of older tracks and candidate intake

| Candidate / older track | v12 disposition |
|---|---|
| `gsm8k_arith` declarative self-extension + program compiler | **W20 / t9_45** under reusable promotion/admission contract; verifier-model only, not a from-scratch word-problem solver claim |
| Broader BFCL / τ-bench + multi-domain transfer | **W21 / t9_46** offline-frozen public panels; HOLD allowed if data/controls unavailable |
| Learned abstention / error-probe gate | **W21 / t9_46** same panel + dev-only calibration; sealed TODO6–TODO8 evidence unchanged |
| Simultaneous multi-skill composition + meta-router | **W22 / t9_47** dedicated promotion; prior TODO8 pair reused only with new preregistration |
| Longer-horizon memory/retrieval + skill induction | **W23 / t9_48** bounded policy/provenance extension of `capability/actions.py` memory + promotion contract |
| Reversible host adaptation + portable packages/registry | **W24 / t9_49** conditioned relaxation with bit-identical revert, signed package lifecycle, and measured host matrix |
| Wild grounding + staged autonomy + sandboxed code/tools | **W25 / t9_50** conditioned relaxation with explicit floor, policy, budget, undo/revocation, isolation tests |
| Federated / multi-agent / multi-tenant serving | **W26 / t9_51** concurrency/isolation/delegation/anchors/witnesses; offline verification remains authoritative |
| Structured documents/tables/spreadsheets/SQL/code subset | **W27 / t9_52** new domains only via promotion contract/oracle/dual/fuzz; HOLD valid |
| Concurrency/batched serving + cost/Pareto envelope | **W28 / t9_53** isolation/cache/proof preservation, params/watts/dollars Pareto, reproduce demo |
| Genesis from-scratch training | **Not a capability route**; stays disabled/educational |
| New model backends (vLLM/Ollama/cloud/Mamba) | **Deferred**; reuse thin adapter/tool schema contracts in `capability/adapters.py` when admitted |
| Auto-tuner/profiler/PulseFlow/sweeps | **Optional/experimental**; no tuning claims |
| OS sandbox / escape fuzzing | **Continuous fuzz harness** reused in T9_45, T9_48–T9_52 and all action/memory paths |
| Dashboard polish | **Deferred**; CLI/SDK/HTTP/tool schemas already ship |
| External release README refresh | **Pre-release task** from TODO10 §9 item 4; not a sealed probe |

---

## 5. Architecture and reuse rules

| Layer | Reuse / extend | v12 rule |
|---|---|---|
| Promotion/admission/compiler | new `capability/promotion.py`, `capability/compiler.py`, `grounding/self_extension.py` | One digest-bound candidate/promoted/rejected/revoked ledger; prereg/oracle/control/fuzz digests bound; no self-admission; compiler output replayable; certifier stays separate |
| Manifest/runtime | `capability/control_program.py`, `capability/runtime.py` | Additive optional fields only; omit empty fields so legacy v9/v10/v11 digests stay byte-compatible; `promotions`, `packages`, `adaptation_refs`, `autonomy_policy`, `tenancy` only when non-empty |
| Self-extension/induction | `grounding/declarative_core.py`, `capability/reasoner.py`, memory/action trace store | Proposals/induced artifacts enter only via promotion contract; no self-admission; tamper/rollback/poisoning rejected |
| Scoreboards/panels | existing `run_hybrid_program_scoreboard.py`, `t11_data.py`, split hashing, TODO8 skills | Reuse control/ablation matrix; publish exact vs statistical separately; no OOD/test tuning |
| Composition/meta-router | `capability/runtime.py`, `capability/program.py`, existing v9/v10 paths, cache/adapters | Promotion only; receipt-bound arbitration/scheduling; failed promotion preserves one-active; energy measured or `null` |
| Abstention | `experiments/abstention.py`, error-probe harness, TODO8 skill gates | Dev-only threshold calibration; test split frozen; coverage/abstention precision/false-fire economics |
| Host adaptation/portability | `capability/signing.py`, runtime host fingerprints, adapter hooks | Reversible, opt-in, bounded; host diff digest + revert proof; exact cores never depend on adapters; no adaptation without control evidence |
| Capability packages/registry | `evidence/bundle.py`, `capability/signing.py`, `capability/anchors.py`, reproduce bundle | Package = manifest + specs + adapters + verifier refs + policies + licenses + checksums + version; offline install/verify/update/revoke; package never forks certifier |
| Memory/retrieval/induction | `capability/actions.py` (`ProvenanceMemory`), `evidence/merkle.py`, anchors | Retrieval never certifies; trusted memory requires bound receipt; bounded horizon/resources; induced artifacts promoted/revoked with lineage |
| Agency/grounding/sandbox | `infer/sandbox.py`, `infer/tools.py`, action gateway + wild-grounding path | Staged L0–L3 autonomy, policy scope, undo/kill switch, resource caps, injection/exfiltration/privacy tests; wild floor; no certified wild output without exact verifier |
| Federation/tenancy/trust | `WorkbenchService`, `capability/cache.py`, `capability/anchors.py`, adapters | Isolated concurrent serving, quotas, delegated authority/handoff receipts, tenant privacy, distributed verified cache/packages, transparency/gossip/witness proofs |
| Structured domains | existing declarative cores, `exact_parser`, sandbox/deterministic subset, promotion contract | New domain handlers only via oracle/differential/dual/fuzz/prereg; legacy cores unchanged; HOLD valid |
| Close/reproduce | existing reproduce bundle, demo patterns, gates | One final scorecard/Pareto and one-command demo; no manual metrics |

**Extension points enabled after v12:** new cores/specs/domains via promotion +
compiler; new skills/panels via transfer harness; reversible adapters per host
class; new sandboxed tools/policies via action gateway; new package/registry
backends; new memory/induction policies; new federated transports and trust
anchors; no schema fork required.

---

## 6. Roadmap: Waves 20–28 (probes `t9_45`–`t9_53`)

Wave order is dependency order; T9_47/T9_49 may share harness work after
T9_45/T9_46. Each probe ends in sealed `run.db` + report + preregistration +
integration tests + expected-verdict row + README/plan update in same commit.

| Wave / priority | Probe & artifact | Capability result | Dependencies | Gate (hard) / kill rule | Budget |
|---|---|---|---|---|---|
| **W20 (P0)** Admission + capability compiler | **T9_45** `t9_45_verifier_authority_capability_compiler` | Reusable digest-bound promotion/admission contract + compiler from intent/task to candidate specs/pipelines/routing/policies/adapters; verifier-admitted; `gsm8k_arith` declarative verifier fixture; no raw word-problem claim | T9_40 self-extension, T9_37 verifier loop, `gsm8k_arith` incumbent | Human preregistration/precommitted policy; independent oracle + differential/dual/fuzz; compiler candidates cannot self-admit; accepted output digest-bound/replayable; malicious/unsafe specs rejected; existing digests/manifests unchanged; kill on bypass, wrong acceptance, or changed digest | CPU-only, <5 min |
| **W21 (P0)** Public transfer + restraint | **T9_46** `t9_46_public_transfer_abstention` | Offline-cached BFCL-style tool/JSON panel, τ-bench-style multi-turn tool panel, and multi-domain held-out transfer slice with ablations; calibrated abstention/error-probe promotion | T9_41 adapters, T9_38 scoreboard harness, T9_45 contract, cached public data only | Frozen split hashes/licenses/snapshots; controls/ablations; 0 wrong certified; statistical never certified; dev-only threshold calibration; coverage/abstention precision/false-fire/error interception; HOLD with exact metric/boundary if data/controls unavailable; kill on split leak, mislabel, or status drift | CPU + ≤10 min GPU |
| **W22 (P1)** Composition + meta-router | **T9_47** `t9_47_composition_metarouter` | Promoted multi-arm composition + cost/latency/energy-aware meta-router across exact cores/skills/pipelines/cache/adapters; deterministic fallback/one-active default | T9_46 harness, T9_45 contract, TODO8 sealed composition pair | Pre-registered controls; effect floor + exact McNemar p < alpha; `net_corrected > 0`; base-right preservation; 0 wrong certified; false-fire/route-steal separate; energy measured or `null`; failed promotion keeps default; kill on host mutation or unverifiable receipt | CPU + ≤15 min GPU |
| **W23 (P1)** Horizon memory + induction | **T9_48** `t9_48_horizon_memory_induction` | Bounded horizon memory/retrieval + verified skill/spec induction from interaction traces; promotion/revocation/forgetting; trace roots; poisoning/rollback/expiry rejection | T9_43 actions/memory, T9_42 anchors, T9_41 DAG, T9_45 contract | 0 trusted writes without verified bound receipt; retrieval never certifies; induced artifacts enter only via promotion; poisoning/replay/rollback/expiry/revocation rejected; trace proofs verify offline; bounded resources; kill on unauthorized trust or unverifiable trace | CPU-only, <5 min |
| **W24 (P1)** Packages + adaptation + portability | **T9_49** `t9_49_portable_packages_adaptation` | Signed portable capability package/registry (manifest/specs/adapters/verifier refs/policies/licenses/checksums/version) with offline install/verify/update/revoke + measured cross-host/quantized portability + opt-in reversible adaptation | T9_45 contract, T9_38 controls, T9_39 cache, host runner | Package tamper/stale/revoked/wrong-key rejected; bit-identical host revert; host-diff/fingerprint digests bound; 0 wrong certified; exact cores independent of adaptation; legacy manifests unchanged; per-host cost reported; no unmeasured host claim; kill on unreverted mutation or wrong certified | CPU + ≤15 min GPU |
| **W25 (P1/P2)** Bounded agency + sandbox + grounding | **T9_50** `t9_50_bounded_agency_sandbox_grounding` | Policy-bound staged autonomy L0–L3 + capability-scoped sandboxed code/tool execution + wild-grounding floor; injection/exfiltration/privacy tests; undo/kill/revocation | T9_43 action gateway, T9_45 contract, T9_48 memory, existing sandbox/tools | Floor fixed before run; 0 unauthorized actions/side effects; 0 trusted writes without bound receipt; sandbox escape/resource/network/fs/injection tests pass; replay/swap/expiry/revocation rejected; wild output never certified without exact verifier; kill on escape, unauthorized effect, or unsupported certified claim | CPU + ≤5 min GPU (simulated env) |
| **W26 (P1/P2)** Federated serving + trust | **T9_51** `t9_51_federated_multitenant_serving` | Concurrent multi-agent/multi-tenant coprocessor with isolation/quotas, delegated authority/handoff receipts, privacy budgets, distributed verified cache/packages, transparency/gossip/witness proofs | T9_49 packages/cache, T9_50 action policy, T9_42 anchors, WorkbenchService | 0 cross-tenant leakage/unauthorized delegation; concurrent isolation/race/proof-preservation tests pass; stale/tampered cache/package rejected; fork/equivocation/rollback/wrong keys rejected; offline verify authoritative; kill on isolation break or unauthorized delegation | CPU-only simulated network, <5 min |
| **W27 (P2)** Structured domain expansion | **T9_52** `t9_52_structured_domain_expansion` | Replayable structured-domain capabilities: documents/tables/spreadsheets, schema-bound SQL/joins, deterministic code subset/repair; admitted via promotion/compiler/oracle/dual/fuzz | T9_45 contract/compiler, T9_50 sandbox, existing declarative cores | 0 solver/dual/certifier mismatches; golden corpus + fuzz; malicious inputs/specs rejected; existing cores/digests unchanged; bounded resources; HOLD allowed if independent oracle/dual not achieved; kill on semantic mismatch or malicious escape | CPU-only, <5 min |
| **W28 (P1/P2)** v12 close | **T9_53** `t9_53_v12_close` | One manifest/runtime across all v12 surfaces; real external reasoner close; multi-domain/structured scorecard + params/watts/dollars Pareto + cost/concurrency envelope + reproduce bundle + `run_v12_demo.py` | T9_45–T9_52, real external host runner | External reasoner improves downstream task success over own baseline with 0 wrong certified; all prior PASS or explicit HOLD; prior artifacts verify offline; concurrency isolated/proof-preserving; cost/Pareto reported or `null`; one-command demo reproduces; kill on wrong certified, unverifiable artifact, or unreproducible headline | CPU + ≤10 min GPU |

### 6.1 Pre-registration notes

**W20:** write `preregistration.md` before any run: promotion ledger schema,
compiler input/output schemas, candidate spec/pipeline/routing/policy schema,
independent oracle, differential corpus, dual-path rule, resource limits, fuzz
corpus, digest binding, artifact ID, expected verdict. Model proposes; verifier
admits. Existing `gsm8k_arith` behavior/digest stays unchanged.

**W21:** freeze panel source files, licenses/split hashes, task counts, adapter
definitions, ablation plan, threshold calibration split, controls before run.
Publish separate exact-certified and statistical metrics; do not tune prompts or
selectors on test/OOD items. If a public panel cannot be cached offline, record
HOLD with exact missing boundary.

**W22–W23:** preregister controls, effect floor, alpha, seeds, calibration/test
splits, objective/weights for cost/latency/energy routing, memory horizon/bounds,
policy scope, poisoning corpus, induction criteria, and forgetting/rollback
rules. Failed promotion preserves one-active default.

**W24:** preregister package format/versioning/license fields, host matrix,
adapter class/parameter budget, adaptation corpus/controls, weight-diff/revert
proof, and cost/energy fields. Exact certification/offline verification must
pass with and without adapters; no host claim outside measured matrix.

**W25–W26:** preregister wild-grounding floor, autonomy levels/policy scope,
sandbox caps/escape corpus, injection/exfiltration/privacy tests, tenancy/quota
model, delegation/handoff rules, trust-root/witness setup, undo/kill-switch
tests before runs.

**W27–W28:** preregister structured-domain oracle/dual/fuzz corpora and
acceptance criteria; HOLD is valid if oracle/dual incomplete. Fix close panel,
ablation, Pareto/cost fields before run. Close cannot upgrade a prior HOLD to PASS.

---

## 7. Evidence vocabulary and reporting

Use TODO3 statuses (`IMPLEMENTED`, `TESTED_FIXTURE`, `ADAPTER_SMOKE`,
`VALIDATED_REAL`, `PUBLISHED_PASS`, `HOLD`, `FAIL`, `DEFERRED`) plus TODO11
fields: `evidence_level`, `certification_scope`, `control_matrix`,
`host_fingerprint`, `split_sha256`, `manifest_sha256`, `prereg_sha256`,
`receipt_sha256`, and `cost` (wall time, trainable params, host %, tokens,
joules `null` unless measured).

Additional v12 fields: promotion/admission (`promotion_id`,
`candidate_sha256`, gate verdicts, `promoted|rejected|revoked`), compiler
(`task_sha256`, compiled program digest/replay proof), package
(`package_sha256`, version, license, revoke lineage), adaptation (host-diff
digest, trainable %, revert proof, per-host measurements), agency/grounding
(autonomy level, policy/expiry/revocation, sandbox caps, action receipts, wild
floor), federation (tenant/handoff/delegation receipts, isolation tests,
witness/anchor proofs), structured domains (oracle/dual/fuzz coverage), and
Pareto/cost metrics.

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
python tools/run_verifier_authority_capability_compiler.py --output artifacts/todo9/t9_45_verifier_authority_capability_compiler
python tools/run_public_transfer_abstention.py --output artifacts/todo9/t9_46_public_transfer_abstention
python tools/run_composition_metarouter.py --output artifacts/todo9/t9_47_composition_metarouter
python tools/run_horizon_memory_induction.py --output artifacts/todo9/t9_48_horizon_memory_induction
python tools/run_portable_packages_adaptation.py --output artifacts/todo9/t9_49_portable_packages_adaptation
python tools/run_bounded_agency_sandbox_grounding.py --output artifacts/todo9/t9_50_bounded_agency_sandbox_grounding
python tools/run_federated_multitenant_serving.py --output artifacts/todo9/t9_51_federated_multitenant_serving
python tools/run_structured_domain_expansion.py --output artifacts/todo9/t9_52_structured_domain_expansion
python tools/run_v12_close.py --output artifacts/todo9/t9_53_v12_close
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
5. Plan §8/§9 + README updated in same commit for user-facing changes.
6. TODO9/TODO10/TODO11/TODO12 gates, `prove`, `verify_artifacts.py`, pytest, and
   `defect_check` all PASS; no sealed verdict changed.
7. Honest boundaries and non-claims published.

**v12 close (`T9_53`) succeeds when:**
- One promotion/admission/compiler/package contract works across exact specs,
  skills, composition, abstention, adapters, policies, and structured domains,
  with tamper/replay/revocation rejection.
- Reproducible offline public/multi-domain/structured panels report separate
  exact-certified and statistical-skill results, ablations, and HOLD boundaries.
- Any composition/meta-router promotion has passing controls; failed promotion
  preserves one-active/default behavior and energy is measured or `null`.
- Horizon memory/retrieval/induction is bounded, provenance/revocation/expiry
  enforced, induced artifacts promoted only via verifier authority, traces
  verify offline.
- Signed packages install/verify/update/revoke offline; reversible adaptation
  has bit-identical revert, host-diff receipts, and measured portability.
- Bounded agency enforces staged policy/budget/undo/revocation with 0
  unauthorized effects and passing sandbox/injection/privacy tests; wild
  grounding has PASS/FAIL/HOLD with exact metric.
- Federated/multi-tenant serving has 0 cross-tenant leakage/unauthorized
  delegation, isolated concurrent proofs, and offline-verifiable anchors/witnesses.
- Real external reasoner close improves over own baseline with 0 wrong certified;
  Pareto/cost/concurrency envelope and one-command demo reproduce offline; prior
  TODO9–TODO11 artifacts remain valid.

**Future improvements enabled after v12 (not claimed now):** additional
exact/declarative/structured cores and skills via compiler/promotion; broader
public/agent/enterprise panels; additional model backends via thin adapters;
dashboard polish; guided/autonomous skill induction; longer-horizon
memory/retrieval; external release documentation refresh; ecosystem-wide
capability registry exchange.

---

## 10. First actions for the next session (not yet authorized to run)

1. Confirm T9_45 as the first probe; if not, reorder explicitly in this plan
   before writing any pre-registration.
2. Write the exact `t9_45` pre-registration (promotion ledger + compiler schemas,
   candidate spec/pipeline/routing/policy schema, oracle, corpus, fuzz, digest
   binding, kill rule, budget) before any run.
3. Implement CPU-only `capability/promotion.py`, `capability/compiler.py` +
   tests and `tools/run_verifier_authority_capability_compiler.py`; do not touch
   sealed `gsm8k_arith` behavior/digest or legacy manifests.
4. Seal `artifacts/todo9/t9_45_verifier_authority_capability_compiler/`, generate
   Markdown report, add `tools/verify_todo12.py`, and update this plan + README
   in the same commit.
5. Then reuse the promotion/compiler/panel/package harness for T9_46/T9_47/T9_49,
   run T9_48, T9_50, T9_51, T9_52 (HOLD allowed), then T9_53 close. Run the full
   gate baseline after every probe; HOLD is valid.
