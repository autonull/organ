# OrganForge — An Expandable Cognitive Ecosystem

**Grow capability. Connect intelligence. Make more of the hardware and models
we already have.**

OrganForge is an experimental framework for expandable, verifiable AI systems
around existing language models. A relatively small model can act as the
coordinating center of a larger ecosystem: it interprets requests, proposes
plans, selects capabilities, and integrates results, while specialized
components perform exact computation, learned prediction, retrieval, memory,
tool execution, and verification.

> A language model does not have to contain all of a system's intelligence. It
> can be one component in an ecosystem whose capabilities grow through
> integration, specialization, learning, and verified collaboration.

The research question is not only how large the model must be. It is how much
useful capability can be built around the model, how effectively components
cooperate, and what that costs in time, memory, energy, and hardware. Small
local models are the clearest case, but the same interfaces can apply to medium
and large models and to heterogeneous systems. These are research goals, not
blanket performance guarantees.

For example, an arithmetic or calendar request is routed to an exact core. The
core computes the answer and a derivation, and independent checks replay that
derivation before the answer is accepted. A classification skill may propose a
label, but that label remains a statistical prediction, not a certified answer.
If checking fails, the system abstains instead of guessing.

The implementation followed the same logic: learned steering on frozen models
first, external exact computation next, portable manifests, then one hybrid
runtime for learned skills, exact cores, pipelines, and tools.

| Objective | Meaning |
|---|---|
| **Grow** | Acquire, develop, refine, and retain useful capabilities |
| **Connect** | Let heterogeneous models, tools, data, and reasoning systems work through explicit interfaces |
| **Evolve** | Learn from execution, evaluate new combinations, and preserve successful changes |

```text
Development trajectory

Frozen-host learned skills
        |
        | exact unseen computation was unreliable
        v
Socket selects external exact cores
        |
        | capability needed a portable form
        v
Portable certified manifests
        |
        | learned and exact evidence needed one interface
        v
Hybrid runtime: learned skills + exact cores + pipelines + tools
```

```text
Request flow

Request
  |
  v
Selector / router
  |-- Exact core ------> replay + agreement checks --> certified answer + receipt
  |-- Learned skill ---> statistical prediction, with provenance and controls
  |-- Pipeline / tool --> bounded execution + receipt
  `-- No reliable route -> abstention
```

| Result | Meaning | Acceptance rule |
|---|---|---|
| Exact certified | Deterministic answer with a derivation | Replay succeeds and independent paths agree |
| Statistical prediction | Learned label or output | Controls and provenance recorded; never called certified |
| Abstention | No accepted answer | Route is uncertain, or checks disagree or fail |

| Area | Implemented | Planned |
|---|---|---|
| Programs | Portable manifests, runtime, pipelines | Capability compiler, signed packages |
| Computation | Exact cores and replayable derivations | Wider structured domains through the same verification path |
| Learning | Learned skills, verified cache | Verified learning from traces |
| Adaptation | Frozen host by default; reversible skills | Reversible host adaptation |
| Routing | Selector, cache, adapters | Composition-aware and cost-aware routing |
| Action and memory | Certified actions, bounded memory | Staged autonomy, longer-horizon memory, concurrent serving |

---

## Implemented: certified control programs
The portable unit of capability is a **certified control program**: a tiny
rank-8 zero-init socket (≤0.01% of the host) emits one selector token (`A..L`
→ 12 legacy exact cores, `S` → new declarative `calendar_arith` core, `M/N/O`
and manifest-assigned tokens → authorized linear or branching pipelines, `Q` →
`QUIET_HOST`); exact cores compute and certify every answer; a host-agnostic
`ControlProgramManifest` binds core refs, selector map, gate, verifier, and
preregistration hash. The manifest transfers across frozen hosts — no host
weight mutation (`BaseMut=0`), bit-identical revert.
```bash
organforge capability train|mount|route|execute|solve|describe|serve|pipeline|plan|revert|verify|list|sign --manifest <json>
organforge capability execute --manifest <json> --prompt <text> --derivation <text>
organforge capability solve --manifest <json> --prompt <text> --core <core> [--mode incumbent|declarative|dual]
organforge capability describe --manifest <json>
# verify a detached Ed25519 signature before serving (or refuse unsigned):
organforge capability serve --manifest <json> --prompt <text> --derivation <text> \
  --expected <ans> --workspace <dir> --signature <sig.json> --public-key <pub.pem> --require-signature
