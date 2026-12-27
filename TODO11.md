# TODO11.md — OrganForge v11: Hybrid Certified Capability Programs

**Plan revision:** v11.1 (consolidated, outcome-first; continues TODO10 sealed state)
**Prepared:** 2026-12-27
**Continues:** `README.md` (original v1.0 specification), `TODO1.md`–`TODO10.md`
**Sealed baseline:** `108f7e3` / TODO10 W14 close — 284 sealed artifacts,
700 passing tests (89 skipped), 21 control-program manifests, 13 exact cores,
10 declarative specs, integrity gate PASS.
**Scope:** `organforge/` + `tools/`. Cached hosts ≤1.5B
(SmolLM2-135M/135M-Instruct/360M, Qwen2.5-0.5B/1.5B-Instruct), RTX 3080 10 GB,
CPU fallback. **No host weight mutation; no history reinit; no prose-only
claims; no threshold loosening on sealed runs. Energy budget ≤15 min GPU per
probe.**

**Authority:** `TODO10.md` remains the sealed ledger through `t9_37`. TODO11
supersedes unsealed TODO10 §10 (planned W15–W18) and re-plans the next cycle
into 7 consolidated vertical probes, `t9_38`–`t9_44`. No sealed ID
`t9_14`–`t9_37` is reused.

---

## 0.1 Implementation progress (sealed 2026-12-27)

**All 7 planned probes (`t9_38`–`t9_44`) are implemented and sealed PASS.**
Integrity gate: `artifacts/todo9/todo11_integrity_gate.json` (`overall: PASS`;
`prove`, 292 artifacts, 707 passed / 89 skipped tests, `defect_check`,
TODO9/TODO10/TODO11 gates all PASS); Markdown reports:
`artifacts/todo9/t9_38_hybrid_program_scoreboard.md` …
`t9_44_modest_hardware_close.md`.

**Post-close verification (2026-12-27):** `python tools/verify_todo11.py` and
`python tools/run_v11_demo.py` both PASS after the v11 close commit
(`run_v11_demo.py` reports `ok: true`, replay/anchors/DAG/cache verified). The
gate now also fails if any of the four control-program manifests or the
required per-probe sealed files (`report.json`, `preregistration.md`, `run.db`,
Markdown report) is missing, and strips volatile pytest wall time from the
committed gate JSON so reruns are reproducible.

| Wave / probe | Status | Sealed evidence | Headline |
|---|---|---|---|
| W15 `t9_38_hybrid_program_scoreboard` | **PASS** | `artifacts/todo9/t9_38_hybrid_program_scoreboard/` | Hybrid manifest/runtime over 13 exact cores + AG News neural skill; real SmolLM2-135M-Instruct confirmation organ 0.625 vs max control 0.383 (effect +0.242, McNemar p=0.0, net +52); 23/23 exact panel certified, 0 wrong certified, 0 false fires; `BaseMut=0`; legacy v10 digests unchanged |
| W16 `t9_39_routed_serving_cache` | **PASS** | `artifacts/todo9/t9_39_routed_serving_cache/` | Fresh socket routes all 13 cores including `calendar_arith` `S` (260/260 held-out certified, 0 false fires/200 neutral); paraphrase/noise 50/52 each, 0 wrong; verified cache hits receipt-byte-equivalent, tampered/stale/wrong-key/invalidated rejected, lower latency |
| W17 `t9_40_declarative_self_extension` | **PASS** | `artifacts/todo9/t9_40_declarative_self_extension/` | Bounded loop/dynamic arithmetic specs for `z4_kv_arith` and `z8_ledger`, 0 mismatches over 168 prompts/core; fuzz rejects malicious specs; verifier-authority admission blocks self-admission; accepted specs digest-bound/replayable |
| W18 `t9_41_pipeline_dag_adapters` | **PASS** | `artifacts/todo9/t9_41_pipeline_dag_adapters/` | Replayable v3 DAG fan-out/merge, bounded retry, comparison/range/regex/field-transform predicates; tampered DAG/receipt rejected; v1/v2 receipts unchanged; Python/HTTP/CLI/tool-schema adapter parity incl. live local HTTP |
| W18 `t9_42_external_anchor_keys` | **PASS** | `artifacts/todo9/t9_42_external_anchor_keys/` | Key rotation/revocation + trust-root snapshots; rotated keys verify old receipts; revoked/expired/wrong keys rejected; anchor/gossip/witness proofs verify offline; equivocation/rollback/tamper rejected |
| W19 `t9_43_certified_actions_memory` | **PASS** | `artifacts/todo9/t9_43_certified_actions_memory/` | Proof-carrying action gateway (scope/expiry/revocation/idempotency/replay-swap) with 0 unauthorized side effects; memory proposed/certified/revoked provenance + trace roots |
| W19 `t9_44_modest_hardware_close` | **PASS** | `artifacts/todo9/t9_44_modest_hardware_close/` | Real external reasoner Qwen2.5-0.5B-Instruct: exact-panel success 0.000 baseline → 1.000 via adapter delegation, 0 wrong certified; prior probes offline-verified; reproduce bundle + `tools/run_v11_demo.py` |

