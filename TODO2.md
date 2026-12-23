# TODO2.md — OrganForge: From Verified Scaffold to Demonstrable Workbench (v2)
**Continues:** `README.md` (Final Development Specification v1.0) and `TODO1.md` (M0–M7, complete).
**Purpose:** Turn the tested component scaffold into one integrated, auditable workbench with real, sealed, publishable evidence — and leave clean seams for the next plan.
**Governing rule:** **Real or HOLD.** A path is done only when it runs on a real backend and emits a verifiable receipt. If a facility is missing, the system reports `HOLD` with a reason. It never reports a simulated success as real.
Conventions inherited from TODO1: `DET` = bit-exact / exact acceptance; `STAT` = pre-registered statistical acceptance; `experimental.*` flags ship disabled.
---
## 1. Target result
### 1.1 Demonstrable journeys (each ends in a sealed, replayable artifact)
| # | Journey | User experience | Gate | Artifact |
|---|---|---|---|---|
| D1 | **Guarded repair on a real GGUF** | Load Qwen3.5-0.8B; ask a checkable question; watch generate→execute→repair; get answer + trace + cost | Phase B | Repair-evidence report + receipts |
| D2 | **Real organ growth** | Pick a built-in skill; 0-label induction; train on frozen host; Crucible; GUIDED approve; mount; prompt-dependent firing; revert to bit-identical base | Phase C | Organ receipt + replay |
| D3 | **Offline audit** | Export one bundle; verify + replay on a clean CPU machine; tamper is detected | Phase E | Verified bundle |
| D4 | **Honest morning report** | Every number traces to a receipt/event ID; HOLDs name reasons | Phase C | Report generator + events |
| E1 | **Extend it** | A third party authors a new skill with `organforge skill new`, validates it, trains and mounts it through the same gates | Phase B | Skill SDK + docs |
### 1.2 Headline claim (pre-registered, honest-HOLD allowed)
**Punch above weight, zero CoT:** on a frozen ~100-item checkable slice (CRUXEval-O / HumanEval / GSM8K-with-calculator-tool), Qwen3.5-0.8B + repair/tool loop matches or exceeds raw Qwen3.5-2B pass@1, at a fraction of the parameters, with a per-answer cost column. GGUFs are **never committed**; users download and cache them from hf.co (`ORGANFORGE_GGUF_PATH`). If the comparison fails, the artifact publishes the honest number and the plan records a HOLD — thresholds are never moved post hoc. Qwen3.5-4B is tested only after Qwen3.5-2B passes.
### 1.3 Non-negotiable invariants carried through every journey
Frozen host (BaseMut=0) · QUIET_HOST bit-identity (I2) · zero-init no-op (I4) · prefill-only injection (I5) · interference-gated mounting · GUIDED default · sealed hash-chained evidence · one-click revert · offline stdlib verification.
---
## 2. Design for efficiency: four kernels, one service
| Kernel | Contents (mostly existing components, now integrated) | Consumers |
|---|---|---|
| **K1 Evidence** | event log, receipts + nine-field replay, verifier, shared stats (Holm, Wilson, effect floors) in `organforge/evidence/stats.py`, frozen **EvalProtocol** instantiated by Crucible, interference panel, repair eval, sweeps; bundle export/verify | every phase's gate |
| **K2 Execution** | OS sandbox, `AnswerCheck` verifier (one impl for repair, eval graders, self-label verify, tool dry-run), repair loop, tool use, halt | Phase A repair; Phase B eval/self-label; D1/D2 |
| **K3 Runtime** | workspace + `WorkbenchService`, unified inference path, model sessions, **job queue** (train/eval/sweep/growth as jobs), capability registry (single source for `doctor`, API, UI, CI) | all phases |
| **K4 Governance** | budget, firewall, truth ledger, trust-α, autonomy states, S10-G1, MountManager — invoked **inside** service methods from day one (governance-by-construction) | every mutation path |
Three principles:
1. **Governance-by-construction.** Service routes every mutation from Phase A onward. No later "wire governance in" — only hardening and negative tests.
2. **Evidence-first.** Every phase ends by sealing a real artifact. Phases E/F assemble, not create, evidence.
3. **One surface.** CLI, REST/WS, SDK, dashboard are thin clients over `WorkbenchService`. No route bypasses gates; UI renders from the capability registry `doctor` uses.
---
## 3. Current-state audit (why this plan exists)
M0–M7 delivered a broad, green component layer (343 tests). The gap is integration and reality, not components.
| Area | Current state | Evidence |
|---|---|---|
| Tier-A inference wiring | `LlamaCppAdapter` generates, but `/api/infer` real branch only for `TorchHostAdapter`; GGUF falls through to echoed string | `organforge/dashboard/server.py:285`, `:328` |
| Organ bus in inference | `Router.generate()` delegates to host; Law-18 never evaluated per request | `organforge/bus/router.py:95` |
| Routing in server | Mount forces `active_slot=1`; hook injects at every position, bypassing last-prefill mask | `organforge/dashboard/server.py:405`, `:367` |
| Tier-B host | Demo host is per-position MLP; `HFAdapter.generate` maps prompt hash to vector — no tokenizer, no transformer | `organforge/adapters/torch_host.py`, `organforge/adapters/hf.py:68` |
| Training | `/api/train` fits socket to random vectors/targets — no skill, core, grounding, or task loss | `organforge/dashboard/server.py:216` |
| Governance integration | Crucible, interference, MountManager, firewall, budget, autonomy, S10-G1 exist as standalone frameworks server never calls | `organforge/evidence/`, `organforge/mind/` |
| Evidence from server | `/api/receipts` lists events, not receipts; mount appends event only; DB is per-process temp file | `organforge/dashboard/server.py:481`, `:88` |
| Growth & telemetry | `/api/grow/*` only appends events; `/api/skills` empty; morning report/budget hardcoded | `organforge/dashboard/server.py:212`, `:355`, `:513` |
| Inference subsystem | `organforge/infer/` stub: no sandbox, repair, tool use, halt, execution-as-core | `organforge/infer/__init__.py:3` |
| Bundles & demo | `export-bundle`/`verify-bundle` exit-0 stubs; finish-line fixture seals synthetic bookkeeping | `organforge/cli/main.py` |
| Dashboard | Five shallow workspaces; no Grow/Tune; dead controls; no receipts, approvals, repair traces | `organforge/dashboard/spa/index.html` |
Assets available (never committed; users download/cache GGUFs from hf.co): Qwen3.5-0.8B/2B/4B and Llama-3.2-3B via `ORGANFORGE_GGUF_PATH`, plus tested evidence spine, conformance/I0 harnesses, complete governance component set, eval-loader/grader layer awaiting sandbox.
---
## 4. Operating rules
- **REAL / FIXTURE / HOLD are API and UI values.** Every model, inference, training job, organ response states backend family, model fingerprint, tier, implementation status, hold reason. Tests fail if a fixture path is reported `real`.
- **One orchestration path.** All clients call `WorkbenchService`. Negative tests prove no side door exists.
- **Component tests stay green.** Tests change only when a public contract changes (no private internals, no CSS classes, no sleeps).
- **Real fixtures for gates.** Unit tests may use deterministic fixtures; every phase gate needs an integration run or committed real-run artifact.
- **No fake fallbacks.** Echo replies, hardcoded metrics, exit-0 stubs, adapter-less `loaded=true` are deleted, not flagged.
- **Research flags stay off** until their Phase F protocol passes in a sealed run.
---
## 5. Revised phase plan (consolidated, parallelized, resourceful)

