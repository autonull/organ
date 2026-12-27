# TODO12.md — OrganForge v12: A Capability OS for Small Models on Modest Hardware

**Plan revision:** v12.5 (self-bootstrapping flywheel, flagship-critical, conditioned, consolidated; continues TODO11 sealed state)
**Prepared:** 2026-12-27
**Status:** **DRAFT / PLANNED** — no v12 probe is pre-registered or executed.
Each probe must add its own pre-registration, artifact ID, expected-verdict row,
and sealed evidence before any claim.
**Continues:** `README.md`, `TODO1.md`–`TODO11.md`
**Sealed baseline:** TODO11 close (`7b652bd`, TODO10 reconciliation `9971791`,
draft `1d2cb5f`, revisions `8697ee5`/`65af4a5`/`855d1aa`/`609cf69`) — 7 TODO11 probes
(`t9_38`–`t9_44`) PASS, 292 sealed artifacts, 707 passing tests (89 skipped),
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

## 0. North star and flagship outcome

**North star:** make a small language model on modest hardware behave like a
**portable, verifiable capability operating system (Capability OS)** — not by
pretending the model is larger, but by letting it compile, package, verify,
route, adapt, remember, and safely act on certified capability.
v12 makes this **self-bootstrapping and flywheel-like**: every verified solve,
action, failure, abstention, and cost trace can become evidence for a candidate
capability, test, policy, or package refinement; verifier authority filters
what enters; promoted artifacts feed the router, cache, adapters, memory, and
next task/curriculum, compounding usable capability over episodes with
revocation, rollback, and sealed-test isolation as brakes.

**Lineage:** CORTEX artificial cognition inspired the glass-box, modular-organ,
local-receipt, intervention-control, and claims-audit framing; README gives the
public relationship table. OrganForge imports no CORTEX runtime or results, and
its distinct object remains the certified control program: manifest-bound exact
cores, statistical skills, replayable derivations, offline receipts, and frozen
evidence gates.

**Flagship v12 outcome (what a user can demonstrate):**
> Give OrganForge a task/tool description and one small model on modest
> hardware. It compiles a candidate capability program, admits it only through
> verifier authority, packages it as a signed portable capability, runs it on a
> frozen public multi-domain panel with controls, shows measurable downstream
> lift over the model's own baseline with **0 wrong certified**, optionally
> applies a bounded reversible adaptation and reverts it bit-identically,
> retains verified lessons in bounded memory, executes structured tools under
> staged autonomy/sandbox policy, and reproduces the whole scorecard/Pareto on a
> second host with one command.

**Flywheel demonstration:** start from v11 sealed manifests/skills/cores as
signed seed packages. Run a dev/confirmation task; collect verified traces,
failures, abstentions, and cost signals; compile or induce a candidate
capability/test/policy; reject unsafe or unproven proposals; promote and
package the surviving artifact; let the meta-router and adapters use it on the
next episode; verify measurable cumulative gain and cost/Pareto improvement
with 0 wrong certified, then revoke/roll back and verify offline that the
previous state is restored bit-identically.

**Central v12 result:** one manifest/runtime, one promotion/admission/compiler
contract, one signed package/registry path, and one scoreboard/cost harness
let a small model:
1. **Compile and admit** verifier-checked extensions/composite programs without
   self-admission,
2. **Prove usefulness** on offline-frozen BFCL/τ-bench-style and multi-domain
   transfer panels with ablations and separated exact/statistical evidence,
3. **Port and adapt** the signed package across a measured host/model matrix
   with optional bit-identically reversible adaptation and params/watts/dollars
   Pareto reporting,
4. **Promote composition and a cost/latency/energy-aware meta-router** only
   when controls prove lift; failed promotion keeps one-active/default behavior,
5. **Accumulate verified capability** over horizon memory/retrieval and
   verifier-admitted skill induction from interaction traces,
6. **Act safely** with staged autonomy, sandboxed structured tools/code, and
   wild-grounding floor under policy/budget/undo/revocation,
7. **Serve concurrently** across agents/tenants with isolation, delegation,
   handoff receipts, distributed cache/package trust, and anchors/witnesses,
8. **Reproduce** everything offline with one command and publish a
   capability-per-parameter/watt/dollar frontier.