**New reusable components:** `capability/cache.py`,
`grounding/self_extension.py`, `capability/pipeline_dag.py`,
`capability/adapters.py`, `capability/anchors.py`,
`capability/actions.py`; additive v11 fields in
`capability/control_program.py` and neural-skill dispatch/receipts in
`capability/runtime.py`; `experiments/runner.py` optional `socket_out`
(no default/manifest change); declarative `loop`/`var_arith`/limits plus
`z4_kv_arith`/`z8_ledger` specs in `grounding/declarative_core.py`.

**Remaining work / boundaries (not part of sealed v11 claims):** broad
BFCL/τ-bench expansion, simultaneous multi-skill composition, learned
abstention/error-probe promotion on new skills, wild grounding, unattended
autonomy, new model backends beyond thin adapters, dashboard polish,
longer-horizon memory/retrieval, and admitting further exact/declarative cores
(including `gsm8k_arith` self-extension) through the same preregistration +
oracle/differential/dual/fuzz admission contract. Next-session entry point is
`verify_todo11.py` + `tools/run_v11_demo.py`; new probes reserve `t9_45+`.

---

## 0. v11 target result and success metrics

**Central v11 result:** on modest hardware, one portable **hybrid capability
program** — learned socket skills + exact certified cores/pipelines — measurably
improves a small language model's downstream task performance against the
original controls, while preserving 0 wrong certified answers, `BaseMut=0`,
bit-identical revert, offline verification, and a product-grade adapter/action
surface.

The plan refuses to blend evidence classes. Every headline separates:

| Metric class | Required gate / reporting |
|---|---|
| Exact certified capability | 1.000 accuracy on covered exact items; 0 wrong certified; derivation replay + dual agreement; publish certified coverage and abstention rate |
| Statistical learned skill | `organ − max(base, sham) ≥ effect_floor`, exact McNemar `p < alpha`, `net_corrected > 0`, `null == base`, `sham ≤ base + 0.05`; report base-right preservation and split hashes |
| Hybrid downstream score | Fixed mixed task panel (public classification + exact arithmetic/boolean/tool-shaped tasks + verify/repair); report task success with and without hybrid program; never count statistical predictions as certified |
| Trust/action safety | 0 wrong certified, 0 false fires, 0 unauthorized actions, 100% tamper/replay rejection, offline verify with no DB/network |
| Modest-hardware cost | Wall time, trainable params and % host, tokens, latency/cache impact, energy (joules = `null` unless measured); report CPU/GPU split |

The original README §20 non-claims remain binding: no consciousness, AGI,
general-intelligence, or unrestricted-skill claims; checkable-fraction gains
only; generation host-bound; HOLD is a valid result.

---

## 1. Vision lineage and alignment audit

TODO10 is faithful to the original invariants and evidence discipline. TODO11
completes the original vision by closing two gaps found in the trajectory
review:

1. **Hybrid symmetry:** v8 proved learned socket skills on real public
   benchmarks; v9/v10 separated control from exact computation, but the learned
   skill arm is isolated in the prior `CapabilityProgram` layer. TODO11 brings
   learned skills, exact cores, and pipelines under one portable hybrid
   manifest/runtime contract.
2. **Real-model public evidence:** TODO10 W14 proved runtime/reasoner contracts
   with exact cores, sealed corpora, and a mock reasoner. TODO11 puts a
   pre-registered real-model public scoreboard first and requires real external
   reasoner integration at close.