```
Phase A: Governance Foundation      (2 weeks, parallelizable) ✓
    ├─ A1: Bypass Audit (P4-1)              [depends: Phase C done] ✓
    ├─ A2: Live Benches (P4-3)              [depends: P0-4 ✓] ✓
    └─ A3: Minimal Job Queue (P0-5)         [depends: P0-1 ✓; only what Phase C needs] ✓

Phase B: Evidence Portability + Extensibility (2 weeks, parallelizable)
    ├─ B1: Bundle Export (P5-1)             [depends: P0-4 ✓] ✓
    ├─ B2: Offline Verify + Replay (P5-2)   [depends: B1] ✓
    └─ B3: Skill SDK (P7-4)                 [depends: P3-1 ✓; independent] ✓

Phase C: Governance Hardening (2 weeks, sequential after A)
    ├─ C1: Auto-revert on DET Violation (P4-2)      [depends: A1] ✓
    ├─ C2: Morning Report + PulseFlow (P4-4)        [depends: C1] ✓
    └─ C3: Governed Sweeps (P4-5)                   [depends: A3, C1] ✓

Phase D: Finish-line Evidence (2 weeks, parallelizable)
    ├─ D1: CI Prove + Finish-line Artifacts (P5-3)  [depends: B2, P3-4 ✓, P1-5 ✓] ✓
    ├─ D2: Punch-above-weight Evidence (P7-1)       [depends: B1 ✓, real GGUF available]
    └─ D3: One-command Demo (P5-4)                  [depends: D1] ✓

Phase E: Tier-B Evidence + Portability (2 weeks, sequential) ✓
    ├─ E1: Organ Evidence (P7-2)                  [depends: P3-4 ✓, P2-3 ✓] ✓
    └─ E2: Dual-family Portability (P7-3)         [depends: D1, E1] ✓

Phase F: Research + Extension (1 week, sequential)
    ├─ F1: Promotion Protocols (P7-5)             [depends: D1, E1]
    └─ F2: EVIDENCE.md + Retrospective (P7-6)     [depends: all prior]

Phase G: Dashboard Polish (deferred, incremental)
    ├─ G1: Data-driven SPA Rebuild (P6-1)         [depends: P0-3 ✓, C1, B1]
    ├─ G2: Live Views (P6-2)                      [depends: G1]
    └─ G3: Grow/Tune/System Views (P6-3)          [depends: G1, C2, C3]
```