| Metric class | Required gate / reporting |
|---|---|
| Admission / promotion / compiler | Human preregistration or precommitted policy; independent oracle/control matrix; differential/dual/fuzz or statistical gates; digest-bound `candidate → promoted/rejected/revoked` ledger; intent/task → candidate program; model proposes, verifier admits; tamper/replay rejected |
| Exact certified capability | 1.000 accuracy on covered exact items; 0 wrong certified; derivation replay + dual agreement; accepted/compiled extension replayable and digest-bound; publish coverage/abstention |
| Statistical skill / composition | `organ − max(base, sham) ≥ effect_floor`, exact McNemar `p < alpha`, `net_corrected > 0`, `null == base`, `sham ≤ base + 0.05`; base-right preservation; false-fire/route-steal separate; statistical outputs never certified |
| External multi-domain panel | Offline-frozen BFCL/τ-bench-style and multi-domain held-out panels with split hashes; ablations/controls; exact-certified and statistical success reported separately; HOLD with exact metric/boundary allowed |
| Packages / portability / adaptation | Signed package install/verify/update/revoke offline; one program verified across measured host matrix; adaptation opt-in, bounded, weight-diff-recorded, bit-identically revertible; exact cores unchanged |
| Horizon memory / induction | 0 trusted writes without verified bound receipt; poisoning/replay/rollback/expiry/revocation rejected; trace roots verify offline; induced artifacts only via promotion/compiler authority; bounded resources |
| Bounded agency / structured domains / grounding | Staged autonomy L0–L3 with policy/budget/undo/kill switch/receipts; sandbox escape/exfiltration/privacy tests pass; structured document/table/SQL/deterministic-code tasks replayable; wild-grounding floor fixed before run; 0 wrong certified |
| Federated / multi-tenant scale | Concurrent isolated serving, quotas, tenant isolation/0 cross-tenant leakage, delegated authority/handoff receipts, distributed verified cache/packages, transparency/gossip/witness proofs; offline verify authoritative |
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
| Host weights are permanently frozen (`BaseMut=0`) | Opt-in **reversible host adaptation** for statistical skills only: zero-init adapters/LoRA or equivalent, bounded parameter/energy budget, recorded weight-diff digest | Exact cores/certification never depend on adapted weights; bit-identical revert proof; host grads `None` before/after; unadapted baseline preserved; 0 wrong certified; legacy manifests unchanged | T9_47 |
| At most one skill/core/pipeline active per request | **Promoted multi-arm composition + meta-router** (arbitration, pipelines, parallel fan-out/merge, cost/latency/energy-aware scheduling) with receipt-bound decisions and deterministic fallback | Promotion only after controls/effect/McNemar; 0 wrong certified; route-steal/false-fire separate; failed promotion keeps one-active default; energy never fabricated | T9_48 |
| Manual manifests/routing are hand-authored | **Capability compiler** turns intent/task descriptions into candidate specs/pipelines/routing/policies/adapters; model proposes, verifier admits | Independent oracle/control/fuzz/dual checks; digest-bound candidate; replayable output; no self-admission; existing digests unchanged | T9_45 |
| Human preregistration per core is a manual bottleneck | **Programmatic promotion for precommitted low-risk candidate classes** under verifier authority; candidate generation may be automated, admission cannot be self-granted | New exact cores still require human preregistration + independent oracle + dual/differential/fuzz; digest-bound policy, revocation, audit trail; tamper/replay rejected | T9_45, T9_49 |
| Execution is always local/offline | **Online acquisition/anchoring/package fetch permitted at run time**, with frozen snapshots/digests so verification stays offline-authoritative | No network/DB required for `organforge verify`; fail-closed on missing snapshot; data/license/split hashes recorded | T9_46, T9_47, T9_51 |
| No arbitrary code execution; only bounded DSL | **Capability-scoped sandboxed code/tool execution** with typed inputs, resource/filesystem/network caps, deterministic replay for certified subset; non-deterministic outputs remain uncertified | Sandbox isolation, static+dynamic checks, kill switch/revocation, receipts bind inputs/scope; exact certification only for replayable deterministic subset | T9_50 |
| GUIDED is the only autonomy default | **Staged autonomy** L0 suggest → L1 approve → L2 bounded auto → L3 supervised, each opt-in and policy-scoped | 0 unauthorized side effects; expiry/revocation/idempotency; undo/kill switch; action gateway receipts; user-visible budget; prompt-injection/exfiltration tests | T9_50 |
| Passive memory is only storage | **Memory as learning substrate**: verified interaction traces may induce candidate skills/specs/pipelines; promotion/revocation and forgetting/rollback required | Retrieval never certifies; induced artifacts enter only via promotion/compiler contract; poisoning/replay/rollback rejected; trace roots verify offline | T9_49 |
| Artifacts are local files/manifests | **Signed portable capability packages + local registry**: manifest, specs, adapters, verifier refs, policies, licenses, checksums, versioning, install/verify/update/revoke offline | Legacy manifests unchanged; tampered/stale/revoked packages rejected; no host claim outside measured matrix; package never forks certifier | T9_47 |
| Cached hosts ≤1.5B / RTX 3080 | **Measured host matrix** across 135M–7B, CPU/GPU/quantized/edge classes where available; portable manifest and host fingerprint | Report per-host controls and cost envelope separately; no claim outside measured matrix; energy `null` unless measured | T9_47, T9_51 |
| One request/single process/single agent serving | **Concurrent multi-agent/multi-tenant federation serving** with isolation, quotas, delegated authority, handoff receipts, distributed verified cache/packages | 0 cross-tenant leakage; race/tamper/isolation tests; stale/tampered cache rejected; offline verify unchanged; per-request receipts deterministic | T9_51 |
| Local-only trust roots | **Transparency log, gossip, witness, and external anchor propagation** across hosts/orgs with offline-verifiable proofs | Fork/equivocation/rollback/wrong/expired keys rejected; offline verify authoritative; revocation lineage replayable | T9_51 |
| Capabilities/tests are static after release | **Self-bootstrapping flywheel**: verified traces, failures, abstentions, and gap reports generate candidate specs/pipelines/policies/adapters/tests; verifier authority filters before promotion/package/router/memory update | No self-admission; candidate generation uses dev/confirmation traces only; sealed test/OOD splits immutable and hidden; promotion/revocation digest-bound; negative results ledger prevents loop retries; drift/stale invalidation; HOLD never upgrades | T9_45, T9_49, T9_51 |
| Tests/corpora are authored once | **Evidence flywheel**: traces generate regression, metamorphic, differential, and fuzz cases that grow the shared corpus and strengthen future gates | Generated tests never replace independent human oracle or sealed test panels; audit provenance; dedupe; bounded corpus growth; oracle/scoring remains authority | T9_45, T9_49, T9_50, T9_51 |
| Evaluation focused on selected panels | **Multi-domain held-out transfer suite + ablations + structured-domain tasks + longitudinal drift/adversarial monitoring** | Frozen splits, preregistered hypotheses, no benchmark tuning, publish negative results/HOLD, separated evidence classes | T9_46, T9_50, T9_51 |
| Static manifests/registries | **Versioned promotion/migration/revocation lineage** for programs, skills, specs, adapters, packages, and anchors | Legacy v9/v10/v11 manifests/receipts unchanged or migration-tested; rollback/revocation replayable | T9_45, T9_47, T9_51 |