organforge capability sign --manifest <json> --key-file <key.pem> --signature-out <sig.json>
organforge capability verify --manifest <json> --base-dir . --signature <sig.json> --public-key <pub.pem>
organforge verify <receipt.json>   # standalone offline receipt + Merkle proof
```
Sealed evidence (all offline-verifiable; gate: `artifacts/todo9/todo10_integrity_gate.json`):
- **Unified runtime + reasoner contract (Wave 14):**
  `t9_36_unified_core_runtime.md` — one manifest-driven `CoreRuntime` executes
  all 10 declarative specs in `incumbent`/`declarative`/`dual` modes through
  certifier, service, pipeline, and CLI: 13,387 systematic/generated/malformed
  prompts with 0 cross-mode mismatches, dual disagreement/error abstains with
  no silent fallback, 100/100 malicious specs rejected at runtime, service/
  pipeline/CLI parity with 0 wrong certified, optional receipt fields
  (`execution_path`, `spec_sha256`, `dual_check`) while legacy manifests,
  receipts, and 50/50 golden valid receipts remain unchanged.
  `t9_37_reasoner_verifier_loop.md` — manifest-generated capability cards/tool
  schemas plus delegate/verify/repair/replay harness: 228/228 sealed-oracle
  replay labels matched, 20/20 valid candidates accepted, 80/80 mutated + 8/8
  adversarial rejected with 0 wrong acceptances, gsm8k gold-rationale
  verification 2/2 valid and 8/8 mutated rejected, mock reasoner 22/22
  delegated and 22/22 repaired vs baseline 2/22 with 0 wrong certified, and a
  403-entry domain-separated Merkle trace proof verified offline (6/6 tamper
  cases rejected).
- **Declarative cores (Waves 4–5):** `t9_26_declarative_core.md` — existing
  `unit_convert` expressed in a JSON-only safe DSL executed by a whitelisted
  interpreter (no eval/exec/import); 4,492/4,492 solver matches and 0
  certifier mismatches, 10/10 malicious specs rejected, existing core digests
  unchanged, spec bound by digest in optional `manifest.declarative_cores`.
  `t9_27_declarative_expansion.md` extends the DSL with safe date operations
  for existing `date_arith`: 1,183/1,183 solver matches, 1,159/1,159 dual-path
  matches, 3,000/3,000 mutations rejected, golden-corpus date receipts still
  verify, 11/11 malicious specs rejected, existing digests unchanged.
  `t9_28_declarative_json_expansion.md` adds safe JSON parse/path/dump
  expressions and prefixed-payload input for existing `json_query`:
  1,144/1,144 solver matches, 1,027/1,027 eligible dual-path matches,
  3,000/3,000 mutations rejected, 12/12 malicious specs rejected, existing
  digests unchanged. `t9_29_declarative_regex_expansion.md` adds safe
  line/regex expressions and a static pattern table for existing
  `regex_extract`: 1,062/1,062 solver matches, 1,053/1,053 dual-path matches,
  3,000/3,000 mutations rejected, 12/12 malicious specs rejected, existing
  digests unchanged. `t9_30_declarative_ast_expansion.md` adds a whitelisted
  arithmetic tokenizer/parser with float and exact Fraction evaluators for
  existing `py_ast_eval` (without importing `ast`): 1,061/1,061 solver matches,
  1,032/1,032 eligible dual-path matches, 3,000/3,000 mutations rejected,
  12/12 malicious specs rejected, existing digests unchanged.
  `t9_31_declarative_cidr_expansion.md` adds whitelisted ipaddress/field
  primitives for existing `cidr_arith`: 1,070/1,070 solver matches,
  1,037/1,037 dual-path matches, 3,000/3,000 mutations rejected, frozen
  offline receipts 2/2 valid and 7/7 mutated rejected, 12/12 malicious specs
  rejected, existing digests unchanged.
  `t9_32_declarative_sql_expansion.md` adds whitelisted in-memory read-only
  SQLite and payload parsing primitives for existing `sql_query`: 1,047/1,047
  solver matches, 1,024/1,024 dual-path matches, 4,800/4,800 mutations
  rejected, frozen offline receipts 2/2 valid and 7/7 mutated rejected, 12/12
  malicious specs rejected, existing digests unchanged.
  `t9_34_declarative_boolean_expansion.md` adds a safe boolean tokenizer with
  recursive-descent and shunting-yard evaluators plus generic line selection for
  existing `ast_boolean` and `bbh_boolean` (no `ast` import): 1,214/1,214 solver
  matches, 1,185/1,185 dual-path matches, 4,200/4,200 semantic/structural
  mutations rejected, existing boolean golden receipts 4/4 valid and 32/32
  mutated rejected, frozen offline receipts 4/4 valid and 14/14 mutated
  rejected, 30/30 malicious specs rejected, existing digests unchanged.
  `t9_35_declarative_calendar_core.md` admits a new 13th exact core
  `calendar_arith` (selector S) with hand-written oracle, independent
  pure-arithmetic dual path, and DSL spec for weekday, month lengths, business
  days, next/nth weekday, clamped month shift, and recurrence: 1,114/1,114
  solver matches, 1,084/1,084 dual-path matches, 3,600/3,600 mutations rejected,
  frozen offline receipts 4/4 valid and 14/14 mutated rejected, 16/16 malicious
  specs rejected, existing 12 core digests and sealed manifests unchanged.
- **Branching pipelines (Wave 11):** `t9_33_branching_pipelines.md` adds
  manifest-authorized deterministic nested branches over fields or the previous
  certified answer (`equals`/`prefix`/`in`, depth ≤4, ≤64 nodes); 97/97 branch
  cases certified with 0 wrong answers and 0 route mismatches; v1 linear
  receipts unchanged while v2 branching receipts carry a hash-bound,
  replay-checked decision log; 7/7 valid frozen receipts verify offline (library
  + CLI) and 12/12 mutations reject; batch receipts equal sequential.
- **Economics, scale, robustness (Wave 3):** `t9_22_risk_coverage.md` —
  dev-only margin sweep over 12 cores: 0 wrong certified across all 12
  thresholds, accuracy on covered 1.000, published coverage/cost frontier
  (no OOD/test tuning). `t9_23_serving_sla.md` — runtime serve p50 6.89 /
  p99 13.14 ms, CLI serve p50 1,961 ms, batched pipeline amortized p50
  0.39 ms with 30/30 outcomes identical to sequential and all receipts offline
  verified. `t9_24_measured_energy.md` — real NVML readings on RTX 3080:
  24,396 J host generation and 24,030 J socket steering; CPU-only delegation
  keeps `joules=null`; soundness unchanged. `t9_25_noisy_selector.md` —
  held-out distractors before/after/both: 1.000 coverage, 0 wrong certified,
  0 false fires.
- **Trust/audit surface (Wave 2):** `t9_19_merkle_receipts.md` — Merkle
  transparency roots + inclusion proofs (EventLog and receipt store); 24
  receipts across 12 cores verify offline with no DB, 11/11 root/leaf/proof
  tamper cases rejected. `t9_20_multi_host_agreement.md` — same manifest on
  3 frozen hosts; unanimity required before `serve_certified`, 0 wrong
  certified, 2 disagreements abstained, agreement 0.990 / consensus coverage
  0.990, 82.1 s total / 0.415 s per certified consensus answer (BaseMut=0,
  bit-identical revert). `t9_21_manifest_signing.md` — detached Ed25519
  signatures via the audited `cryptography` dependency; wrong key and
  tampered digest/manifest/signature/public key rejected; unsigned serving
  refused when policy requires.
- **Certified capability (Waves 0–1):** 12 legacy exact cores (plus the new
  `calendar_arith` core), authorized pipelines, golden receipt corpus, dual
  independent core paths, ops cores, planner, and held-out paraphrase
  robustness in `t9_5_cpr.md`–`t9_18_paraphrase_robustness.md`.
Honest boundaries remain explicit: P1 HOLD (0.5 pp per-host selector spread)
is preserved; coverage and false-fire rates are reported economic metrics
(paraphrase 0.946, distractors 1.000 on sealed distributions only); measured
energy covers NVML-observed GPU arms only, with no fabricated estimates and
`joules=null` for CPU-only delegation; no host weight mutation; no arbitrary
open-world code execution; the declarative surface covers only existing
`unit_convert`, `date_arith`, `json_query`, `regex_extract`, `py_ast_eval`,
`cidr_arith`, `sql_query`, `ast_boolean`, `bbh_boolean`, and the new
`calendar_arith` core; the implemented hybrid layer below also covers
`z4_kv_arith` and `z8_ledger`); unified runtime `execution_modes` cover those
declarative specs (the remaining curriculum core stays incumbent), and the
declarative boolean certifier is stricter than the incumbent on compact
intermediate-line derivations; branching pipelines are sealed for
deterministic field/`prev` rules with v2 replay-checked decision logs; gated
research tracks stay disabled.

---

## Implemented: hybrid capability program
The implemented hybrid layer combines learned skills, exact cores, pipelines,
cache, adapters, anchors, actions, and memory under one manifest/runtime.
Every report separates `exact_certified` /
`per_answer` evidence from `statistical_skill` / `statistical_only` evidence;
statistical predictions are never counted or serialized as certified. Gate:
`artifacts/todo9/todo11_integrity_gate.json`. `tools/verify_todo11.py` checks
every required sealed probe file and control-program manifest, and writes a
reproducible gate summary (volatile pytest duration is stripped).
```bash
python tools/run_hybrid_program_scoreboard.py
python tools/run_routed_serving_cache.py
python tools/run_declarative_self_extension.py
python tools/run_pipeline_dag_adapters.py
python tools/run_external_anchor_keys.py
python tools/run_certified_actions_memory.py
python tools/run_modest_hardware_close.py
python tools/run_v11_demo.py
python tools/make_t11_reports.py
python tools/verify_todo11.py
```
Sealed results (all offline-verifiable; reports in `artifacts/todo9/t9_3*.md`–`t9_44_modest_hardware_close.md`):
- **Hybrid program + real public scoreboard (`t9_38_hybrid_program_scoreboard`,
  PASS):** one `ControlProgramManifest` carries 13 exact cores plus an
  `agnews_classifier` neural skill bound by socket/skill/split/host hashes;
  SmolLM2-135M-Instruct AG News confirmation: organ 0.625 vs max control
  0.383 (base 0.219, sham 0.172, null 0.219, prompt-only 0.203, matched-LoRA
  0.383), effect 0.242 >= 0.10, exact McNemar p=0.0, net corrected +52;
  23/23 exact panel certified, 0 wrong certified, 0 false fires, `BaseMut=0`.
- **Routed 13-core serving + verified cache (`t9_39_routed_serving_cache`,
  PASS):** fresh socket routes all 13 cores including `calendar_arith`
  selector `S` (20/core held-out, 260/260 certified, 0 false fires over 200
  neutral prompts; paraphrase/noise 50/52 each with 0 wrong);
  `capability/cache.py` hits are receipt-byte-equivalent, tampered/stale/
  wrong-key rejected, invalidation proven, cache latency lower, cache-free
  offline verify unchanged.
- **Declarative completeness + self-extension (`t9_40_declarative_self_extension`,
  PASS):** bounded `loop` + dynamic variable arithmetic express `z4_kv_arith`
  and `z8_ledger` with 0 solver/dual/certifier mismatches over 168 prompts per
  core; grammar/resource fuzz rejects malicious specs; model proposals cannot
  self-admit; accepted specs are digest-bound, preregistered, and replayable.
- **DAG pipelines + adapters (`t9_41_pipeline_dag_adapters`, PASS):**
  replayable v3 DAG with fan-out/merge, bounded retry, and comparison/range/
  regex/field-transform predicates; tampered receipts/specs rejected; v1/v2
  receipts unchanged; Python SDK, live local HTTP, CLI, and OpenAI/MCP-style
  tool schemas return identical answers/statuses/receipts.
- **Portable trust (`t9_42_external_anchor_keys`, PASS):** rotated keys verify
  historical receipts, revoked/expired/wrong keys rejected; simulated
  anchor/gossip/witness proofs verify offline; equivocation, rollback, and
  tampered proofs rejected.
- **Certified actions + memory (`t9_43_certified_actions_memory`, PASS):**
  proof-carrying policy-bound gateway enforces scope, expiry, revocation,
  idempotency/exactly-once, and replay/action-swap rejection; 0 unauthorized
  side effects; memory provenance proposed/certified/revoked with trace roots.
- **Modest-hardware close (`t9_44_modest_hardware_close`, PASS):** real
  external reasoner Qwen2.5-0.5B-Instruct raises exact-panel task success from
  0.000 raw baseline to 1.000 via adapter delegation with 0 wrong certified
  claims (RTX 3080, 0 trainable host params, joules `null`); all prior probes
  verify offline; reproduce bundle + one-command demo included.
Honest v11 boundaries: learned skills are statistical-only; hybrid routing
activates at most one arm (multi-skill composition remains gated); learned
abstention/wild grounding/unattended autonomy/new model backends and broad
BFCL/τ-bench remain deferred; `calendar_arith` uses selector `S` and
`z4_kv_arith`/`z8_ledger` now have bounded declarative specs; earlier sealed
verdicts are unchanged and all legacy manifests/receipts verify unchanged.

## Capability operating system and verified flywheel

The capability operating system is the shared control layer above the host
model. It compiles tasks into candidate capabilities, admits them through
independent verification, packages admitted capabilities for portable execution,
routes requests under explicit policy, and converts verified traces into later
candidates.

### 🧬 Relationship to CORTEX

OrganForge was inspired by [CORTEX artificial cognition](https://jacksonjp0311-gif.github.io/cortex-artificial-cognition/index.html),
an independent research program organized around glass-box inspection,
modular capability units, local experimentation, public receipts, and explicit
correction of overstated claims. The relationship is one of intellectual lineage
and methodological influence, not runtime dependency or transfer of results.

| Mnemonic | Shared inspiration | OrganForge specialization | Boundary |
|---|---|---|---|
| 🔍 **Glass box** | Inspect internal pathways, interventions, and collateral effects rather than trusting outputs alone | Inspect manifests, derivations, routing decisions, traces, receipts, and cost records; verify them offline | Transparency supports audit; it does not by itself establish correctness |
| 🧩 **Living modular brain** | Compose compact organs or modules through a shared bus | Compose a frozen host, selector socket, exact cores, pipelines, learned skills, actions, and memory under one manifest/runtime | Multi-arm composition remains gated until controls demonstrate benefit |
| 🧭 **Know vs. say** | Distinguish internal competence, verbal output, assisted performance, and actual intervention effects | Separate exact-certified answers from statistical predictions and test them with base, sham, null, prompt-only, and matched controls | Fluent output and tool-assisted success are not evidence of unaided model competence |
| 🧾 **Receipts on modest hardware** | Make claims reproducible and auditable on ordinary local equipment | Use standalone receipts, Merkle proofs, signatures, frozen panels, and integrity gates that can be checked without a database or network | A receipt proves the recorded artifact and claim scope; it does not enlarge that scope |
| 🔁 **Self-bootstrapping** | Learn from traces, consolidation, and compounding verified experience | Convert only verified development traces into candidates, then admit, package, route, revoke, or roll them back through verifier authority | No self-admission and no sealed-test leakage |
| ⚖️ **Claims audit** | Public errata identify risks such as assisted-vs-unaided ambiguity, hidden-test selection, missed preregistered targets, and integrity-only evidence | Respond with preregistration, frozen splits, explicit kill rules, negative-result records, and HOLD as a valid outcome | CORTEX results are not OrganForge results and are not imported as evidence |
| 🚧 **Independence** | Cross-check concepts without coupling implementations | OrganForge implements its own manifest, runtime, exact cores, evidence, and gates; no CORTEX runtime import | Inspiration does not imply endorsement, equivalence, or shared performance claims |

The capability operating system comprises five mechanisms:

1. 🧭 **Verifier-authority capability compiler.** The compiler converts a task
   description into candidate specifications, pipelines, routing policies,
   adapters, or bounded tool definitions. Independent verification admits,
   rejects, or revokes each candidate. The model proposes capability programs;
   it does not admit its own proposals.

2. 📦 **Signed portable capability packages.** Each admitted capability is a
   versioned package containing its manifest, specifications, verifier
   references, policies, provenance, licensing information, and checksums.
   Packages support offline install, verification, update, and revocation
   across compatible hosts. A package distributes a certified program; it does
   not create a second certification mechanism.

3. 🎛️ **Measured routing, composition, and restraint.** One runtime interface
   selects exact cores, pipelines, learned skills, cache entries, and sandboxed
   tools. Routing decisions are recorded with their cost and evidence class.
   Composition and cost-aware routing operate only under admitted policies;
   otherwise the runtime falls back to one active capability or abstention.

4. 🔁 **Verified flywheel.** Execution produces runtime, action, memory, cache,
   and cost traces. Verified traces generate candidate capabilities, tests,
   routing policies, or package refinements, which pass through the same
   compiler and promotion path as new tasks:

   ```text
   admitted capabilities
     -> execution traces and failure records
     -> candidate capability, test, routing policy, or package refinement
     -> independent oracle, dual-path, fuzz, and control evaluation
     -> promoted, rejected, or revoked capability package
     -> refreshed router, adapters, memory, and regression corpus
   ```

   Rejected and negative outcomes remain in the record. They prevent repeated
   unsupported proposals, provide regression evidence, and make revocation or
   rollback auditable. Candidate generation uses development and confirmation
   data only; sealed evaluation panels remain isolated.

5. 🛡️ **Bounded adaptation and agency.** Host adaptation is reversible and
   recorded by weight-diff digest. Sandboxed structured tools and staged
   autonomy operate under explicit policy scope, resource bounds, provenance,
   revocation or rollback, and offline verification. Wild grounding is confined
   to the same policy boundary. Exact certification remains independent of
   statistical adaptation and of non-replayable environmental outputs.

🧫 The system isolates the contribution of the host model, capability program,
routing, memory, adaptation, and tools. Aggregate task success alone is not
interpreted as model improvement.

🚦 Exact answers require replay-verified derivations and independent agreement.
Statistical predictions are never represented as certified answers. Verification
remains available offline. Sealed evaluation data is not used for candidate
generation or threshold tuning. Unsupported mechanisms remain disabled, and
negative or inconclusive results are reported as such.

## Implemented: prior capability layer
`CapabilityManifest` + `CapabilityProgram` (`organforge/capability/program.py`)
bind a frozen host, a zero-init injected controller, an admission gate, an
exact computation core, and sealed receipts into one reversible capability
program. The CLI surface delegates to the existing sealed runners:
```bash
organforge capability train|mount|route|execute|revert|verify|list --manifest <json>
# CPU-only certified exact core + derivation verification:
organforge capability execute --manifest <json> --prompt <text> --derivation <text>
```
The v9 result formalizes a design boundary: a ≤0.01%-of-host socket learns
derivation format but cannot compute unseen-depth arithmetic on a frozen host
(0 certified rollouts in 72 verifier-sampled trajectories); the hybrid program
delegates computation to exact cores and still delivers verified answers with
`BaseMut=0` and bit-identical revert. Oracle curricula, exact-core verifiers,
and tamper-evident truth attacks are sealed under `artifacts/todo9/`.

---

## Implemented: learned skills
`ce_e2e` is the canonical capability trainer: 512 official train items, 300
steps, rank-8 zero-init `TorchSocket(d_model, rank=8, b_init=fixed)`, full-vocab
answer CE through frozen upper layers, prefill-only injection at scale 10.0,
BaseMut=0 and bit-identical revert. On the full official AG News test (7,344
items disjoint from all splits), it lifts SmolLM2-135M-Instruct from 24.21% to
50.71% and Qwen2.5-0.5B-Instruct from 58.47% to 85.59% (p=0.0, 3/3 seeds each,
sham/null collapsed, matched-LoRA and prompt-only secondary comparisons).

One-command run:
```bash
python tools/run_service_impact.py --host SmolLM2-135M-Instruct \
  --skill-id hf_public_agnews_instruct --trainer ce_e2e --bus-layer 28 \
  --eval-split full_test --max-eval-items 512 --b-init fixed --device auto \
  --output artifacts/todo8/impact_bundle/run_smollm2