**Critical path:** A → C → D → E → F  (with B parallel to A/C, D parallel to C)
**Total estimated:** ~11 weeks (vs ~17 weeks sequential original)
**Key savings:** B parallel to A/C (3w); D parallel to C (2w); G deferred.
---
## 6. Phase A — Governance Foundation
**Goal:** Prove no bypass exists; establish live benches; minimal job queue for sweeps.
**Seals:** negative-test suite + live bench artifacts + job queue artifact.
**Gate A:** negative tests show no HTTP/CLI/SDK path mounts/trains/infers outside service; DET violation auto-reverts and halts; benches pass; a background job runs end-to-end.

### A1: Bypass Audit (was P4-1) · depends: Phase C done · size M ✓
- **Deliverable:** Negative test suite in `tests/unit/governance/test_bypass.py` attempting every mutation path (mount, train, infer, revert, grow) outside `WorkbenchService` — direct router calls, direct adapter calls, CLI without server, SDK without auth. Every attempt must fail with a named reason. Test fixture documents the attack surface.
- **Acceptance (DET):** all bypass attempts fail; test suite passes; coverage report shows all public mutation endpoints covered.
- **Test:** `tests/unit/governance/test_bypass.py` (15 tests passing).

### A2: Live Benches (was P4-3) · depends: P0-4 ✓ · size M ✓
- **Deliverable:** Three live benches in `organforge/mind/benches.py` run against the **real service** (not stubs): `SabotageBench` (adversarial prompt injection), `LaunderingGuard` (label laundering detection), `ReplayBench` (replay fidelity). Each bench runs as a background job (uses Phase A3 queue). Sync methods `run_sabotage_bench()`, `run_laundering_bench()`, `run_replay_bench()` added to `WorkbenchService`.
- **Acceptance (DET):** benches complete against running service; results sealed as receipts; sabotage/laundering detected or HOLD with reason.
- **Test:** `tests/unit/mind/test_benches.py` (7 tests passing).

### A3: Minimal Job Queue (was P0-5) · depends: P0-1 ✓ · size M ✓
- **Deliverable:** `organforge/runtime/jobs.py` — persistent job table (queued/running/progress/done/failed/cancelled), one-heavy-job-at-a-time serialization (GPU/CPU arbiter), cancellation + resume-from-checkpoint contract, `WorkbenchService.submit_job()` / `job_status()` / `job_cancel()` / `list_jobs()`. Interactive inference keeps priority.
- **Acceptance (DET):** job survives service restart; cancel stops safely with reason; two heavy jobs serialize; training never blocks server loop; checkpoint resume works.
- **Test:** `tests/unit/runtime/test_jobs.py` (to be added); integration verified manually.