**Never relaxed:** 0 wrong certified exact answers; replay-verified derivation;
dual disagreement/error abstains; evidence-class separation; offline
verification authority; tamper/replay/swap/revocation rejection; dev-only
calibration; no threshold loosening on sealed runs; honest HOLD/non-claims.

### 1.1 Self-bootstrapping flywheel (integrating all components)

The flywheel is not a new certifier or a new runtime; it is the **closed loop
over existing contracts and planned v12 contracts**. It makes every component
feed the next:

```
Seed: v11 sealed artifacts (manifests, cores, skills, pipelines, adapters,
      anchors, actions, memory, cache, evidence)
  │
  ▼
Inner loop (per request):
  intent/task → meta-router → exact core | pipeline | skill | sandboxed tool
             → verifier/dual → typed envelope + receipt + cache
             → memory/trace log + cost/latency/energy signal
  │
  ▼
Outer loop (between episodes; dev/confirmation only):
  trace/failure/abstention/gap mining
    → candidate compiler/induction (spec, pipeline, routing policy, adapter,
       capability package, regression/metamorphic/fuzz test)
    → independent oracle + differential/dual + fuzz + controls
    → promotion ledger: rejected | validated → promoted | revoked | rejected
    → signed package release + registry update
    → meta-router/cache/adapters/memory refreshed
    → harder dev curriculum / shadow A-B evaluation
    → measurable cumulative gain + cost/Pareto improvement
  │
  └──► feeds new traces into the next cycle
```

**Why this is clever integration:** the exact same promotion/compiler contract
that admits a spec (`t9_45`) admits an induced skill (`t9_49`), a package
update (`t9_47`), a composition policy (`t9_48`), or a structured task handler
(`t9_50`). The same signed package/registry distributes every accepted result;
the same meta-router/cache uses it; the same receipt/merkle/anchor stack proves
it; the same scoreboard measures it; the same gate reproduces it offline.
Nothing needs a parallel stack.

**Ratchet rules (automatic under precommitted policy, no self-admission):**
1. Candidate generation may run automatically on dev/confirmation traces;
   admission requires independent oracle/controls/dual/fuzz (or human
   preregistration for new exact cores).
2. Rejected candidates and negative results are recorded digest-bound so the
   loop does not retry them blindly or weaken gates; revocation/rollback is
   first-class.
3. Sealed test/OOD panels are immutable and never read by candidate generation
   or routing/tuning; generated tests strengthen dev/regression only.