```
Canonical research runner: `tools/run_experiment.py --trainer ce_e2e --device
auto --conditions full --b-init fixed --prereg-path <file>`. Headline numbers,
honest boundaries, and offline verify commands: `IMPACT.md`, `RESULTS.md`.

**Composition (gated):** two `ce_e2e` organs can coexist on one frozen host
under `Law18Gate` + `InterferencePanel` admission; verified PASS on
Qwen2.5-0.5B (AG News + TREC, 0 false fires, bit-identical revert), HOLD on
SmolLM2 (AG News + SST-2, panel own-task recall floor). See `IMPACT.md`.

**Deprecation notice:** gradient-proxy socket training (`Trainer="batched"` /
`"item"` in `WorkbenchService.train`, `train_socket` / `build_training_dataset`)
is retained only for legacy receipt reproduction and exploratory use; new
capability claims must use `trainer="ce_e2e"`. Deterministic `b_init="fixed"`
is frozen for v8; `b_init="random"` is legacy.

---

## 0. Principles & Deliverable Scope

**Non-negotiable principles**
1. **Frozen host by default** — skill training never mutates base weights (`BaseMut=0`).
2. **Spec, not repo** — depend on the bus contract; vendor reference code (MIT) for cross-check only; no runtime import of CORTEX/SeNARS.
3. **Generic seams** — `ModelAdapter`/`Core`/`Organ`/`Mind` are protocols.
4. **Ratchets are central mechanisms** — independent verifier, gated admission, firewall, bounded budget, reversibility.
5. **Honest boundaries are features** — HOLD is valid; scope limits are surfaced in the UI.

**Deliverable scope (ships enabled)**
- Arbitrary model choice; Tier-A closed-loop inference on any backend; Tier-B organ bus on native backends.
- Skill training on the **checkable fraction** with exact or verified-grounding perception.
- **Conservative composition**: many organs mounted, **at most one fires per request**, interference-gated mounting.
- **Guided autonomy** (human approves mounts); tuning; full evidence/verification; sandboxed execution.

**Gated research tracks (shipped disabled, `experimental.*`)**
- Simultaneous multi-organ composition (§7.3).
- Fully unattended autonomy (§10.6), enabled only after S10-G1 passes.
- Genesis from-scratch training is **research/educational**, not a capability route (§8.6).

---

## 1. Architecture

### 1.1 Layers
| Layer | Responsibility | Package |
|---|---|---|
| Mechanism | cores, sockets, hook bus, router, sandbox | `organforge-core` |
| Governance | truth ledger, firewall, budget, mounting, trust-α, autonomy | `organforge-mind` |
| Contract | schemas, invariants, firing/composition protocol, conformance | `organforge-bus` |

### 1.2 Processes
```
organforge serve
├── dashboard-server   FastAPI + bundled SPA (:8765)
├── inference-daemon   ModelAdapter pool, hot-swap (:8766)
├── training-worker    single background process, GPU-arbitrated
├── growth-service     failure-mine → induce → Crucible → propose mount
├── gpu-arbiter        PulseFlow-governed mutual exclusion (§15.2)
├── event-log          SQLite WAL, hash-chained, fsync (§15.1)
└── verifier           stdlib subprocess, zero training deps, CPU
```

### 1.3 Protocols (normative)
```python
class ModelAdapter(Protocol):
    id: str; family: str; n_params: int; d_model: int; n_layers: int
    capabilities: CapabilitySet
    def fingerprint(self) -> str: ...                 # SHA-256 sorted param bytes
    def generate(self, prompt, cfg) -> Iterator[Token]: ...
    def hidden_states(self, prompt) -> Tensor | None: ...
    def register_hook(self, layer: int, fn) -> Handle | None: ...
    def freeze(self) -> None: ...