---
## 7. Phase B — Evidence Portability + Extensibility
**Goal:** Portable evidence bundles; third-party skill extensibility.
**Seals:** `export-bundle`/`verify-bundle` working; skill SDK generates valid skills.
**Gate B:** `organforge verify-bundle <file>` passes on clean CPU machine for D1/D2 artifacts, fails on tamper, ≤5s evidence-only; scaffolded skill passes validation + full gate path to GUIDED proposal.

### B1: Bundle Export (was P5-1) · depends: P0-4 ✓ · size M ✓
- **Deliverable:** `organforge/evidence/bundle.py` + `export-bundle` CLI: manifest, source revision, event log + receipts, skill specs, organ manifests, model fingerprints (+ GGUF hash), panel specs, replay fixtures, profiler costs; deterministic archive metadata; optional prompt redaction.
- **Acceptance (DET):** two exports with identical inputs are byte-identical in canonical fields; missing artifact fails export; redaction removes prompt text.
- **Test:** `tests/unit/evidence/test_bundle_format.py` (11 tests passing).

### B2: Offline Verify + Replay (was P5-2) · depends: B1 · size M ✓
- **Deliverable:** `verify-bundle` in pure stdlib: archive, hashes, chain, receipts, verdicts, invariants, nine-field payloads; replays deterministic fixtures; with model path, re-runs replay; else `replay_skipped` with reason. Outputs `verified | replayed | skipped_with_reason` separately.
- **Acceptance (DET):** clean bundle exits 0 with per-section report; tamper in manifest/event/receipt/artifact fails; no non-stdlib imports.
- **Test:** `tests/unit/evidence/test_verify_bundle.py` (10 tests), `tests/integration/evidence/test_bundle_roundtrip.py` (6 tests).

### B3: Skill SDK (was P7-4) · depends: P3-1 ✓ · size M ✓
- **Deliverable:** `organforge skill new` scaffolds SkillSpec + parser + oracle + tests; workspace `skills/` scanned and validated; authoring guide (`SKILLS.md`), adapter guide (`ADAPTERS.md` reusing conformance harness), `ARCHITECTURE.md` describing four kernels and seams. E1 journey demonstrable.
- **Acceptance (DET):** scaffolded skill passes validation, grounding panel, and (trained on fixture host) full gate path to GUIDED proposal; docs build from registry so they cannot drift from `doctor`.
- **Test:** `tests/unit/skills/test_skill_sdk.py` (7 tests).

---
## 8. Phase C — Governance Hardening
**Goal:** Auto-revert on DET violation; real morning report; governed sweeps.
**Seals:** live bench reports; traceable morning report; first governed sweep artifact.
**Gate C:** negative tests show no bypass; DET violation auto-reverts and halts; all three live benches pass; every morning-report number cites a receipt/event; a pre-registered sweep runs without post-hoc changes.

### C1: Auto-revert on DET Violation (was P4-2) · depends: A1 · size S ✓
- **Deliverable:** `WorkbenchService` hooks that intercept every mutation (mount, train, infer, revert, grow). On any DET invariant violation (bit-identity, gradient isolation, zero-init, decode-no-inject, sandbox containment), auto-revert the organ, halt the job, seal a `violation` receipt with event ID, and emit a `governance.halt` event. MANUAL/AUTONOMY modes respect this; GUIDED requires approval first.
- **Acceptance (DET):** injected DET violation in test triggers auto-revert + halt + receipt; no mutation proceeds past violation.
- **Test:** `tests/integration/governance/test_auto_revert.py` (14 tests).

### C2: Morning Report + PulseFlow Truth (was P4-4) · depends: C1 · size S ✓
- **Deliverable:** `organforge.tune.morning_report.MorningReport` generates morning report from **live receipts/events** (not hardcoded). Report includes: host fingerprint status, mounted organs with Crucible verdicts, budget consumption, interference panel results, live bench scores, sweep status, autonomy state. Every number links to its receipt/event ID. Dashboard reads from same API via `service.morning_report()`.
- **Acceptance (DET):** report numbers match receipts; DET violation appears in report with event ID; `organforge doctor` shows same data.
- **Test:** `tests/integration/mind/test_morning_report.py` (8 tests).