4. Every accepted promotion includes tests, provenance, expiry/revocation
   lineage, and rollback proof; stale/tampered entries are invalidated.
5. Every claim remains separated: exact-certified vs statistical-skill; the
   flywheel may increase coverage/reuse/lift but never mislabels statistics.
6. Resource/energy budgets cap each cycle; the meta-router uses measured cost,
   never fabricated energy, and the flywheel can HOLD/stop when marginal gain
   is negative.

**Flywheel metrics:** cumulative promoted capabilities retained; reuse/escalation
rate; time-to-capability; verifier rejection/repair quality; abstention
precision; false-fire/route-steal; cost/latency/energy Pareto per episode;
rollback/revocation correctness; downstream success over episodes with 0 wrong
certified; zero sealed-test contamination.

**Brakes:** key/package revocation, drift/alarm thresholds, budget ceilings,
kill switch, offline verification, and immutable sealed evidence. The flywheel
compounds **verified** capability; it never compounds unverified claims.

---

## 2. Critical-path consolidation and prioritization

**Most functionally impressive critical path:**
`compile (T9_45) → prove on public panels (T9_46) → package + port/adapt
(T9_47) → compose/route by cost (T9_48) → accumulate verified lessons (T9_49)
→ act in structured sandbox (T9_50) → concurrent close + Pareto/demo (T9_51)`.

Work is consolidated so one contract, one package format, and one harness serve
multiple outcomes; speculative frontier work (federation/wild grounding) is
folded into the bounded-agency and close probes instead of consuming standalone
critical-path waves.

| Previous item | Consolidated v12 probe |
|---|---|
| Declarative admission + promotion + task-to-program synthesis | **T9_45** `t9_45_capability_compiler_admission` — contract + compiler + `gsm8k_arith` verifier fixture |
| Public BFCL/τ-bench + multi-domain transfer + learned abstention | **T9_46** `t9_46_public_transfer_abstention` — frozen panels + calibrated restraint |
| Reversible adaptation + cross-host portability + signed packages/registry | **T9_47** `t9_47_portable_packages_adaptation` — package lifecycle + host matrix + opt-in adaptation |
| Composition promotion + cost/latency/energy-aware routing | **T9_48** `t9_48_composition_metarouter` — same panel/control harness + promotion contract |
| Horizon memory/retrieval + verified induction + self-bootstrapping flywheel | **T9_49** `t9_49_flywheel_induction` — multi-episode trace→candidate→verify→promote→package/router loop + revocation/rollback |
| Wild grounding + staged autonomy + sandboxed code/tools + structured domains | **T9_50** `t9_50_bounded_agency_structured_grounding` — one sandboxed task-execution probe |
| Multi-agent/federated serving + trust propagation + final integration | **T9_51** `t9_51_v12_close` — concurrency/tenancy/delegation/witnesses as scale checks inside close |

**Priority order:** T9_45 (contract/compiler unlock) → T9_46 (external proof) →
T9_47 (portable package + adaptation: strongest modest-hardware differentiator)
→ T9_48 (composition/economics) → T9_49 (compounding learning) → T9_50
(bounded agency/structured tasks) → T9_51 close. T9_47/T9_48 may share harness
work after T9_45/T9_46. T9_51 requires all prior probes PASS or explicit HOLD;
HOLD never upgrades to PASS.

**Shared components (no duplicated loops):**
- One promotion/admission/compiler path: new `capability/promotion.py`,
  `capability/compiler.py`, existing `grounding/self_extension.py`.
- One certifier/runtime path: `grounding/cpr.py` + `capability/runtime.py`;
  meta-router extends runtime/pipeline/cache instead of forking a router.
- One package/trust path: new `capability/package.py` reusing `evidence/bundle.py`,
  `capability/signing.py`, `capability/anchors.py`, reproduce-bundle helpers.
- One scoreboard/control/transfer/ablation/Pareto harness: extend existing
  `tools/run_hybrid_program_scoreboard.py`, `tools/t11_data.py`, split hashing,
  TODO8 public skills.
- One trust/action/memory/sandbox stack: `evidence/*`, `capability/signing.py`,
  `capability/anchors.py`, `capability/actions.py`, `capability/cache.py`,
  existing `infer/sandbox.py`/`infer/tools.py`, `WorkbenchService`.
- One flywheel trace/evidence path: runtime/action/memory/cache traces →
  candidate generation (`compiler.py`/`self_extension.py`) → independent
  verification → `promotion.py` → `package.py`/router/memory refresh, with
  rejected/negative ledger and drift/revocation/rollback.
- One gate/report/demo layer: `tools/verify_todo12.py` calls TODO9/TODO10/TODO11
  gates; `tools/make_t12_reports.py` and `tools/run_v12_demo.py` reuse existing
  helpers and reproduce bundles.