class Core(Protocol):
    spec_hash: str
    admission: CoreAdmission                          # §5
    def run(self, ci: CoreInput) -> State: ...
    def answer(self, s: State) -> Answer: ...
    def derivation(self, s: State) -> Trace: ...

class Organ(Protocol):
    manifest: Manifest; core: Core; slot: int
    def route(self, h_last) -> Decision: ...          # Law-18; silent ⇒ no-op
    def delta(self, s: State) -> Tensor: ...
    def fire(self, adapter, s, alpha) -> None: ...    # only if active_slot == self.slot

class Mind(Protocol):
    def admit(self, organ, receipt) -> bool: ...
    def alpha(self, truth) -> float: ...              # 0 ⇒ base
    def record(self, event) -> None: ...
    def believe(self, proposal, provenance) -> None: ...
    def budget(self) -> Budget: ...
```

---

## 2. Model Abstraction — Arbitrary Model Choice

### 2.1 Capability matrix (normative)
| Backend | hidden | hooks | train | quant | Tier |
|---|---|---|---|---|---|
| HF/PyTorch | ✓ | ✓ | ✓ | bf16/bnb-NF4 | A+B |
| Mamba/SSM (HF) | ✓ | ✓ | ✓ | bf16 | A+B |
| llama.cpp | pooled | ✗ | ✗ | GGUF | A |
| Ollama/LM Studio | embed | ✗ | ✗ | GGUF | A |
| vLLM | config | limited | ✗ | AWQ/GPTQ/FP8 | A(+partial B) |
| Cloud BYOK | ✗ | ✗ | ✗ | provider | A, degraded-flag |

Tier B requires native hidden states + hooks. Pooled embeddings degrade perception; UI shows the tier and **never claims KL=0 on an uncertifiable backend**.

### 2.2 Adapter conformance suite (closes G7)
Each adapter must pass, before registration:
- **C1** fingerprint stability across reloads (DET).
- **C2** I0 determinism pre-flight: run-vs-run, cached-vs-uncached, bs1-vs-padded; record `certified_paths`.
- **C3** capability truthfulness: declared hooks/hidden actually work or return `None`.
- **C4** streaming parity: greedy output identical via stream vs batch on certified paths.
- **C5** freeze correctness: after `freeze()`, all host `requires_grad=False`.
Adapters failing C1–C5 are rejected; no silent fallback.

### 2.3 Discovery & hardware-aware selection
Scan `:11434/:1234/:8000/:8082/:8766`, HF cache, cloud keys. VRAM probe → recommend model+quant (§19). Fingerprint on load; re-check after every operation.

---

## 3. Bus Contract & Invariants

### 3.1 Invariants (normative, all DET unless noted)
| ID | Invariant | Test |
|---|---|---|
| I0 | host determinism pre-flight | certified paths recorded |
| I1 | frozen host | fingerprint before==after |
| I2 | gated neutrality | router-silent ⇒ ids bit-identical + KL<1e-6 on certified path |
| I3 | gradient isolation | host grads None; organ grad≠0; 1 injection/routed prefill |
| I4 | zero-init no-op | untrained socket ⇒ bit-identical (at init) |
| I5 | prefill-only default | decode injects 0 (except clocked track) |
| I6 | evidence independence | organ output flagged dependent; never upgrades belief confidence |
| I7 | revertable loaded-data | versioned, enumerable, empty-runnable |
| I8 | budget accounting | every train/fire charges a dimension; refusal names reason |

### 3.2 Firing protocol
Bus hook at layer L: `if active_slot != self.slot or h.shape[1]==1: return output`; else `delta = alpha * socket(core_state)`; mask last prefill position; zero-init socket. `alpha=0 ⇒ base`.

### 3.3 Schemas
`Manifest`, `Receipt`, nine-field replay payload — see §9 and §18.

---

## 4. Skill, Grounding & Data Contracts

### 4.1 SkillSpec
```json
{
  "id": "z8_ledger", "domain": "state_tracking",
  "core_impl": "module:Class | metta:file | prolog:file",
  "grounding": Grounding,
  "curriculum": {"levels":[2,4,6,8], "generator":"ref", "n_per_level":64},
  "data_source": DataSource,
  "target": {"host":"qwen2.5-1.5b","bus_layer":18,"position":"last_prefill"},
  "gates": {"primary_gate":"capability_lift","effect_floor":0.20,
            "shams":2,"nulls":["shuffled","haar"],"N":96,"seeds":[7],"correction":"holm"}
}
```

### 4.2 Grounding contract (closes G2)
A skill MUST declare how raw input becomes `CoreInput`:
```json
Grounding: {
  "mode": "exact_parser | sensory_socket | host_extract",
  "parser_ref": "fn(text)->CoreInput",          // exact_parser
  "grounding_panel": {"N":128, "heldout_wild":true},
  "floor": 0.90                                   // sensory_socket/host_extract
}
```
- **exact_parser**: deterministic; must pass grounding panel **N/N (DET)**. Used for structured/synthetic tasks.
- **sensory_socket**: trained map host-hidden→CoreInput; admission requires held-out **wild** grounding accuracy ≥ floor vs core-verified answers.
- **host_extract**: host proposes fields; core verifies; accuracy measured.
**Grounding is a primary confirmatory gate for wild skills.** Below floor ⇒ HOLD, no admission. Self-labeling is permitted **only** when grounding is `exact_parser` or verified ≥ floor *and* the core is non-provisional (§5).

### 4.3 DataSource
```json
{"kind":"synthetic_generator|user_upload|self_label|failure_mine",
 "ref":"...", "leakage_audit":{"against":"bbh|cruxeval|custom","item_overlap":0,"name_overlap":0},
 "provenance":"derivationId required for self_label"}