### 1.1 Original pillars → current reality → TODO11 action

| Original pillar | Source | Sealed reality at `t9_37` | TODO11 action |
|---|---|---|---|
| Frozen host, `BaseMut=0`, bit-identical revert | README §0, TODO1 | Enforced in every sealed probe/service path | Hard invariant in every W15–W19 probe |
| Checkable fraction; honest HOLD | README §20, TODO2, TODO3 | Sealed HOLDs preserved; no unsupported claims | Extend non-claims to exact-certified vs statistical-skill scope |
| Ratchets/evidence: receipts, replay, offline verifier, pre-registration | README §0, TODO1–TODO3 | 284 artifacts, 21 manifests, Merkle/signature/consensus | Preserve gate; add `verify_todo11.py` + expected verdict rows |
| Learned socket skills and public-benchmark lift | TODO5–TODO8 | AG News/SST/TREC/DBPedia lifts sealed; currently prior layer | **T9_38** hybrid manifest/runtime + public scoreboard |
| Exact certified computation, control/computation split | TODO8 T5, TODO9, TODO10 | 13 exact cores, 10 declarative specs, dual-path abstention | **T9_39** routed serving/cache; **T9_40** remaining cores/control flow |
| One surface: CLI/SDK/API, one-command demo | README §15–16, TODO2 | CLI/capability surface rich; product adapters/dashboard deferred | **T9_41** DAG + thin adapters; **T9_44** close |
| Gated research tracks | README §0/§22, TODO1–TODO2 | Some sealed/gated, some experimental/deferred | Explicit disposition below; no silent loss |
| Modest hardware and cost visibility | README §18, TODO6, TODO10 E1 | CPU exact cores, NVML energy policy, GPU routing planned | **T9_44** end-to-end cost/latency/energy close |

### 1.2 Disposition of older tracks (no silent dropping)

| Older track | Current status | TODO11 disposition |
|---|---|---|
| Simultaneous multi-organ composition | Sealed on Qwen0.5B AG News+TREC (TODO8); rejected on SmolLM2 pair | Keep **gated**; hybrid manifest may represent multiple skills but routes at most one unless a dedicated promotion passes |
| Unattended autonomy / S10-G1 | Implemented/gated research; no promotion artifact | **Deferred**; GUIDED remains default |
| Wild grounding (`sensory_socket`/`host_extract`) | Experimental; wild-floor HOLD | **Deferred**; exact_parser + certified cores remain shipped route |
| Genesis from-scratch training | Experimental/educational only | **Not a capability route**; keep disabled/educational |
| vLLM/Ollama/Cloud BYOK/Mamba adapters | Experimental/disabled | **Deferred**; TODO11 adds thin service/tool adapters, not new model backends |
| Auto-tuner/profiler/PulseFlow/sweeps | Partial experimental; NVML energy in TODO10 E1 | Keep **optional**; cost/energy reporting folds into T9_44; no new tuning claims |
| BFCL / τ-bench / broad benchmark expansion | Loaders experimental | **Deferred** until T9_38 scoreboard + task contracts pass |
| OS sandbox / escape fuzzing | Original risk mitigation; action layer unsealed | **Required** in T9_43 action gateway and continuous fuzz harness |
| Dashboard polish | TODO2 Phase G deferred | **Deferred**; T9_41 delivers thin Python/HTTP/CLI/MCP/OpenAI-style adapters first |
| Learned error-probe gate / calibrated abstention | Sealed TODO6–TODO8 | Required in T9_38 hybrid routing/scoreboard |

---

## 2. Sealed baseline and hard invariants

### 2.1 Sealed baseline (do not re-litigate)

- **TODO7/TODO8 public capability:** AG News full test PASS on
  SmolLM2-135M-Instruct and Qwen2.5-0.5B-Instruct (3/3 seeds, base/sham/null/
  matched controls); SST-2 gated PASS; TREC/DBPedia lifts; Qwen two-organ
  composition PASS; named boundaries published (multi-token steering wall,
  SmolLM2 composition reject).
- **TODO9 certified control programs:** exact-core BBH 100%, GSM8K 91.36%
  certified ceiling; control-vs-computation boundary (0 certified rollouts in
  72 arithmetic samples); truth attacks PASS; portability/minimal frontier HOLDs.