---

## 3. Progress and remaining-work map

**Current v12 progress:** drafting only. No wave is implemented or sealed.
README framing refreshed qualitatively for the Capability OS/flywheel direction,
including an expandable-ecosystem opening with trajectory/request-flow diagrams,
evidence and Implemented/Planned tables,
the CORTEX lineage section, and
evidence-class boundaries; no specific v12 results are claimed.

| Wave / probe | Status | Sealed evidence | Intended result |
|---|---|---|---|
| W20 `t9_45_capability_compiler_admission` | PLANNED | — | Promotion/admission contract + task-to-program compiler; `gsm8k_arith` declarative verifier fixture; verifier admits only |
| W21 `t9_46_public_transfer_abstention` | PLANNED | — | Offline BFCL/τ-bench-style + multi-domain transfer panels, ablations, learned abstention/error-probe promotion |
| W22 `t9_47_portable_packages_adaptation` | PLANNED | — | Signed portable capability packages/registry + measured host matrix + opt-in reversible adaptation |
| W23 `t9_48_composition_metarouter` | PLANNED | — | Promoted multi-arm composition + cost/latency/energy-aware meta-router with controls/fallback |
| W24 `t9_49_flywheel_induction` | PLANNED | — | Multi-episode self-bootstrapping flywheel: traces → candidate specs/skills/tests/policies → verifier admission → package/router/memory update → measurable cumulative gain with revocation/rollback |
| W25 `t9_50_bounded_agency_structured_grounding` | PLANNED | — | Staged L0–L3 autonomy + sandboxed structured tools/code + wild-grounding floor + adversarial/privacy tests |
| W26 `t9_51_v12_close` | PLANNED | — | One manifest/runtime across v12 surfaces; real reasoner + concurrent federated serving close; one full self-bootstrapping flywheel cycle from v11 seed packages with cumulative gain/rollback; Pareto/cost/reproduce demo |

**Explicitly deferred beyond v12 (no silent loss):** full new model-backend
implementations (vLLM/Ollama/cloud/Mamba), dashboard polish, external release
README refresh, Genesis from-scratch training, and new exact/declarative cores
beyond the compiler/promotion contract. These stay gated/deferred until
dependencies and preregistrations exist.

---

## 4. Disposition of older tracks and candidate intake

| Candidate / older track | v12 disposition |
|---|---|
| `gsm8k_arith` declarative self-extension + program compiler | **W20 / t9_45** under reusable promotion/admission/compiler contract; verifier-model only, not a from-scratch word-problem solver claim |
| Broader BFCL / τ-bench + multi-domain transfer | **W21 / t9_46** offline-frozen public panels; HOLD allowed if data/controls unavailable |
| Learned abstention / error-probe gate | **W21 / t9_46** same panel + dev-only calibration; sealed TODO6–TODO8 evidence unchanged |
| Reversible host adaptation + portable packages/registry | **W22 / t9_47** conditioned relaxation with bit-identical revert, signed package lifecycle, and measured host matrix |
| Simultaneous multi-skill composition + meta-router | **W23 / t9_48** dedicated promotion; prior TODO8 pair reused only with new preregistration |
| Longer-horizon memory/retrieval + skill induction + self-bootstrapping flywheel | **W24 / t9_49** bounded policy/provenance extension of `capability/actions.py` memory + promotion/compiler/package/router loop with dev-only trace mining, negative ledger, revocation/rollback |
| Wild grounding + staged autonomy + sandboxed code/tools + structured domains | **W25 / t9_50** conditioned relaxation with explicit floor, policy, budget, undo/revocation, sandbox/structured tests |
| Federated / multi-agent / multi-tenant serving + concurrency/Pareto | **W26 / t9_51** concurrency/isolation/delegation/anchors/witnesses as close scale checks; offline verification authoritative |
| Genesis from-scratch training | **Not a capability route**; stays disabled/educational |
| New model backends (vLLM/Ollama/cloud/Mamba) | **Deferred**; reuse thin adapter/tool schema contracts in `capability/adapters.py` when admitted |
| Auto-tuner/profiler/PulseFlow/sweeps | **Optional/experimental**; no tuning claims |
| OS sandbox / escape fuzzing | **Continuous fuzz harness** reused in T9_45, T9_49–T9_51 and all action/memory paths |
| Dashboard polish | **Deferred**; CLI/SDK/HTTP/tool schemas already ship |
| External release README refresh | **Pre-release task** from TODO10 §9 item 4; not a sealed probe |

---

## 5. Architecture and reuse rules