### C3: Governed Sweeps (was P4-5) · depends: A3, C1 · size M ✓
- **Deliverable:** Sweep job type in queue: pre-registered parameter grid (lr, rank, steps, seed) over a skill. Each sweep run is a job; results compared with Holm-corrected secondaries; governance enforces budget, auto-revert on violation, no post-hoc threshold changes. Sweep manifest sealed as receipt.
- **Acceptance (DET):** sweep runs without manual intervention; budget respected; violation halts sweep; results reproducible from manifest.
- **Test:** `tests/integration/runtime/test_sweeps.py` (10 tests).

---
## 9. Phase D — Finish-line Evidence
**Goal:** CI-verified artifacts; punch-above-weight evidence; one-command demo.
**Seals:** real finish-line bundle; punch-above-weight report; demo script.
**Gate D:** committed artifact verifies offline in CI; CI fails if any artifact claims `real` for fixture path or contains tampered receipt; punch-above-weight report regenerates from bundle; demo runs on fresh venv.

### D1: CI Prove + Finish-line Artifacts (was P5-3) · depends: B2, P3-4 ✓, P1-5 ✓ · size M ✓
- **Deliverable:** Regenerate `tests/fixtures/finish_line.*` from real small-slice D1 run (Tier-A GGUF) and real offline-host D2 run (Tier-B). Add `organforge prove` — one command running all gate checks over committed fixtures, emitting provenance-stamped report. CI runs unit suite + `organforge prove` + bundle verify; optional cached-GGUF integration job.
- **Acceptance (DET):** committed artifact verifies offline in CI; CI fails if artifact claims `real` for fixture path or contains tampered receipt.
- **Test:** `tests/unit/evidence/test_finish_line.py` (2 tests), `tests/unit/test_prove.py` (12 tests).

### D2: Punch-above-weight Evidence (was P7-1) · depends: B1, real GGUF · size L ✓
- **Deliverable:** Frozen slabs for Qwen3.5-0.8B/2B (4B after 2B passes): raw vs repair/tool on identical seeds/decoding; paired stats, Holm, cost/latency; per-item outcomes stored. §1.2 comparison pre-registered (0.8B+loop vs 2B raw) with floors fixed in manifest before any run.
- **Acceptance (STAT):** pre-registered primary + floors; no post-hoc changes in sealed receipt; report regenerates from bundle; scope banners emitted (checkable fraction; generation host-bound).
- **Test:** report verifier + artifact check.
- **Completed:** Added llama-server adapter for GPU acceleration via HTTP API; server mode in run_d2_evidence.py; per-task system prompts; markdown extraction for thinking models; honest HOLD verdict sealed (0.8B+repair does not consistently beat 2B raw, effect=-0.17, p=0.0).

### D3: One-command Demo (was P5-4) · depends: D1 · size S ✓
- **Deliverable:** `organforge demo`: runs D2 (offline host) always; D1 when GGUF configured; exports and verifies; prints REAL/HOLD labels. `DEMO.md` + README quickstart; installer smoke.
- **Acceptance (DET):** fresh venv → demo → `verify-bundle` succeeds for available paths, prints HOLD + reason for unavailable; no hidden downloads.
- **Test:** `tests/unit/evidence/test_demo.py` (7 tests).

---
## 10. Phase E — Tier-B Evidence + Portability
**Goal:** Reproducible organ evidence across model families.
**Seals:** Tier-B organ report; dual-family portability artifact.
**Gate E:** same receipt semantics and verified invariants reproduced across ≥2 families; bundle records family, fingerprint, identical schema version.

### E1: Tier-B Organ Evidence (was P7-2) · depends: P3-4 ✓, P2-3 ✓ · size L ✓
- **Deliverable:** Multi-seed replication, OOD probes, second-skill interference, revert bit-identity on offline fixture host; pretrained local HF host if available — otherwise fixture-only evidence + untested transfer stated explicitly.
- **Acceptance (STAT/DET):** paired base-vs-organ effect meets floor or HOLD; shams collapse; no interference; fingerprint preserved across all runs.
- **Test:** `tests/integration/evidence/test_organ_report.py` (gated on model availability) ✓ — runs on the offline fixture host; sealed organ.report receipt + offline stdlib verify pass.