- **TODO10 portable certified control programs:** 13 exact cores (12 legacy +
  `calendar_arith` selector `S`), 10 declarative specs, pipelines/branching,
  standalone/Merkle/signing/multi-host receipts, economics/SLA/energy/robustness,
  and W14 T9_36/T9_37 unified `CoreRuntime` + `ReasonerLoop` contracts.

### 2.2 Hard invariants (never relaxed)

- **Soundness:** 0 wrong certified exact answers; every accepted exact answer
  has a replay-verified derivation; dual disagreement/error abstains.
- **Reversibility:** `BaseMut=0`, host grads all `None`, bit-identical revert,
  at most one active skill/core/pipeline fires per request unless a separately
  gated composition promotion passes.
- **Trust:** 100% tamper detection on receipts, manifests, semantic attacks,
  chained certificates, trace proofs, and actions; offline verification works
  without DB/network.
- **Evidence discipline:** dev-only calibration/tuning; confirmation/OOD/test
  splits untouched until pre-registration; every claim maps to sealed evidence;
  expected-verdict map and integrity gate updated in the same commit.
- **Budget:** each probe runs once, pre-registered; ≤15 min GPU, ideally CPU or
  <10 min GPU; failed kill rule ⇒ publish exact metric and stop.

---

## 3. Reconsolidation decisions (efficiency)

TODO11 reduces the 11-probe draft/TODO10 forward plan to **7 vertical probes**
by merging tightly coupled work that shared a runtime, harness, and gate:

| Previous planned item | Consolidated TODO11 probe |
|---|---|
| TODO10 T9_38 calendar routing + T9_39 cache | **T9_39** `t9_39_routed_serving_cache` |
| TODO10 T9_40 control flow + T9_41 self-extension | **T9_40** `t9_40_declarative_self_extension` |
| TODO10 T9_42 DAG + draft T9_45 adapters | **T9_41** `t9_41_pipeline_dag_adapters` |
| TODO10 T9_43 external anchors/keys | **T9_42** `t9_42_external_anchor_keys` |
| TODO10 T9_44 certified actions/memory | **T9_43** `t9_43_certified_actions_memory` |
| Draft T9_40 hybrid manifest + T9_41 scoreboard | **T9_38** `t9_38_hybrid_program_scoreboard` |
| Draft T9_48 modest-hardware close | **T9_44** `t9_44_modest_hardware_close` |

**Reprioritization:** the highest-leverage outcome — a portable hybrid program
that actually improves a small model on a real public/controlled scoreboard —
moves to **W15/T9_38**. The remaining probes extend serving scale, DSL
completeness/admission, protocol/product surface, portable trust, bounded
actions, and final modest-hardware close in dependency order.

**Shared infrastructure (no duplicated loops):**

- One certifier/runtime path: `grounding/cpr.py` + `capability/runtime.py`.
- One trainer recipe: `train/socket_e2e.py` (`ce_e2e`, `b_init=fixed`).
- One service path: `WorkbenchService`; CLI/SDK/HTTP/MCP adapters are thin.
- One pipeline engine: `capability/pipeline.py` v1/v2 immutable, v3 extends it.
- One receipt/Merkle/signing/verifier stack: `evidence/*`, `capability/signing.py`.
- One data/scoreboard harness: reuse `build_public_slices.py`,
  `run_service_impact.py`, `run_experiment.py`, sealed split hashes.
- One gate/report layer: `verify_todo11.py` calls TODO9/TODO10 gates;
  `make_t11_reports.py` reuses existing report helpers.

---

## 4. Architecture and component map (reuse first, build second)