| Layer | Reuse / extend | v12 rule |
|---|---|---|
| Promotion/admission/compiler | new `capability/promotion.py`, `capability/compiler.py`, `grounding/self_extension.py` | One digest-bound candidate/promoted/rejected/revoked ledger; prereg/oracle/control/fuzz digests bound; no self-admission; compiler output replayable; certifier stays separate |
| Manifest/runtime/meta-router | `capability/control_program.py`, `capability/runtime.py`, `capability/pipeline_dag.py`, cache/adapters | Additive optional fields only; omit empty fields so legacy v9/v10/v11 digests stay byte-compatible; routing policy is manifest-bound; no second runtime/certifier |
| Self-extension/induction | `grounding/declarative_core.py`, `capability/reasoner.py`, memory/action trace store | Proposals/induced artifacts enter only via promotion/compiler contract; no self-admission; tamper/rollback/poisoning rejected |
| Capability packages/registry | new `capability/package.py` reusing `evidence/bundle.py`, `capability/signing.py`, `capability/anchors.py`, reproduce bundle | Package = manifest + specs + adapters + verifier refs + policies + licenses + checksums + version; offline install/verify/update/revoke; package never forks certifier |
| Portability/adaptation | runtime host fingerprints, `capability/signing.py`, adapter hooks | Reversible, opt-in, bounded; host diff digest + revert proof; exact cores never depend on adapters; no adaptation without control evidence |
| Scoreboards/panels | existing `run_hybrid_program_scoreboard.py`, `t11_data.py`, split hashing, TODO8 skills | Reuse control/ablation/Pareto matrix; publish exact vs statistical separately; no OOD/test tuning |
| Abstention | `experiments/abstention.py`, error-probe harness, TODO8 skill gates | Dev-only threshold calibration; test split frozen; coverage/abstention precision/false-fire economics |
| Memory/retrieval/induction | `capability/actions.py` (`ProvenanceMemory`), `evidence/merkle.py`, anchors | Retrieval never certifies; trusted memory requires bound receipt; bounded horizon/resources; induced artifacts promoted/revoked with lineage |
| Self-bootstrapping flywheel | runtime/action/memory/cache traces + `compiler.py`/`promotion.py`/`package.py` + meta-router + shared evidence corpus | Dev/confirmation traces only; no self-admission; rejected/negative ledger; sealed test/OOD immutable; live packages/routes/memory refreshed from admitted artifacts; drift/revocation/rollback brakes |
| Agency/sandbox/structured/grounding | `infer/sandbox.py`, `infer/tools.py`, action gateway + wild-grounding path + existing declarative cores | Staged L0–L3 autonomy, policy scope, undo/kill switch, resource caps, injection/exfiltration/privacy tests; structured domains via oracle/dual/fuzz; wild floor; no certified wild output without exact verifier |
| Federation/tenancy/trust | `WorkbenchService`, `capability/cache.py`, `capability/anchors.py`, adapters | Isolated concurrent serving, quotas, delegated authority/handoff receipts, tenant privacy, distributed verified cache/packages, transparency/gossip/witness proofs |
| Close/reproduce | existing reproduce bundle, demo patterns, gates | One final scorecard/Pareto and one-command demo; no manual metrics |

**Extension points enabled after v12:** new cores/specs/domains via
compiler/promotion; new skills/panels via transfer harness; reversible adapters
per host class; new sandboxed tools/policies via action gateway; new
package/registry/memory/federation backends; new transports/trust anchors; no
schema fork required.

---

## 6. Roadmap: Waves 20–26 (probes `t9_45`–`t9_51`)

Wave order is dependency order; T9_47/T9_48 may share harness work after
T9_45/T9_46. Each probe ends in sealed `run.db` + report + preregistration +
integration tests + expected-verdict row + README/plan update in same commit.