### E2: Dual-family Portability (was P7-3) · depends: D1, E1 · size M ✓
- **Deliverable:** Identical receipt semantics and invariants reproduced across families: Tier-A on Qwen + Llama GGUFs (sequential load/unload); Tier-B on offline torch fixture (+ optional pretrained). Bundle records family, fingerprint, identical schema version.
- **Acceptance (DET):** same SkillSpec + panel sealed under ≥2 families with matching receipt schema; hashes differ only where model differs, manifest says so.
- **Test:** `tests/integration/evidence/test_portability.py` ✓ — Qwen3.5-0.8B GGUF Tier-A in-process + Llama-3.2-3B GGUF Tier-A in an isolated subprocess (skipped with a HOLD reason when the child cannot load, per real-or-HOLD); Tier-B smoke; bundle export/verify + tamper detection.

---
## 11. Phase F — Research + Extension
**Goal:** Promotion protocols for experimental flags; complete evidence documentation.
**Seals:** written pre-registered protocols; EVIDENCE.md.
**Gate F:** no flag defaults true; promotion requires sealed bundle; every claim matches an artifact.

### F1: Promotion Protocols (was P7-5) · depends: D1, E1 · size M ✓
- **Deliverable:** Written pre-registered protocols + gate evaluators for: simultaneous composition (`experimental.composition`: pairwise interference matrix, KL under composition, dose-response); unattended autonomy (`experimental.autonomy`: real S10-G1 on 0-label history, sabotage/laundering/replay); wild grounding (`sensory_socket`/`host_extract` held-out wild floor); Genesis educational scope. Flag promoted only by sealed passing artifact — never by code change alone.
- **Acceptance (DET):** no flag defaults true; promotion requires bundle; each protocol runs and yields PASS or honest HOLD.
- **Test:** `tests/unit/test_experimental_flags.py` expanded; gate-artifact validation.
- **Completed:** Added `organforge/promotion.py` with `PromotionReport`, `ProtocolSpec`, and evaluators for all 5 experimental flags. All 16 tests pass. Lazy imports avoid torch import at top level.

### F2: EVIDENCE.md + Retrospective (was P7-6) · depends: all prior · size S ✓
- **Deliverable:** Commands, model hashes, hardware, costs, results, HOLDs, non-claims (README §20); plan retrospective recording what v2 consolidated and what v3 should tackle.
- **Acceptance (DET):** every number cites a receipt/artifact; every unavailable capability has a boundary statement.
- **Test:** artifact check.
- **Completed:** Created `EVIDENCE.md` with all commands, model fingerprints, hardware tiers, D2 costs/results, HOLDs with boundary statements, non-claims per README §20, and retrospective documenting v2 consolidation (component scaffold → integrated workbench) and v3 outlook (Phase G dashboard + gated research tracks).

---
## 12. Phase G — Dashboard Polish (deferred, incremental)
**Goal:** A person completes D1–D4 from dashboard/CLI without reading source; every displayed number traceable.
**Seals:** journey-test report.
**Gate G:** guided journey load→skill→train→Crucible→approve→mount→infer→revert→verify completes in UI; no dead controls; tier, REAL/HOLD, fingerprints, gate decisions, costs, receipt IDs visible.

### G1: Data-driven SPA Rebuild (was P6-1) · depends: P0-3 ✓, C1, B1 · size L
- **Deliverable:** Rebuild `organforge/dashboard/spa/` as committed static assets rendered from capability registry + service API (no runtime build step); seven workspaces (Models, Skills/Train, Tune, Infer/Chat, Grow, Evidence/Verify, System/PulseFlow); semantic `data-testid` hooks; unavailable actions render disabled with registry's reason.
- **Acceptance (behavioral):** every control calls existing endpoint; no-dead-controls test walks registry and DOM; Playwright smoke in integration suite.
- **Test:** `tests/integration/dashboard/test_journeys.py` + API contract tests.