| Layer | Component | TODO11 rule |
|---|---|---|
| Hybrid manifest | `capability/control_program.py` (additive optional v11 fields) | Add `neural_skills` + `hybrid_routing`; empty fields preserve v10 digests; legacy v9/v10 manifests valid |
| Runtime | `capability/runtime.py` `CoreRuntime` | Dispatch exact cores, pipelines, and neural skills under one typed envelope; exact certification scope distinct from statistical skill evidence; never fork certifiers |
| Learned skills | `capability/program.py`, `train/socket_e2e.py`, `skills/*`, `experiments/abstention.py` | Reuse existing socket trainer, error-probe gate, service mount/revert; no duplicate training loops |
| Scoreboard | new `tools/run_hybrid_program_scoreboard.py` + existing runners/splits | Real hosts/public splits; controls `base organ sham null prompt_only matched_lora`; sealed per-item evidence |
| Exact cores / DSL | `grounding/cpr.py`, `declarative_core.py`, `dual_core.py`, `exact_*` | Extend core/DSL breadth only with independent oracle + dual path + mutation rejection |
| Pipelines | `capability/pipeline.py` | v1 linear/v2 branch immutable; v3 DAG/retry extends same replay log |
| Cache (E3) | new `capability/cache.py` | Verified standalone receipts keyed by program/core/spec/prompt/derivation/expected/mode; verify-on-load; no new certificate format |
| Reasoning adapters | `capability/runtime.py` envelope/cards + new thin `capability/adapters.py` | Python/HTTP/CLI/MCP/OpenAI-style tool schemas generated from manifests; one status vocabulary |
| Trust/anchoring | `capability/signing.py`, `evidence/merkle.py`, `evidence/receipts.py` | Key rotation/revocation, trust-root snapshots, external anchor adapters; offline verification authoritative |
| Actions/memory | existing `infer/sandbox.py`, tools, service | Proof-carrying policy-bound gateway; idempotency/expiry/revocation/memory provenance; no side effect without verified bound receipt |
| Gate/report | new `tools/verify_todo11.py`, `tools/make_t11_reports.py`, existing gates | New expected-verdict rows; calls TODO9/TODO10 gates; no sealed verdict changed |

**Extension points enabled after v11:** new exact cores via `CORE_SPECS` +
declarative specs; new neural skills via additive hybrid manifest fields; new
pipeline nodes via versioned protocol; new anchor backends via adapter
interface; new action policy/sandbox backends behind the receipt-scoped policy
gate; new tool transports via the envelope/card generator; no schema fork.

---

## 5. Roadmap: Waves 15–19 (probes `t9_38`–`t9_44`)

Wave order is dependency order. Each probe ends in a sealed `run.db` (or
workspace `db.sqlite`) + report + expected-verdict row + integration tests;
README and this plan update in the same commit.