| Wave / priority | Probe & artifact | Capability result | Dependencies | Gate (hard) / kill rule | Budget |
|---|---|---|---|---|---|
| **W20 (P0)** Compiler + admission | **T9_45** `t9_45_capability_compiler_admission` | Reusable digest-bound promotion/admission contract + compiler from intent/task to candidate specs/pipelines/routing/policies/adapters; verifier-admitted; `gsm8k_arith` declarative verifier fixture + one compiled composite program; no raw word-problem claim | T9_40 self-extension, T9_37 verifier loop, `gsm8k_arith` incumbent | Human preregistration/precommitted policy; independent oracle + differential/dual/fuzz; compiler candidates cannot self-admit; accepted output digest-bound/replayable; malicious/unsafe specs rejected; existing digests/manifests unchanged; kill on bypass, wrong acceptance, or changed digest | CPU-only, <5 min |
| **W21 (P0)** Public transfer + restraint | **T9_46** `t9_46_public_transfer_abstention` | Offline-cached BFCL-style tool/JSON panel, τ-bench-style multi-turn tool panel, and multi-domain held-out transfer slice with ablations; calibrated abstention/error-probe promotion | T9_41 adapters, T9_38 scoreboard harness, T9_45 contract, cached public data only | Frozen split hashes/licenses/snapshots; controls/ablations; 0 wrong certified; statistical never certified; dev-only threshold calibration; coverage/abstention precision/false-fire/error interception; HOLD with exact metric/boundary if data/controls unavailable; kill on split leak, mislabel, or status drift | CPU + ≤10 min GPU |
| **W22 (P0/P1)** Packages + adaptation | **T9_47** `t9_47_portable_packages_adaptation` | Signed portable capability package/registry (manifest/specs/adapters/verifier refs/policies/licenses/checksums/version) with offline install/verify/update/revoke + measured cross-host/quantized portability + opt-in reversible adaptation | T9_45 contract, T9_38 controls, T9_39 cache, host runner | Package tamper/stale/revoked/wrong-key rejected; bit-identical host revert; host-diff/fingerprint digests bound; 0 wrong certified; exact cores independent of adaptation; legacy manifests unchanged; per-host cost/Pareto reported; no unmeasured host claim; kill on unreverted mutation or wrong certified | CPU + ≤15 min GPU |
| **W23 (P1)** Composition + meta-router | **T9_48** `t9_48_composition_metarouter` | Promoted multi-arm composition + cost/latency/energy-aware meta-router across exact cores/skills/pipelines/cache/adapters; deterministic fallback/one-active default | T9_46 harness, T9_45 contract, T9_47 packages, TODO8 sealed composition pair | Pre-registered controls; effect floor + exact McNemar p < alpha; `net_corrected > 0`; base-right preservation; 0 wrong certified; false-fire/route-steal separate; energy measured or `null`; failed promotion keeps default; kill on host mutation or unverifiable receipt | CPU + ≤15 min GPU |
| **W24 (P1)** Self-bootstrapping flywheel | **T9_49** `t9_49_flywheel_induction` | Multi-episode loop: traces/failures/abstentions/gaps → candidate specs/skills/tests/policies → independent verification → promotion/package/router/memory update; measurable cumulative gain + cost/Pareto improvement; negative ledger; poisoning/rollback/expiry rejection | T9_45 contract/compiler, T9_43 actions/memory, T9_47 packages, T9_48 meta-router, T9_42 anchors, T9_41 DAG | Dev/confirmation traces only; sealed test/OOD immutable and unseen; 0 trusted writes without bound receipt; retrieval never certifies; induced artifacts enter only via verifier authority/promotion; rejected/negative loop retries blocked; cumulative gain verified over episodes; poisoning/replay/rollback/expiry/revocation rejected; trace/rollback proofs offline; bounded cycle budget; kill on self-admission, test leakage, blind retry, or unverifiable rollback | CPU-only, <10 min |
| **W25 (P1/P2)** Bounded agency + structured grounding | **T9_50** `t9_50_bounded_agency_structured_grounding` | Policy-bound staged autonomy L0–L3 + capability-scoped sandboxed code/tool execution + structured tasks (documents/tables/spreadsheets/schema-bound SQL/deterministic code subset) + wild-grounding floor; injection/exfiltration/privacy tests; undo/kill/revocation | T9_43 action gateway, T9_45 contract/compiler, T9_49 memory, existing sandbox/tools/declarative cores | Floor fixed before run; 0 unauthorized actions/side effects; 0 trusted writes without bound receipt; sandbox escape/resource/network/fs/injection tests pass; replay/swap/expiry/revocation rejected; structured-domain oracle/dual/fuzz pass or explicit HOLD boundary; wild output never certified without exact verifier; kill on escape, unauthorized effect, or unsupported certified claim | CPU + ≤5 min GPU (simulated env) |
| **W26 (P1/P2)** v12 close | **T9_51** `t9_51_v12_close` | One manifest/runtime across compiler, packages/adaptation, public panel/abstention, composition/meta-router, memory/induction, bounded agency/structured; **one full self-bootstrapping flywheel cycle from v11 sealed artifacts as seed packages** with reject/promote/reuse/revoke/rollback and cumulative gain/Pareto; real external reasoner close; concurrent isolated multi-agent/multi-tenant serving + transparency/witness checks; reproduce bundle + `run_v12_demo.py` | T9_45–T9_50, real external host runner | External reasoner improves downstream task success over own baseline with 0 wrong certified; all prior PASS or explicit HOLD; flywheel rejects at least one unsafe/unproven candidate, promotes/reuses a verified one, revokes/rolls back bit-identically, and shows measured episode-over-episode gain with 0 sealed-test leakage; prior artifacts verify offline; concurrent isolation/0 cross-tenant leakage/unauthorized delegation; stale/tampered cache/package rejected; anchor/witness/fork/rollback rejected; cost/Pareto reported or `null`; one-command demo reproduces; kill on wrong certified, unverifiable artifact, isolation break, leakage, or unreproducible headline | CPU + ≤10 min GPU |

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