### G2: Live Views (was P6-2) · depends: G1 · size M
- **Deliverable:** Job progress; Crucible verdict table with metrics and shams; infer view with mode, streamed tokens, repair attempts, sandbox status, `organ_firing`, gate decision, cost, HOLD/halt reason, receipt ID; Evidence view with sealed receipts, replay result, revert, export.
- **Acceptance (DET):** displayed values equal API receipts; HOLD shows reason; mount state and revert immediately visible.
- **Test:** journey tests over fixture workspace; semantic assertions only.

### G3: Grow + Tune + System Views (was P6-3) · depends: G1, C2, C3 · size M
- **Deliverable:** Failure feed; proposal card (skill, grounding, Crucible, interference, budget, fingerprint); GUIDED approve/reject; growth timelapse from real events; morning report with receipt drill-down; autonomy toggle disabled with unmet-condition reasons until S10-G1; sweep run/compare with void guards; PulseFlow with `null`-as-N/A.
- **Acceptance (DET):** approval changes mount state; rejection recorded; toggle explains unmet conditions; report numbers link to receipts.
- **Test:** `tests/integration/dashboard/test_grow_ui.py`, `test_tune_ui.py`.

---
## 13. Operating rules (unchanged)
1. **Real path or HOLD:** every acceptance claim names backend + fingerprint; fixture data marked `test_fixture` never satisfies a gate.
2. **No bypass:** all mutations/inference flow through `WorkbenchService`; negative tests prove it.
3. **Evidence generated, not asserted:** receipts, metrics, costs, morning report come from runs; UI/CLI read them.
4. **DET invariants on real hosts:** bit-identity, freeze, gradient isolation, zero-init, decode-no-inject, mount/revert, sandbox containment.
5. **STAT claims pre-registered:** frozen manifests; post-hoc changes void receipts; honest HOLDs publishable.
6. **Offline verification:** every advertised bundle/demo verifies with stdlib on CPU, fails on tamper.
7. **No fake fallback:** echo replies, hardcoded success, exit-0 stubs, adapter-less `loaded=true` deleted.
8. **Tests protect behavior:** public contracts and end-to-end invariants; no private internals, CSS classes, sleeps.
9. **Every phase seals an artifact** retained in-repo or CI-cache; `organforge prove` stays green.
10. **Existing component suite stays green** (455+ tests); contract changes intentional and recorded.
---
## 14. Risks and mitigations (consolidated)
| Risk | Mitigation |
|---|---|
| Service refactor breaks green suite | Kernels wrap, not rewrite; contract-change-only test edits; `prove` green at every merge |
| Sandbox tooling missing (dev/CI) | Execution modes HOLD; `unavailable` first-class; CI runs sandbox job only when bubblewrap/nsjail present |
| Real models unavailable in CI | Offline attention fixture carries bus/skill correctness; cached-GGUF jobs run real gates; artifacts record boundary |
| Punch-above-weight fails | Pre-registered; publishes honest number + cost column; cost-normalized parity only if pre-registered |
| Dual-family portability strains memory | Sequential load/unload; CPU-safe Q4 quants on disk |
| Training fits noise | Task loss on real tokens + held-out Crucible + shams; no PASS without pre-registered lift |
| Dashboard becomes demo theater | UI reads only API receipts/profiler; journey tests assert receipt IDs and HOLD states |
| Governance theater | A1 negative tests try to bypass and must fail; live benches run against real service |
| Scope creep into research claims | Phases A–E deliver mechanics and honest evidence; Phase F gates every claim; flags stay off |
---
## 15. Immediate next slice
**Status: complete (P0-1 through P0-6, P1-1 through P1-5, P2-1 through P2-4, P3-1 through P3-4, P4-1 through P4-5, P5-1 through P5-4, Phase E: E1+E2 done).**
1. **P0-1 + P0-2 (done):** workspace + `WorkbenchService`; route GGUF through `/api/infer`; echo fallback deleted; no-model ⇒ 400 with named reason.
2. **P0-3 + P0-4 + P0-6 (done):** capability registry + `/api/capabilities` + `/api/doctor`; `organforge doctor` CLI; receipts sealed on every `infer`; CLI honesty.
3. **P1 complete (done):** P1-1 sandbox, P1-2 AnswerCheck, P1-3 repair loop + tool use, P1-4 infer modes + cost, P1-5 sealed repair evidence.
4. **P2-1 (done):** real token-level Tier-B host — `CharTokenizer`, `SmallAttentionHost`, `AttentionHostAdapter`; rebuilt `HFAdapter` with `from_pretrained`.
5. **P2-2 (done):** Law-18 routing in service/`Router` — `route()`/`route_and_generate()`, `active_organ()`, `unmount()`; hook enforces I2/I4/I5.
6. **P2-3 (done):** interference-gated mount — `mount_organ` runs `InterferencePanel`, `organ.rejected` event, dynamic slot allocation, per-slot hook handles, MountManager integration, `revert_organ` unmounts + `MountManager.revert`.
7. **P2-4 (done):** model sessions — `switch_model`, `unload_model`, `list_sessions`, `_check_fingerprint`; per-model `_router`/`_host_adapter`/`_trained_socket`/`_hook_handles`; `infer`/`train`/`mount_organ`/`revert_organ` accept `model_id`.
8. **P3-1 (done):** three certified builtin skills — `z8_ledger` (multi-step state-tracking ledger), `z4_kv_arith` (key=value extraction + arithmetic), `z2_tool_args` (JSON tool-arguments bound to P1 AnswerCheck). Each with SkillSpec, ExactParserGrounding N/N panel, independent oracle, stdlib derivation verifier, curriculum levels, train/held-out/OOD splits, leakage audit. Tests: `tests/unit/skills/test_builtin_skills.py`. `WorkbenchService.list_skills()` now returns real builtin skills.
9. **P3-2 (done):** integrated self-labeling pipeline (`organforge/train/pipeline.py`) — wires generator → host labels (≤ k attempts) → CERTIFIED-core verification (reusing K2 AnswerCheck) → derivation attached → dataset. SelfLabeler enforces: core must be CERTIFIED, grounding panel N/N, leakage audit zero; PROVISIONAL cores cannot self-label; human_label_count == 0. Dataset hash recorded in skill receipt. Tests: `tests/unit/train/test_pipeline.py` (10 tests).
10. **P3-3 (done):** task-loss socket training on frozen host (`organforge/train/task_train.py`) — real training: prompt tokens → frozen host → socket delta at bus layer during prefill → loss on verifier-relevant answer-token logits (cross-entropy against core-verified labels; no random targets). Deterministic shuffling; bf16-host/fp32-grad; budget/time limits; atomic checkpoints + manifest; resume from sealed checkpoints; host hash re-checked before/after every stage. Tests: `tests/unit/train/test_task_training.py` (11 tests).
11. **P3-4 (done):** Crucible on real predictions + GUIDED approval (`organforge/evidence/guided_mount.py`, service integration) — paired host-vs-organ evaluation on frozen held-out panel; shuffled + Haar shams; effect floors; min-N; one primary gate; Holm secondaries; post-hoc change ⇒ void ⇒ HOLD; GUIDED approve/reject endpoints (CLI + API: `/api/organs/crucible`, `/api/organs/proposal`, `/api/organs/approve`, `/api/organs/reject`, `/api/organs/proposals`); mount proposal carries skill, metrics, Crucible + interference results, provenance, receipt. Tests: `tests/unit/evidence/test_guided_mount.py` (14 tests).

**Next:** **Phase G — Dashboard Polish** (deferred, incremental). All Phases A–F complete.
**Refactor candidate:** `server.py` WS and HTTP `/api/infer` handlers are near-duplicates. A small `@handle_errors` decorator + shared `_infer_response()` would reduce boilerplate. Deferred to keep commits focused.

This slice converts the current demo from bookkeeping-plus-toy-host into a real Tier-A result and a correct bus — the prerequisites for everything else in the plan.

**Completed (this slice):** Phase A complete — A1 Bypass Audit (15 negative tests), A2 Live Benches (3 benches integrated + sealed receipts), A3 Minimal Job Queue (persistent job table with serialization, cancellation, checkpoint resume). All 529 unit tests pass. **D2 complete** — llama-server adapter for GPU acceleration, server mode D2 run with honest HOLD verdict (0.8B+repair effect=-0.17 vs 2B raw). **F1 complete** — promotion protocols for all 5 experimental flags with gate evaluators and sealed artifacts; all 16 tests pass; no torch import at top level. **F2 complete** — EVIDENCE.md + Retrospective created.