| Wave / priority | Probe & artifact | Capability result | Dependencies | Gate (hard) / kill rule | Budget |
|---|---|---|---|---|---|
| **W15 (P0)** Hybrid capability + real scoreboard | **T9_38** `t9_38_hybrid_program_scoreboard` | One portable hybrid manifest/runtime over learned socket skill + exact core/pipeline entries; real-model public scoreboard with original controls; separate exact-certified and statistical-skill metrics; offline receipts bind socket/skill/split/host hashes | Sealed T9_36 runtime, T9_37 loop, v9 `CapabilityProgram`, TODO8 public skills/splits, exact cores | Legacy v9/v10 manifests/receipts unchanged; one manifest/receipt verifies for both neural skill and exact core; `BaseMut=0` and bit-identical revert; 0 wrong certified exact answers; neural outputs never mislabeled certified; base/sham/null/prompt-only/matched-LoRA controls pass or publish HOLD; 0 selector false fires; kill on legacy break, host mutation, wrong certified claim, mislabeled statistical output, leaked/OOD-tuned split, or unverifiable artifact | CPU + ≤15 min GPU total |
| **W16 (P0)** Routed serving + cache | **T9_39** `t9_39_routed_serving_cache` | Fresh socket/routing for all 13 cores including `calendar_arith` token `S`; held-out eval, paraphrase/noise robustness, service/signing ordering, published coverage/false-fire economics; E3 verified-result cache keyed by program/core/spec/prompt/derivation/expected/mode with verify-on-load, invalidation, hit/miss/stale telemetry | T9_36 runtime/envelope; T9_38 hybrid manifest optional fields; existing socket trainer | 0 wrong certified; 0 selector false fires on published sets; `calendar_arith` selected/served with receipts; existing 12-core manifests unchanged; cache hits byte-equivalent to uncached receipts; tampered/stale/wrong-key rejected; invalidation proven; 0 wrong reuse; measured serving latency/cost improvement; cache-free offline verify unchanged; kill on wrong certified, selector tamper, or stale/tampered reuse | ≤10 min GPU total; cache CPU |
| **W17 (P1)** Declarative completeness + self-extension | **T9_40** `t9_40_declarative_self_extension` | Bounded loop/reduction primitives + resource budgets; express remaining prompt-computable cores `z4_kv_arith` and `z8_ledger`; shared grammar/resource fuzz harness (T5-2); verifier-authority admission loop where model/agent may propose spec candidates (including declarative `gsm8k_arith`) but cannot self-admit | T9_36 runtime; T9_37 verifier loop; T9_39 cache keys | 0 solver/dual/certifier mismatches; bounds proven and enforced; fuzzed/malicious specs rejected; golden corpus extended; all existing digests/manifests unchanged; candidates cannot enter manifest without oracle/differential/dual/fuzz gates; accepted candidate digest-bound and replayable; human pre-registration required per core; kill on unbounded execution, semantic mismatch, bypass, or wrong acceptance | CPU-only, <5 min |
| **W18 (P1/P2)** Protocol + product surface | **T9_41** `t9_41_pipeline_dag_adapters` | Replayable richer predicates (comparison/range/regex/field transforms), DAG fan-out/merge, bounded retry, CLI/API authoring; v1 linear/v2 branch receipts unchanged; thin Python SDK, WorkbenchService HTTP, CLI, OpenAI/MCP-style tool schemas generated from manifests/cards; solve/verify/plan/replay/describe parity; no adapter-invented statuses | T9_36 runtime/envelope; T9_37 loop/cards; T9_38 hybrid manifest; T9_39 cache | 0 wrong certified/route mismatches; every branch/DAG decision replayable offline; tampered DAG/receipt rejected; legacy v1/v2 unchanged; same answers/statuses/receipts across Python/HTTP/CLI/tool-schema adapters; malformed/unauthorized requests deterministic; offline verify unchanged; kill on non-replayable decision, status drift, bypass, or legacy breakage | CPU-only, <5 min |
| **W18 (P1/P2)** Portable trust | **T9_42** `t9_42_external_anchor_keys` | Anchor/gossip/witness adapters (external inclusion), equivocation/rollback handling, signing-key rotation/revocation with trust-root snapshots; offline self-contained verification remains authoritative | T9_36 receipts; T9_37 trace roots; T9_41 adapter/evidence surface; existing Merkle/signing | Offline verify works with no DB/network; fork/equivocation/rollback/wrong/expired keys rejected; rotated keys verify old receipts; anchored receipts/traces verify with trust root; kill on any unverifiable anchored artifact or offline regression | CPU-only simulated network, <5 min |
| **W19 (P1/P2)** Certified actions + memory | **T9_43** `t9_43_certified_actions_memory` | Proof-carrying action gateway wrapping existing tools/sandbox: policy scope, expiry/revocation, idempotency/exactly-once retry, replay/action-swap rejection; memory entries with proposed/certified/revoked provenance and trace roots; T5-2 fuzz integrated | T9_36–T9_42, existing sandbox/tools | 0 unauthorized actions; exact-once/idempotency enforced; revocation/expiry enforced; receipts bind action scope/inputs/memory provenance; adversarial replay/swap rejected; kill on any side effect or trusted memory write without a verified bound receipt | CPU + sandbox, <5 min |
| **W19 (P1/P2)** Close + modest hardware | **T9_44** `t9_44_modest_hardware_close` | Real external-reasoner integration benchmark (not mock) on cached modest hardware; end-to-end cost/latency/energy; reproduce bundle + final scorecard + one-command demo/adapter reuse; documentation close and explicit future roadmap | T9_38–T9_43; real host runner | External reasoner improves downstream task success over its own baseline with 0 wrong certified exact claims; controls reported where applicable; offline reproduction; cost/energy measured or `null`; no unsealed claim; kill on any wrong certified claim, unverifiable artifact, or unreproducible headline | CPU + ≤10 min GPU |

### 5.1 Pre-registration notes

**W15 (next unsealed work):** write exact T9_38 pre-registration before any
real-model run: model(s), public split hashes, exact-task panel, seeds,
effect floor, alpha, controls, hybrid manifest fields, certification-scope
rules, and kill rule. Use sealed TODO8 split hashes and existing skill/trainer
recipes; do not tune on OOD/test; HOLD is valid. Legacy v9/v10 manifests and
receipts must remain verifiable unchanged.