**W22:** preregister package format/versioning/license fields, host matrix,
adapter class/parameter budget, adaptation corpus/controls, weight-diff/revert
proof, and cost/energy fields. Exact certification/offline verification must
pass with and without adapters; no host claim outside measured matrix.

**W23–W24:** preregister controls, effect floor, alpha, seeds, calibration/test
splits, objective/weights for cost/latency/energy routing, memory horizon/bounds,
policy scope, poisoning corpus, induction criteria, forgetting/rollback rules,
flywheel episode count, candidate-generation sources (dev/confirmation only),
negative-ledger policy, cumulative-gain/Pareto threshold, sealed-test isolation
checks, and rollback/revocation proofs. Failed promotion preserves one-active
default; failed or negative flywheel candidates are recorded digest-bound.

**W25–W26:** preregister wild-grounding floor, autonomy levels/policy scope,
sandbox caps/escape corpus, injection/exfiltration/privacy tests, structured
oracle/dual/fuzz corpora, tenancy/quota model, delegation/handoff rules,
trust-root/witness setup, undo/kill-switch tests, close panel, ablation/Pareto
fields before runs. HOLD is valid and must name exact metric/boundary. Close
cannot upgrade a prior HOLD to PASS.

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
digest, trainable %, revert proof, per-host measurements), agency/structured/
grounding (autonomy level, policy/expiry/revocation, sandbox caps, action
receipts, structured oracle/dual/fuzz coverage, wild floor), federation
(tenant/handoff/delegation receipts, isolation tests, witness/anchor proofs),
flywheel (`episode_index`, trace/candidate provenance, negative-ledger ref,
reuse/escalation count, cumulative capability/cost delta, shadow/A-B result,
test-isolation proof, rollback/revocation receipt), and Pareto/cost metrics.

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
python tools/run_capability_compiler_admission.py --output artifacts/todo9/t9_45_capability_compiler_admission
python tools/run_public_transfer_abstention.py --output artifacts/todo9/t9_46_public_transfer_abstention
python tools/run_portable_packages_adaptation.py --output artifacts/todo9/t9_47_portable_packages_adaptation
python tools/run_composition_metarouter.py --output artifacts/todo9/t9_48_composition_metarouter
python tools/run_flywheel_induction.py --output artifacts/todo9/t9_49_flywheel_induction
python tools/run_bounded_agency_structured_grounding.py --output artifacts/todo9/t9_50_bounded_agency_structured_grounding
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
5. Plan §8/§9 + README updated in same commit for user-facing changes.
6. TODO9/TODO10/TODO11/TODO12 gates, `prove`, `verify_artifacts.py`, pytest, and
   `defect_check` all PASS; no sealed verdict changed.
7. Honest boundaries and non-claims published.

**v12 close (`T9_51`) succeeds when:**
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
- The self-bootstrapping flywheel demonstrates one full cycle from v11 seed
  packages: unsafe/unproven candidate rejected and recorded, verified candidate
  promoted/packaged/reused, cumulative capability and cost/Pareto gain measured
  over episodes, revocation/rollback restores prior state, and sealed tests
  remain leak-free.
- Signed packages install/verify/update/revoke offline; reversible adaptation
  has bit-identical revert, host-diff receipts, and measured portability.
- Bounded agency enforces staged policy/budget/undo/revocation with 0
  unauthorized effects and passing sandbox/injection/privacy tests; structured
  domains pass or HOLD with exact boundary; wild grounding has PASS/FAIL/HOLD.
- Concurrent multi-agent/multi-tenant serving has 0 cross-tenant leakage or
  unauthorized delegation, isolated concurrent proofs, and offline-verifiable
  anchors/witnesses.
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
   tests and `tools/run_capability_compiler_admission.py`; do not touch sealed
   `gsm8k_arith` behavior/digest or legacy manifests.
4. Seal `artifacts/todo9/t9_45_capability_compiler_admission/`, generate Markdown
   report, add `tools/verify_todo12.py`, and update this plan + README in same
   commit.
5. Then reuse the promotion/compiler/package/panel harness for T9_46/T9_47/T9_48,
   run T9_49 flywheel induction on dev/confirmation traces (negative-ledger and
   no-test-leak gates), T9_50 (structured HOLD allowed), then T9_51 close with
   one full flywheel cycle from v11 seed packages. Run the full gate baseline
   after every probe; HOLD is valid.