```

---

## 5. Core Admission & Correctness (closes G4)

```json
CoreAdmission: {
  "oracle": "independent_impl | property_invariants | formal_spec | none",
  "exactness_audit": {"N":128, "required":"N/N"},
  "derivation_verifier": "stdlib checker ref",
  "status": "CERTIFIED | PROVISIONAL"
}
```
- **CERTIFIED**: independent oracle (or formal/property proof) + N/N exactness + standalone derivation verifier. May self-label.
- **PROVISIONAL** (no independent oracle): usable for inference-assist only; **cannot generate self-labels**; receipts marked provisional; excluded from autonomy. This blocks self-delusion for user-supplied cores.
Core `spec_hash` frozen at admission; any change re-opens admission.

---

## 6. Composition & Routing (closes G1)

### 6.1 Conservative composition (ships)
- Organs occupy router slots `1..K`; slot `0 = QUIET_HOST`.
- **Per request, at most one slot fires.** Law-18 two-stage gate:
  `s*=argmax P(slot|h_last); fire iff p*≥p_min AND cos(h_last,μ_s*)≥τ_s*` else QUIET_HOST.
- Non-selected hooks are inert (`active_slot` check). QUIET_HOST ⇒ bit-identical.

### 6.2 Interference panel (mount gate, DET+STAT)
Mounting organ `K+1` requires, on a frozen panel:
- **Own-task recall ≥ 0.90** (STAT, effect floor).
- **False-fire = 0 exactly** on (a) every existing organ's task prompts, (b) neutral chat (N≥100).
- **Route-steal = 0**: existing organs' recall must not drop > pre-registered ε (target 0).
- Neutral KL ≤ ε (target exact 0) on certified paths.
Failure ⇒ `organ.rejected`, no mount. This is the concrete mechanism that makes a growing library safe **without** simultaneous composition.

### 6.3 Simultaneous composition (research track, disabled)
`experimental.composition`: summing multiple deltas requires a pairwise interference matrix, KL-under-composition, dose-response, and a pre-registered `S-comp` spec. May HOLD. Not enabled by default.

---

## 7. Training Subsystem

### 7.1 Modes
| Mode | What | Backend | Default |
|---|---|---|---|
| Organ-from-nothing | socket+core on frozen host | native | enabled |
| Self-bootstrap | 0-human-label curriculum | native + CERTIFIED core + verified grounding | guided |
| Genesis | from-scratch transformer | PyTorch | **research/educational** |

### 7.2 Pipeline
```
SkillSpec+DataSource → curriculum → [self_label: host labels L≤k → verifier checks]
→ socket train (frozen host; grad→socket only; zero-init; bf16 host/fp32 grad)
→ grounding gate (§4.2) → Crucible (§9) → interference panel (§6.2)
→ deficit-gated mount decision (Law 19) → receipt + event + revertable row
```

### 7.3 Exposed hyperparameters
Socket rank/width, target layers, LR, steps, α_max, bus locus; curriculum levels/N; grounding floor.

### 7.4 Worker
Single background process; job queue; atomic checkpoints; **GPU-arbitrated** (§15.2); PulseFlow-governed; every job charges budget (I8) and names `TerminationReason` on refusal.

### 7.5 Self-label safety
Allowed only if: core CERTIFIED, grounding verified, leakage audit 0, every label carries `derivationId` with `verifyRecord.ok`. Human-label count must be **0** for the autonomy claim.

### 7.6 Genesis (closes G6)
Marked research/educational. Architecture search (d/L/heads, spectral packing, matched-`d√L` controls) for study only; **not** a route to competitive capability on modest hardware. UI banner states this.

---

## 8. Crucible & Evidence

### 8.1 Verdict ladder
`STRONG_PASS` (all DET + primary p<0.01 + effect≥floor) · `PASS` (p<0.05+floor) · `PARTIAL` (primary met, secondary missed) · `HOLD` (honest null, valid) · `FAIL` (any DET violated).

### 8.2 Statistical machinery (pre-registered)
One ★primary gate/spec; Holm-corrected secondaries; effect floors; two mandatory shams (`sham≤chance+0.10` and `organ−sham≥0.30`); hand-checkable sign-test count table; min-N rule (E[fixes]≥2×threshold); Wilson anchors. Post-hoc threshold/N/seed/primary change ⇒ `receipt.void=true`.

### 8.3 Effect floors (default)
Capability lift: organ≥0.90, base≤0.60, Δ≥20pp · suppression≥70% rel., FP≤1/64 · router recall≥0.90 with false-fire=0 · grounding≥0.90 · decode/transfer fidelity≥0.95 (N≥200).

### 8.4 Receipt & replay
Nine-field payload: `{organ_id, version, host_fingerprint, router_decision, state_hash, alpha, seed, path_id, output_ids_hash}`. Receipt adds `manifest_hash, verdict, holm_adjusted_p, i0_report, void, metrics, cost, sha256, event_id`.

### 8.5 Standalone verifier
Pure-stdlib, zero training deps, CPU. Re-checks hashes, gates, invariants, replay. `organforge verify`; CI on every commit.

### 8.6 Event log
Append-only hash-chained SQLite (WAL, fsync); every mount/fire/train/revert/void is an event; crash-consistent (§15.1).

---

## 9. Governance Kernel (Mind)

| Component | Function | Invariant |
|---|---|---|
| Truth/provenance ledger | beliefs carry derivation provenance | I6 |
| Epistemic firewall | organ output dependent; never upgrades confidence | I6/G2 |
| Budget | charges declared dimension; refusal names reason | I8/AIKR |
| Deficit-gated mount | mount iff organ>host on **OOD** probes | Law 19/19B |
| Trust-α | `e=c(f−0.5)+0.5; α=α_max·clamp(2e−1,0,1)` | S9 |
| Reversibility | revertable table; unmount⇒bit-identical | I7 |
| Sabotage/laundering benches | reject poisoned organs; no double-count | G1/G3 |

### 9.1 Autonomy state machine (closes G3)
```
MANUAL → GUIDED(default) → AUTONOMOUS(flag)
```
- **GUIDED**: system proposes a mount with full receipt; human approves.
- **AUTONOMOUS** enabled only after **S10-G1** passes: ≥1 organ end-to-end, 0 human labels, core CERTIFIED, grounding verified, interference panel passed, Crucible passed, sabotage/laundering/replay pass, budget OK, firewall active.
- Any DET violation ⇒ auto-revert + halt autonomy + alert.
SeNARS adapter implements `Mind` with NAL/MeTTa; minimal kernel ships standalone.

---

## 10. Inference Subsystem

### 10.1 Modes
| Mode | Mechanism | Backend |
|---|---|---|
| Plain host | frozen, no organs | any |
| Organ bus (B) | prefill hook α·δ | native |
| Closed-loop repair (A) | generate→sandbox→discrepancy→repair (K≤4) | any |
| Execution-as-core | sandbox IS answer | any |
| Tool-use | schema-validate→simulate→repair | any |
| Halt | impossible/irrelevant ⇒ refusal | any |

### 10.2 Guarded generation
Verifier-gated KV-cached fork; **zero-leakage feedback** (exception type only, never hidden assertions); strict word-boundary/negation-aware verifier; missing probs ⇒ `null`, never fake confidence.

### 10.3 Tool-use
Schema validation (exact), argument math (core), multi-turn state tracker, dry-run/simulate, repair loop; irrelevance detection via router/halt (false-fire=0).

---

## 11. Tuning & Auto-Tuner

Surfaces: inference perf (quant/batch/KV/ctx/decoding), bus locus, socket rank/layers, router thresholds, trust-α, Genesis arch. **Every sweep pre-registered, reversible, receipt-gated**; one primary, Holm, effect floors; post-hoc change voids receipt. Auto-tuner *proposes*; GUIDED approves; AUTONOMOUS gates decide.

**Profiler:** latency, tokens/s, peak VRAM, **joules/correct-answer** (integrate GPU power), train wall-time, trainable params, inference tokens/answer → into every receipt cost column.

**PulseFlow:** live RAM/VRAM, TDR redlines, competing processes, FP32 canary, bounded dwells, `agent_brief` JSON.

---

## 12. Sandbox Security (closes G5)

**Threat model:** arbitrary generated/user code; must not access network, FS outside jail, spawn processes, exhaust resources, or escape. **Primary boundary is OS isolation, not AST.**

| Platform | Isolation |
|---|---|
| Linux | bubblewrap/nsjail + seccomp-bpf (deny socket/clone/ptrace/mount); netns none; read-only root; tmpfs workdir; rlimits |
| macOS | sandbox-exec (deny network*, file-write* outside jail); rlimits; timeout |
| Windows | restricted token + job object limits; WFP no-network; or container |
| Fallback | Docker/Podman `--network none --read-only --memory --cpus --pids-limit` |

**Limits (default):** CPU 5s, AS 512MB, FSIZE 1MB, NPROC 0, wall timeout kill. **AST whitelist** = defense-in-depth (reject `os/sys/subprocess/socket`, `eval/exec/compile`, `__import__`, `open` outside jail). Output sanitized/capped. **Escape-fuzz suite** of known patterns must all be contained before shipping. Resource use charges budget.

---

## 13. Eval Harness & Benchmarks (closes G7)

- **Loaders:** BBH (27 subtasks), CRUXEval-O/I, HumanEval, GSM8K, BFCL, τ-bench (optional).
- **Graders:** exact-match (BBH), execution-based via sandbox (CRUXEval/HumanEval), pass@1.
- **Leakage audit:** item-hash + entity-name overlap vs training = **0** (programmatic, pre-run).
- **Pre-registered panels** with frozen manifests; cost column emitted.
- **Honest scope banner:** checkable-fraction gains; quiet semantic tasks pass through (Law 20); generation host-bound.

---

## 14. Reliability (closes G7)

### 14.1 Crash consistency
SQLite WAL + fsync; hash-chain verified on recovery; torn writes detected and truncated to last consistent hash. Checkpoints atomic (tmp+rename) with manifest hash; resume from last sealed checkpoint.

### 14.2 GPU scheduling
Single `gpu-arbiter`: mutual exclusion for CUDA-heavy jobs; priority to interactive inference; training pauses on VRAM redline/TDR risk; bounded dwells; one heavy job at a time. Training/inference never contend uncontrolled.

---

## 15. Dashboard UI

| Workspace | Function |
|---|---|
| Models | discover/load/hot-swap; capability tier, VRAM fit, fingerprint |
| Skills/Train | pick template/custom; grounding+data config; launch; watch Crucible |
| Tune | pre-registered sweeps; profiler; joules/correct-answer |
| Infer/Chat | guarded chat; mode select; live entropy/logit-lens; repair; halt |
| Grow | autonomy toggle; failure feed; growth timelapse; proposal approval; morning report |
| Evidence/Verify | receipt browser; one-click CPU verify; replay; revert |
| System/PulseFlow | homeostasis; budget; agent brief; degradation flags |

**UX:** install→load→(pick skill)→train→approve mount→chat. **Morning report:** *"3 patterns found, 2 skills verified (0 human labels), A mounted (+18pp, 0 regressions), B honestly stalled (reason). Base byte-identical. One-click revert."*

---

## 16. API / CLI / SDK

**REST/WS:** `/models`, `/models/load`, `/skills`, `/train`, `/tune/sweep`, `/infer`(WS), `/grow/start|stop`, `/organs/mount|revert`, `/receipts`, `/verify`, `/system/pulseflow/agent_brief`.
**CLI:** `organforge serve|verify|train|tune|infer|mount|revert|export-bundle|verify-bundle`.
**SDK:** `Workbench.load/train/infer/mount/revert/verify`.

---

## 17. Data Model (SQLite DDL, abridged)
```sql
models(id, family, n_params, d_model, n_layers, fingerprint, capabilities_json, tier);
skills(id, spec_json, grounding_json, core_spec_hash, core_status);
organs(id, skill_id, slot, manifest_hash, status, mounted_at);
receipts(id, manifest_hash, verdict, void, metrics_json, cost_json, sha256, event_id);
events(seq, prev_hash, hash, type, payload_json, ts);           -- hash-chained
revertable(id, organ_id, table_snapshot, created_at);
budget(id, dimension, charged, cap, termination_reason);
```

---

## 18. Hardware Tiers & Auto-Config
| Tier | Example | Runs |
|---|---|---|
| 10GB GPU | RTX 3080 | 0.5–1.7B bf16 train+infer; 7B-Q4 infer; full small-host A+B |
| CPU-only | any laptop | Tier A small GGUF; **all verification**; X-ray (0 VRAM) |
| Cloud degraded | BYOK | Tier A only; flagged, no KL=0 (G7) |

Auto-config: VRAM probe→quant recommendation→I0 pre-flight→tier badge. Never silently relax a bit-identity gate; redefine pre-run or HOLD.

---

## 19. Build Phases & Acceptance (gap-closure mapped)

| Phase | Deliverable | Acceptance | Closes |
|---|---|---|---|
| 0 | bus contract, I0, F-G0 anchor, log, verifier | reproduce B0 ±1 item, KL=0 | — |
| 1 | adapters+conformance, Tier A, sandbox | C1–C5 pass; CRUXEval/HumanEval repair; escape-fuzz contained | G5,G7 |
| 2 | core admission, grounding, socket train, Crucible | N/N exactness; grounding≥floor; B0 gates; shams collapse | G2,G4 |
| 3 | conservative composition, interference panel | recall≥0.90, false-fire=0, route-steal=0 | G1 |
| 4 | tuning, profiler, PulseFlow, GPU arbiter, crash recovery | pre-registered sweeps; joules; crash-consistent | G7 |
| 5 | Mind kernel, guided self-bootstrap | 0-label induction; human-approved mount; revert; firewall | G3 |
| 6 | autonomy flag (S10-G1), composition research track | end-to-end 0-label, replayable, revertible; benches pass | G3,G1 |

**Seven-point finish-line package** (one sealed, one-command artifact): (1) punch-above-weight on pre-registered official slice, zero CoT, cost column; (2) non-interference; (3) certifiable capability; (4) portability ≥2 families, identical hashes; (5) one machine/one command/offline verify; (6) corrigible growth 0-labels; (7) governed truth. Items 1–5 reproduce proven atoms; 6–7 gated research — honest HOLDs publishable.

---

## 20. Non-Claims (UI banners)
Checkable-fraction gains only; quiet semantic tasks pass through (Law 20); generation host-bound; outcome-only supervision stalls (S11); composition conservative; router statistical (false-fire=0); Genesis educational; "artificial cognition" = engineering discipline, not a mind; no consciousness claims.

---

## 21. Repository & Stack
```
organforge/{bus,core,mind,adapters,train,tune,infer,evidence,dashboard,cli,install}
core/reference/   # vendored MIT NCPU module (cross-check only)
mind/senars_adapter/  # optional
```
Python 3.10+, FastAPI, PyTorch+transformers+PEFT, llama-cpp-python, bundled SPA, SQLite(WAL), stdlib verifier, OS-isolated sandbox. Packaging: `pip install organforge`, one-click installers, optional Docker.

---

## 22. Risk Register & Research Tracks
| Risk | Mitigation | Track |
|---|---|---|
| Composition interference | conservative single-active + interference panel | `experimental.composition` (S-comp) |
| Wild grounding | grounding gate; HOLD below floor | sensory-socket research |
| Autonomy safety | ratchets + S10-G1 gate; GUIDED default | autonomy flag |
| Custom-core truth | CERTIFIED/PROVISIONAL split | formal/property oracles |
| Sandbox escape | OS isolation + escape-fuzz | continuous fuzzing |

---

**Verdict posture.** v1.0 is **complete and implementable for the deliverable scope** — every audit gap is closed with a concrete mechanism, gate, or honest re-scope. The full autonomous, arbitrary-skill, simultaneous-composition vision remains a **gated research program**, specified but disabled until its pre-registered tests pass. That is the discipline applied to itself: the spec ships what it can prove, gates what it cannot, and names every boundary. Build Phases 0–2 first (a real, safe, deliverable wrapper); composition and autonomy follow the ratchets, never the reverse.