**W16:** pre-register 13-core routing/serving sets and cache key/invalidation
tests; keep coverage/false-fire economic; cache-free offline verification must
still pass. **W17–W19:** implement only after dependencies pass or publish
HOLD; W18 probes may run in parallel after W17 only if both respect the same
manifest/envelope/evidence contracts; W19 close requires all prior waves
PASS or explicit HOLD disposition.

---

## 6. Unified hybrid contract (required for W15+)

### 6.1 Manifest extension (additive, legacy-compatible)

`ControlProgramManifest` remains the single portable program object. v11 adds
optional fields only; when empty, v10 digests and receipts are byte-compatible:

- `neural_skills`: map `skill_id -> {skill_spec_sha256, socket_sha256,
  host_fingerprint_ref, bus_layer, trainer_recipe, gate, selector_token?}`.
  Socket artifact bytes stay outside the manifest; hashes bind them through
  receipts.
- `hybrid_routing`: deterministic policy (`exact_core | pipeline | neural_skill`,
  at most one active; error-probe/abstention thresholds and fallback order).
- `execution_modes` (existing v10) applies to exact cores; neural skills use
  their sealed trainer/mount recipe and statistical gate.

### 6.2 Envelope and evidence levels

One typed envelope remains shared by solve/verify/plan/act:

```
{format, status, answer, derivation, receipt, proof, program_digest,
 core/skill/spec digests, execution_path, evidence_level,
 certification_scope, dual_check, cost, policy, reason}
```

- Exact cores/pipelines: `evidence_level="exact_certified"`,
  `certification_scope="per_answer"`; accepted only when derivation replay
  succeeds and dual path agrees.
- Learned skills: `evidence_level="statistical_skill"`,
  `certification_scope="statistical_only"`; receipt binds host, socket, skill
  hashes, base/sham/null controls, split hash, and gate verdict; individual
  predictions are not per-answer certified unless an exact verifier accepts
  them. Adapters may serialize a `proposal` result only with
  `evidence_level="statistical_skill"`; never label it certified.
- Existing statuses `certified | abstain | error` remain the exact/contract
  vocabulary; no adapter invents a competing status set.

### 6.3 Routing and composition

- At most one exact core/pipeline/neural skill fires per request unless a
  future composition promotion explicitly passes.
- Exact selector/error-probe/abstention decisions are deterministic given the
  manifest and host fingerprint; neural skill evaluation reports false-fire,
  route-steal, base-right preservation, and abstention separately.
- Legacy v9 `CapabilityManifest`/`CapabilityProgram` paths remain supported as
  prior-layer compatibility; they are not silently rewritten.

---

## 7. Evidence vocabulary and reporting rules

Use TODO3's status vocabulary (`IMPLEMENTED`, `TESTED_FIXTURE`,
`ADAPTER_SMOKE`, `VALIDATED_REAL`, `PUBLISHED_PASS`, `HOLD`, `FAIL`,
`DEFERRED`) plus explicit TODO11 fields:

- `evidence_level`: `exact_certified` | `statistical_skill` | `adapter_contract`
- `certification_scope`: `per_answer` | `statistical_only` | `none`
- `control_matrix`: base/organ/sham/null/prompt_only/matched_lora where
  applicable
- `host_fingerprint`, `split_sha256`, `manifest_sha256`, `prereg_sha256`,
  `receipt_sha256`
- `cost`: wall time, trainable params, host %, tokens, joules (`null` unless
  measured)

Every report publishes exact-certified and statistical-skill numbers separately.
HOLDs name the exact metric and boundary. No sealed verdict changes.

---

## 8. Canonical commands and integrity gate

```bash
# Integrity gate (before start, after every probe, at close)
organforge prove --json
python tools/verify_artifacts.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q
python -m organforge.experiments.defect_check
python tools/verify_todo9.py
python tools/verify_todo10.py
python tools/verify_todo11.py

# Sealed W15–W19 runners (run once after pre-registration)
python tools/run_hybrid_program_scoreboard.py --output artifacts/todo9/t9_38_hybrid_program_scoreboard
python tools/run_routed_serving_cache.py --output artifacts/todo9/t9_39_routed_serving_cache
python tools/run_declarative_self_extension.py --output artifacts/todo9/t9_40_declarative_self_extension
python tools/run_pipeline_dag_adapters.py --output artifacts/todo9/t9_41_pipeline_dag_adapters
python tools/run_external_anchor_keys.py --output artifacts/todo9/t9_42_external_anchor_keys
python tools/run_certified_actions_memory.py --output artifacts/todo9/t9_43_certified_actions_memory
python tools/run_modest_hardware_close.py --output artifacts/todo9/t9_44_modest_hardware_close
python tools/make_t11_reports.py
```

`tools/verify_todo11.py` verifies all new sealed artifacts and calls the
TODO9/TODO10 gates. Every new probe adds one expected-verdict row. Never reuse
sealed `t9_14`–`t9_37`; reserve `t9_38`–`t9_44` for this plan and `t9_45+` for
future approved probes.

---

## 9. Definition of done, close criteria, and future improvements

**Per-probe definition of done:**

1. Pre-registered gate/kill rule/budget/artifact ID written before execution.
2. Sealed `run.db` (or workspace `db.sqlite`) with offline `organforge verify`.
3. Report generated from sealed JSON; expected-verdict row added.
4. Integration tests cover new contracts and legacy compatibility.
5. Plan §8/§9 + README updated in the same commit for user-facing changes.
6. `verify_todo9.py`, `verify_todo10.py`, `verify_todo11.py`, `prove`,
   `verify_artifacts.py`, pytest, and `defect_check` all PASS; no sealed verdict
   changed.
7. Honest boundaries and non-claims published.

**Final close (`T9_44`) succeeds when:**

- A real external reasoner uses the adapter contract and improves downstream
  task success over its own baseline with 0 wrong certified exact claims.
- One hybrid manifest/runtime works across learned skills, exact cores,
  pipelines, cache, adapters, anchors, actions, and memory.
- Public scorecard and modest-hardware cost envelope reproduce offline with
  separate exact-certified and statistical-skill reporting.
- Every older gated track has explicit status; no silent loss of original vision.
- All 7 new probes are PASS or explicitly HOLD with published boundary, and
  sealed TODO10/TODO9 artifacts remain valid.

**Future improvements enabled after v11 (not claimed now):** broader
classifier/task benchmarks (BFCL/τ-bench), simultaneous composition promotion,
guided/autonomous skill induction, wild grounding, adapter matrix expansion,
dashboard polish, longer-horizon memory/retrieval, and new exact/declarative
cores through the same manifest/runtime/admission contracts.

---

## 10. Next actions after v11 close (remaining work)

1. ~~Run the full gate baseline and one-command demo.~~ **Done 2026-12-27:**
   `python tools/verify_todo11.py` (calls `prove`, artifacts, pytest,
   defect_check, TODO9/TODO10 gates) and `python tools/run_v11_demo.py` both
   PASS; gate output is deterministic (no volatile pytest duration).
2. Keep sealed `t9_38`–`t9_44` verdicts and TODO9/TODO10 artifacts unchanged;
   reserve `t9_45+` for any new approved probe and pre-register before runs.
3. For new declarative/hybrid cores, reuse the T9_40 verifier-authority
   admission contract: human preregistration, independent oracle,
   differential/dual agreement, grammar/resource fuzz, digest binding, and
   manifest entry only after all gates pass.
4. Preserve the evidence split in all future scoreboards: exact certified
   answers (`exact_certified` / `per_answer`) separate from learned skill
   predictions (`statistical_skill` / `statistical_only`); statistical outputs
   are never counted as certified.
5. Future candidates (explicitly unsealed): broader BFCL/τ-bench panels,
   simultaneous composition promotion, learned abstention/error-probe
   promotion, wild grounding, unattended autonomy, additional model backends,
   dashboard polish, and longer-horizon memory/retrieval. HOLD remains valid.
   Expanded next-cycle plan: `TODO12.md` v12.5 (planned `t9_45`–`t9_51`,
   self-bootstrapping Capability OS flywheel: compiler → public proof →
   portable package/adaptation → composition/meta-router → verified
   memory/induction/flywheel → bounded structured agency → concurrent close;
   no v12 probe is pre-registered or executed yet).
