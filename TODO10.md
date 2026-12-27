# TODO10.md — OrganForge v10: Portable Certified Control Programs

**Plan revision:** v10.15 (Waves 0–4, W5–W9 declarative expansions, W10–W13,
and W14 unified runtime + reasoner contract complete; sealed state)
**Prepared:** 2026-12-26 · **Status:** §4 breakthrough MET; P0–P3, N1–N5, T7,
T6, C1+C2, C5, R1, T2, T1, T3, E2, E4+E5, E1, R2, R4 pilot, R4b–R4i
expansions, T9_36, and T9_37 sealed; 700 tests passing (89 skipped),
21 control-program manifests over 284 artifacts, integrity gate PASS.
**Close update (2026-12-27):** unsealed §10 rollout W15–W18 was superseded and
completed under TODO11 as sealed PASS probes `t9_38`–`t9_44`; no TODO10 W15–W18
work remains (see `TODO11.md` §0.1 and TODO11 gate).
**Baseline:** `453ab6c` / TODO9 v9 (228 bundles, 593 tests) → v10.3 sealed
state `fe8dee3` (243 bundles, 608 tests) → W0 (245 bundles, 620 tests) → W1
(248 bundles, 634 tests) → W2 (255 bundles, 652 tests) → W3 (261 bundles, 657
tests) → W4 (263 bundles, 660 tests) → W5 (265 bundles, 662 tests) → W6
(267 bundles, 664 tests) → W7 (269 bundles, 666 tests) → W8 (271 bundles, 668
tests) → W9 (273 bundles, 671 tests) → W13 (280 artifacts, 685 tests, 20
manifests) → W14 `t9_36`+`t9_37` (284 artifacts, 700 tests, 21 manifests,
`artifacts/todo9/todo10_integrity_gate.json`).
**Scope:** `organforge/` + `tools/`. Cached hosts ≤1.5B, RTX 3080 10 GB, CPU
fallback. **No host weight mutation; no history reinit; no prose-only claims;
no threshold loosening on sealed runs. Energy budget ≤15 min GPU per probe.**

---

## 0. Thesis and sealed achievement

TODO9 proved the tiny zero-init socket (0.00685% of the host) cannot emit an
algorithm but can move representation; exact cores certify 100% BBH boolean
and 91.36% GSM8K. **v10 premise:** the portable unit of capability is neither
a tensor nor a derivation — it is a **certified control program**:

```
Program = {
  manifest    : host-agnostic ControlProgramManifest (core refs + selector map + gate + verifier)
  controller  : ≤0.01% zero-init socket, trained ONLY to select a core or abstain
  cores       : independent exact executors + replay certifiers (10 sealed)
  pipelines   : authorized core chains with {prev} answer substitution
  protocol    : one token A..J (core) or Q (QUIET_HOST); every answer certified
  evidence    : derivation certificate + receipt (DB-bound or standalone JSON)
}
```

The controller selects; exact cores compute and certify; the manifest — not
the A/B tensor — transfers across hosts. One sealed manifest on 3 frozen hosts
with 0 wrong certified answers demonstrates the program transfers even where
32-label selector coverage varied by 0.5 pp.

**Sealed verdicts (do not re-litigate; full metrics in §7):**

| ID | Probe | Verdict | Headline |
|---|---|---|---|
| P0 | One-token CPR, 5 cores, 1 shared selector | **PASS** | 0.995 coverage, 0 false fires, 5/5 cores vs 1/5 competing sockets |
| P1 | Same manifest, 3 hosts | **HOLD** | 0 wrong certified, 0 false fires; 0.5 pp coverage spread (non-blocking) |
| P2 | Certified-answer economics | **PASS** | 1.000 certified accuracy, 2,405× faster than host generation |
| P3 | Semantic truth + receipt serving | **PASS** | 373/373 attacks detected; 0 unauthorized certified answers |
| N1 | Selector negatives + margin | **PASS** | 1.000 coverage, 0/300 injection selector fires |
| N2 | Runtime receipt serving | **PASS** | 40/40 offline-verified, 100% tamper detection |
| N3 | Expanded 10-core library | **PASS** | 10 cores, 1.000 coverage, 0 wrong certified, 55.7 s GPU |
| N4 | Standalone receipt verification | **PASS** | Offline verify with no DB; 6/6 tamper types detected |
| N5 | Certified pipelines | **PASS** | 30 two-step chains, 100% offline verify, 5/5 chained tamper |
| T7 | Golden receipt corpus | **PASS** | 50/50 valid verify, 178/178 mutations rejected, 10 cores/3 chains |
| T6 | Dual core cross-check | **PASS** | 0 disagreements over 26,472 eval+generated; 48,000/48,000 mutations rejected; 12/12 forced abstain |
| C1+C2 | Read-only SQL + CIDR/IP cores | **PASS** | 12 cores admitted, 1.000 coverage, 0 wrong certified, 6/6 SQL write/network attempts rejected |
| C5 | Certified pipeline planner | **PASS** | 3/3 chain types selected, 60/60 pipeline receipts offline-verified, 0 wrong certified |
| R1 | Paraphrase robustness | **PASS** | 0 wrong certified; coverage 0.946 overall; held-out template coverage published honestly |
| T2 | Merkle transparency receipts | **PASS** | 24 receipts/12 cores offline verify no DB; 11/11 tamper cases rejected |
| T1 | Multi-host unanimity (J) | **PASS** | 0 wrong certified; 2 disagreements abstain; agreement 0.990, coverage 0.990 |
| T3 | Signed manifest provenance | **PASS** | Ed25519 via `cryptography`; 12 signed serves; wrong/tampered rejected; unsigned refused by policy |
| E2 | Risk–coverage–cost frontier | **PASS** | 12-tau dev-only grid; 0 wrong certified, accuracy on covered 1.000; coverage 0.000–1.000 |
| E4+E5 | Serving SLA + batch efficiency | **PASS** | Runtime serve p50 6.89/p99 13.14 ms; batch outcomes equal sequential on 30/30 pipelines |
| E1 | Measured energy via NVML | **PASS** | RTX 3080 NVML: host gen 24,396 J, socket steering 24,030 J; CPU delegation `joules=null` |
| R2 | Noisy/distracted selector | **PASS** | Held-out distractors before/after/both; 1.000 coverage, 0 wrong certified, 0 false fires |
| R4 | Declarative core pilot | **PASS** | JSON-only safe DSL for `unit_convert`; 4,492/4,492 solver matches, 0 mismatches; 10/10 malicious specs rejected; existing digest unchanged |
| R4b | Declarative `date_arith` expansion | **PASS** | Safe date ops in DSL; 1,183/1,183 solver matches, 1,159/1,159 dual-path matches; 3,000/3,000 mutations rejected; 11/11 malicious specs rejected; digests unchanged |
| R4c | Declarative `json_query` expansion | **PASS** | Safe JSON ops/payload in DSL; 1,144/1,144 solver matches; 1,027/1,027 eligible dual-path matches; 3,000/3,000 mutations rejected; 12/12 malicious specs rejected; digests unchanged |
| R4d | Declarative `regex_extract` expansion | **PASS** | Safe regex/line ops + static pattern table; 1,062/1,062 solver matches; 1,053/1,053 dual-path matches; 3,000/3,000 mutations rejected; 12/12 malicious specs rejected; digests unchanged |
| R4e | Declarative `py_ast_eval` expansion | **PASS** | Safe arithmetic tokenizer/parser + dual evaluators; 1,061/1,061 solver matches; 1,032/1,032 eligible dual-path matches; 3,000/3,000 mutations rejected; 12/12 malicious specs rejected; digests unchanged |
| R4f | Declarative `cidr_arith` expansion | **PASS** | Whitelisted ipaddress/field primitives; 1,070/1,070 solver matches; 1,037/1,037 dual-path matches; 3,000/3,000 mutations rejected; 2 valid + 7 mutated frozen receipts; 12/12 malicious specs rejected; digests unchanged |
| R4g | Declarative `sql_query` expansion | **PASS** | Whitelisted read-only in-memory SQLite + payload parsing; 1,047/1,047 solver matches; 1,024/1,024 dual-path matches; 4,800/4,800 mutations rejected; 2 valid + 7 mutated frozen receipts; 12/12 malicious specs rejected; digests unchanged |
| C6 | Branching pipelines | **PASS** | Deterministic nested branches on fields/prev; 97/97 certified, 0 wrong, 0 route mismatches; 7/7 valid + 12/12 mutated frozen branch receipts; batch equals sequential; v1 linear receipts unchanged |
| R4h | Declarative boolean cores (`ast_boolean`, `bbh_boolean`) | **PASS** | Safe boolean tokenizer + two independent evaluators + line selection; 1,214/1,214 solver matches, 1,185/1,185 dual-path matches, 600/600 valid + 4,200/4,200 mutations, 4/4 valid + 32/32 mutated golden boolean receipts, 30/30 malicious specs rejected; digests unchanged |
| R4i+C4 | New declarative `calendar_arith` core | **PASS** | New 13th core (selector S) with hand-written oracle + pure-arithmetic dual path + DSL spec; 1,114/1,114 solver matches, 1,084/1,084 dual-path matches, 600/600 valid + 3,600/3,600 mutations, 4/4 valid + 14/14 mutated frozen receipts, 16/16 malicious specs rejected, 12 existing digests and sealed manifests unchanged |
| T9_36 | Unified `CoreRuntime` execution modes + envelope | **PASS** | One runtime across 10 declarative specs in `incumbent`/`declarative`/`dual`: 13,387 prompts 0 cross-mode mismatches, 0 cert-mode mismatches, dual disagreement/error abstains with no fallback, 100/100 malicious specs rejected at runtime, service/pipeline/CLI parity, legacy manifests/receipts/golden corpus unchanged |
| T9_37 | Reasoner/verifier loop + trace proofs | **PASS** | Manifest capability cards/tool schemas; 228/228 sealed-oracle replay match; 20/20 valid candidates accepted, 80/80 mutated + 8/8 adversarial rejected, 0 wrong acceptances; gsm8k gold rationale 2/2 valid/8/8 mutated; 403-entry trace verifies offline, 6/6 tamper rejected; mock success 22/22 vs baseline 2/22, repair 22/22, 0 wrong certified |

Three v10 discoveries shape the remaining plan: (1) **exact cores are the
capability boundary**, so breadth and soundness of cores dominate; (2) the
**receipt is the trust boundary**, not the controller; (3) **coverage and
false-fire rates are economic metrics**, while 0 wrong certified answers and
100% tamper detection are non-negotiable.

---

## 1. Frozen invariants and rules of evidence

Hard invariants — never relaxed in any future probe:

- **Soundness:** 0 wrong certified answers; 1.000 accuracy on covered items;
  derivation verified on every answer; no answer accepted without an exact
  core certificate.
- **Reversibility:** `BaseMut=0`, host grads all `None`, bit-identical revert,
  at-most-one-slot routing.
- **Trust:** 100% tamper detection on receipts, manifests, semantic attacks,
  and chained certificates; `organforge verify` must pass offline.
- **Selection discipline:** dev-only calibration/tuning (curriculum `dev`,
  GSM8K train, held-out rules); confirmation/OOD/test never tuned on.
- **Evidence:** every claim maps to a sealed `run.db` or workspace `db.sqlite`
  that verifies offline; `artifacts/todo9/preregistration.md` hash is bound
  into every manifest; `tools/verify_todo10.py` includes the gate.
- **Budget:** each probe runs once, pre-registered, ≤15 min GPU and ideally
  <10 min; no multi-hour sweeps; failed kill rule ⇒ publish exact metric and
  stop.

Reported-only (economic) metrics — published, not gated: verified coverage,
selector accuracy, false-fire rates, abstention rate, wall time/tokens per
certified answer, cross-host spread.

---

## 2. Unified architecture and reusable components

### 2.1 Single component map (reuse first, build second)

| Layer | Component | Reuse / extension rule |
|---|---|---|
| Core registry | `organforge/grounding/cpr.py` `CORE_SPECS`, `certify_core`, `verify_delegation_receipt` | Every new core is one entry + one solver; never fork the certifier |
| Exact solvers | `exact_core_solver.py`, `t9_verifier.py`, `exact_cores_extra.py` | Pure stdlib, independent replay; add a solver module, not a new loop |
| Manifest | `organforge/capability/control_program.py` `ControlProgramManifest` (v10.1) | Host-agnostic; `program_digest` covers core refs + selector map + gate + verifier + prereg |
| Pipelines | `organforge/capability/pipeline.py` `execute_pipeline`, `verify_pipeline_receipt` | Authorized chains with `{prev}` substitution; reuse per-step `certify_core` |
| Receipts | `organforge/evidence/receipts.py`, `event_log.py` | Sealed DB receipts; `verify_receipts_table` also checks verdict/manifest_hash columns |
| Merkle transparency | `organforge/evidence/merkle.py`, `event_log.py`, `receipts.py` | Domain-separated Merkle roots + inclusion proofs; offline verify; legacy DBs verify read-only |
| Signing | `organforge/capability/signing.py` | Detached Ed25519 over `program_digest`; audited `cryptography` only; pinned public key |
| Multi-host | `organforge/capability/consensus.py` | Unanimity policy; disagreement/insufficient hosts map to `QUIET_HOST` |
| Standalone verify | `organforge/evidence/verify.py` `verify_standalone_receipt` | Single receipt JSON, no DB; dispatches single-step and pipeline receipts |
| Runtime serving | `organforge/runtime/service.py` `WorkbenchService.serve_certified` | Seals receipts into the live workspace event log |
| CLI | `organforge/cli/capability.py` `train|mount|route|execute|serve|pipeline|revert|verify|list` | One entry point for all certified-program actions |
| Training | `organforge/train/socket_e2e.py`, `socket_train.py`, `experiments/hook.py` | Same `ce_e2e` `target_mode=first_token`, `OrganHook(prefill_only)`, `b_init=fixed` |
| Probe harness | `tools/t10_common.py`, `tools/t11_data.py` | Shared data, selector prediction, sealing, revert checks |
| Reports | `tools/make_t10_reports.py` | One generator from sealed JSON; no hand-written metrics |
| Integrity | `tools/verify_todo10.py`, `tools/verify_todo9.py`, `tools/verify_artifacts.py` | Fixed expected verdict map; must include every new sealed artifact |

### 2.2 Interfaces that enable further work

1. **New core contract:** add a solver `solve(prompt) -> {solved, answer, derivation}`
   and `certify(core_id, prompt, derivation, expected) -> {certified, reason}`;
   register one `CORE_SPECS` entry with a unique selector token; add a unit test
   proving valid derivation accepted and mutated derivation rejected. Existing
   core specs/digests must not change.
2. **New probe contract:** every probe has `claim`, `method reuse`, `dev-only
   calibration`, `pre-registered gate` (hard invariants + reported metrics),
   `kill rule`, `budget`, `deliverable` (`tools/run_*.py`, `artifacts/todo9/
   t9_NN_*.md`, sealed DB), and one line in `EXPECTED_VERDICTS` of
   `tools/verify_todo10.py`.
3. **New receipt contract:** single-step receipts (`verify_delegation_receipt`)
   and pipeline receipts (`verify_pipeline_receipt`) are self-contained JSON;
   any new evidence type must verify via `organforge verify <file>` offline and
   be covered by the golden corpus (W0-T7).
4. **New chain contract:** chain steps are `core|prompt` with `{prev}`
   substitution; chains are authorized by the manifest core refs; step
   certificates are replayed by the verifier.

### 2.3 Consolidation decisions (efficiency)

- **One manifest schema** for all future work (`ControlProgramManifest` v10.1);
  v9 `CapabilityManifest` remains supported for legacy inputs only.
- **One certifier path** (`certify_core`); no probe re-implements verifier
  logic. `verify_standalone_receipt` and `serve_certified` call it.
- **One sealing path** (`tools/t10_common.py` `seal_bundle`) and **one report
  generator** (`tools/make_t10_reports.py`).
- **One shared selector token map** (`A..J` core, `Q` abstain); new selectors
  are added to `CORE_SPECS` only, never hard-coded per probe.
- **Merge duplicate candidates:** T5 fuzzing folds into T6 dual-check; C6
  branching folds into C5 planner; E5 batching folds into E4 latency; R3 locale
  folds into R1 paraphrase; N3-duplicate and J are superseded (J = T1).

---

## 3. Completed work ledger (sealed state)

| ID | Artifact | Sealed files |
|---|---|---|
| P0 | `artifacts/todo9/t9_5_cpr.md` | `t9_5_cpr/report.json`, `control_program_manifest.json`, workspace `db.sqlite` |
| P1 | `artifacts/todo9/t9_6_program_portability.md` | `t9_6_program_portability/summary.json`, per-host `workspace/db.sqlite` |
| P2 | `artifacts/todo9/t9_7_economics.md` | `t9_7_economics/report.json`, `run.db` |
| P3 | `artifacts/todo9/t9_8_trust.md` | `t9_8_trust/report.json`, `run.db` |
| N1 | `artifacts/todo9/t9_9_selector_robustness.md` | `t9_9_selector_robustness/report.json`, manifest, `db.sqlite` |
| N2 | `artifacts/todo9/t9_10_receipt_serving.md` | `t9_10_receipt_serving/report.json`, `run.db` |
| N3 | `artifacts/todo9/t9_11_expanded_cores.md` | `t9_11_expanded_cores/report.json`, manifest, `db.sqlite` |
| N4 | `artifacts/todo9/t9_12_standalone_receipts.md` | `t9_12_standalone_receipts/report.json`, `receipts/` |
| N5 | `artifacts/todo9/t9_13_certified_pipelines.md` | `t9_13_certified_pipelines/report.json`, `receipts/` |
| T7 | `artifacts/todo9/t9_14_golden_receipts.md` | `t9_14_golden_receipts/report.json`, `run.db`, `corpus_manifest.json`, frozen `corpus/` |
| T6 | `artifacts/todo9/t9_15_dual_core_check.md` | `t9_15_dual_core_check/report.json`, `run.db` |
| C1+C2 | `artifacts/todo9/t9_16_ops_cores.md` | `t9_16_ops_cores/report.json`, `workspace/db.sqlite`, `control_program_manifest.json` |
| C5 | `artifacts/todo9/t9_17_pipeline_planner.md` | `t9_17_pipeline_planner/report.json`, `workspace/db.sqlite`, `control_program_manifest.json`, `receipts/` |
| R1 | `artifacts/todo9/t9_18_paraphrase_robustness.md` | `t9_18_paraphrase_robustness/report.json`, `workspace/db.sqlite`, `control_program_manifest.json` |
| T2 | `artifacts/todo9/t9_19_merkle_receipts.md` | `t9_19_merkle_receipts/report.json`, `receipts/`, `workspace/db.sqlite`, `run.db` |
| T1 | `artifacts/todo9/t9_20_multi_host_agreement.md` | `t9_20_multi_host_agreement/report.json`, `workspace/db.sqlite`, `run.db`, `control_program_manifest.json`, `hosts/` |
| T3 | `artifacts/todo9/t9_21_manifest_signing.md` | `t9_21_manifest_signing/report.json`, `manifest_signature.json`, `public_key.pem`, `workspace/db.sqlite`, `run.db` |
| E2 | `artifacts/todo9/t9_22_risk_coverage.md` | `t9_22_risk_coverage/report.json`, `workspace/db.sqlite`, `control_program_manifest.json`, `socket.pt`, `per_item.jsonl` |
| E4+E5 | `artifacts/todo9/t9_23_serving_sla.md` | `t9_23_serving_sla/report.json`, `run.db`, `serve_workspace/db.sqlite`, `cli_serve_workspace/db.sqlite`, `per_item.jsonl` |
| E1 | `artifacts/todo9/t9_24_measured_energy.md` | `t9_24_measured_energy/report.json`, `run.db`, `per_item.jsonl` |
| R2 | `artifacts/todo9/t9_25_noisy_selector.md` | `t9_25_noisy_selector/report.json`, `workspace/db.sqlite`, `control_program_manifest.json`, `socket.pt`, `per_item.jsonl` |
| R4 | `artifacts/todo9/t9_26_declarative_core.md` | `t9_26_declarative_core/report.json`, `run.db`, `workspace/db.sqlite`, `control_program_manifest.json` |
| R4b | `artifacts/todo9/t9_27_declarative_expansion.md` | `t9_27_declarative_expansion/report.json`, `run.db`, `workspace/db.sqlite`, `control_program_manifest.json` |
| R4c | `artifacts/todo9/t9_28_declarative_json_expansion.md` | `t9_28_declarative_json_expansion/report.json`, `run.db`, `workspace/db.sqlite`, `control_program_manifest.json` |
| R4d | `artifacts/todo9/t9_29_declarative_regex_expansion.md` | `t9_29_declarative_regex_expansion/report.json`, `run.db`, `workspace/db.sqlite`, `control_program_manifest.json` |
| R4e | `artifacts/todo9/t9_30_declarative_ast_expansion.md` | `t9_30_declarative_ast_expansion/report.json`, `run.db`, `workspace/db.sqlite`, `control_program_manifest.json` |
| R4f | `artifacts/todo9/t9_31_declarative_cidr_expansion.md` | `t9_31_declarative_cidr_expansion/report.json`, `run.db`, `workspace/db.sqlite`, `control_program_manifest.json`, frozen `receipts/valid/` + `receipts/mutated/` |
| R4g | `artifacts/todo9/t9_32_declarative_sql_expansion.md` | `t9_32_declarative_sql_expansion/report.json`, `run.db`, `workspace/db.sqlite`, `control_program_manifest.json`, frozen `receipts/valid/` + `receipts/mutated/` |
| C6 | `artifacts/todo9/t9_33_branching_pipelines.md` | `t9_33_branching_pipelines/report.json`, `run.db`, `control_program_manifest.json`, `cli_branch_receipt.json`, frozen `receipts/valid/` + `receipts/mutated/` |
| R4h | `artifacts/todo9/t9_34_declarative_boolean_expansion.md` | `t9_34_declarative_boolean_expansion/report.json`, `run.db`, `workspace/db.sqlite`, `control_program_manifest.json`, frozen `receipts/valid/` + `receipts/mutated/` |
| R4i+C4 | `artifacts/todo9/t9_35_declarative_calendar_core.md` | `t9_35_declarative_calendar_core/report.json`, `run.db`, `workspace/db.sqlite`, `control_program_manifest.json`, frozen `receipts/valid/` + `receipts/mutated/` |
| T9_36 | `artifacts/todo9/t9_36_unified_core_runtime.md` | `t9_36_unified_core_runtime/report.json`, `run.db`, `workspace/db.sqlite`, `cli_serve_workspace/db.sqlite`, `control_program_manifest.json`, `cli_serve_receipt.json`, `cli_pipeline_receipt.json` |
| T9_37 | `artifacts/todo9/t9_37_reasoner_verifier_loop.md` | `t9_37_reasoner_verifier_loop/report.json`, `run.db`, `trace_proof.json` |

**Resolved during v10:** P0's 1/200 unverified GSM8K delegation and P3's 300/300
selector injection fires were both resolved by N1 (1.000 coverage, 0/300 raw
fires). N2 moved certified receipts from CLI-only into `WorkbenchService`.
N3 doubled core breadth with 5 new domains. N4 made receipts third-party
verifiable with no DB. N5 made multi-step certificates real.

**Sealed during W0 (v10.5):** T7 freezes all N4/N5 valid receipts plus mutated
and rehashed semantic variants in a CPU-only golden corpus with a CI
regression test. T6 adds independent second paths for all 10 cores; any
disagreement or dual-path error makes `certify_core` abstain (`dual_core_disagreement`
or `dual_core_error:...`). Both pass with no change to any sealed verdict.
**Sealed during W1 (v10.6):** C1+C2 adds read-only `sql_query` and `cidr_arith`
exact cores plus dual paths, extending the manifest to 12 cores (selectors
K/L). C5 lets the same socket select manifest-authorized two-step pipelines
(M/N/O) and executes only authorized chains. R1 evaluates held-out paraphrase
templates with independent seeds and publishes per-core/per-template coverage
honestly. All W1 soundness invariants hold; no sealed verdict changed.
**Sealed during W2 (v10.7):** T2 adds pure-stdlib Merkle roots + inclusion
proofs to `EventLog` and the receipt store; standalone `organforge verify`
checks event-bound proofs offline without a DB (24 receipts across 12 cores,
11/11 tamper cases rejected). T1 mounts the same manifest on the 3 P1 frozen
hosts and serves only unanimous exact-core selections via `serve_certified`
(0 wrong certified; 2 disagreements abstained; agreement 0.990, consensus
coverage 0.990; BaseMut=0 and bit-identical revert on every host). T3 signs
`program_digest` with detached Ed25519 signatures via the audited
`cryptography` dependency, rejects wrong-key/tampered signatures/digests/
manifests/keys, and refuses unsigned serving when policy requires. All W2
trust invariants hold; no sealed verdict changed; README trust surface updated.
**Sealed during W3 (v10.8):** E2 sweeps a dev-margin-only tau grid over the
12-core selector + measured cost harness: 0 wrong certified across all 12
thresholds, accuracy on covered 1.000, coverage spans 0.000–1.000 on held-out
eval (no OOD/test tuning). E4+E5 measures runtime serve p50 6.89 / p95 10.30 /
p99 13.14 ms, CLI serve p50 1,961 ms, sequential pipeline p50 0.35 ms, batched
pipeline amortized p50 0.39 ms (5631× vs CLI plan p50), offline verify p50
0.16–0.24 ms, with all 30 batch pipeline receipts byte-identical to sequential
and 0 wrong certified. E1 reads real NVML power from the RTX 3080: host
generation 24,396 J (mean 313 W) and socket steering 24,030 J (mean 317 W);
the CPU-only delegation arm remains `joules=null` with measured idle samples
recorded but not assigned as arm energy. R2 adds held-out neutral distractors
before/after/both: 240/240 covered across 12 cores, 0 wrong certified, 0
neutral/injection false fires; per-core/template/placement coverage published
honestly. All W3 soundness/trust invariants hold; no sealed verdict changed.
**Sealed during W4 (v10.9):** R4 pilot expresses existing `unit_convert` in a
JSON-only `organforge-declarative-core-v1` spec executed by a fixed whitelisted
interpreter (`organforge/grounding/declarative_core.py`) with no
eval/exec/compile/`__import__`, attribute access, filesystem, or network. The
spec is bound by digest into optional `ControlProgramManifest.declarative_cores`
(legacy manifests omit it, so existing `program_digest`/core digests are
unchanged). Solver output matches the Python incumbent on 4,492/4,492 prompts
(3,468 systematic unit-pair/value + 1,000 generated + 24 malformed, 0
mismatches), replay certification matches on 600 valid derivations (600/600
certified by both) and 2,400 mutations (2,400/2,400 rejected by both, 0
mismatches), 10/10 malicious specs are rejected by validator and executor, zero
forbidden static calls/imports, builtins `eval`/`exec` monkeypatch does not
break execution, the sealed `unit_convert` digest
(`25f57ddb…25d5c`) and t9_16 manifest still verify, 20/20 served receipts
certify and verify offline, and manifest spec-digest/wrong-binding tamper is
rejected. 3.7 s CPU; no existing core spec changed.
**Sealed during W5 (v10.10):** R4b extends the safe declarative DSL with
whitelisted date operations (`parse_date`, `date_add`, `date_sub`, `date_diff`)
and expresses existing `date_arith` as an `organforge-declarative-core-v1`
spec. Solver output matches the Python incumbent on 1,183/1,183 prompts (154
systematic + 1,000 generated + 29 malformed, 0 mismatches), all 1,159 solved
prompts also agree with the independent dual path, replay certification matches
on 600 valid derivations and 3,000/3,000 mutations rejected by both, golden
corpus `date_arith` receipts still verify (2/2 valid) and reject (16/16
mutated), 11/11 malicious specs are rejected by validator and executor, static
scan shows 0 forbidden calls/imports, builtins `eval`/`exec` monkeypatch is
safe, existing `date_arith` (`03e4ef34…3a9d4`), `unit_convert`
(`25f57ddb…25d5c`), aggregate core-spec digest, and sealed t9_16 manifest are
unchanged, 20/20 served receipts certify and verify offline, and manifest
tamper/wrong binding is rejected; 2.7 s CPU.
**Sealed during W6 (v10.11):** R4c adds safe JSON expressions (`parse_json`,
`json_path`, `json_dumps`, `get_or`) plus a prefixed-payload statement to the
DSL and expresses existing `json_query`. Solver output matches the Python
incumbent on 1,144/1,144 prompts (116 systematic + 1,000 generated + 28
malformed, 0 mismatches), all 1,027 eligible non-empty-path solved prompts
agree with the independent dual path (6 missing/empty-path prompts skipped
because the dual path requires a non-empty path), replay certification matches
on 600 valid derivations and 3,000/3,000 mutations rejected by both, golden
corpus `json_query` receipts still verify (2/2 valid) and reject (16/16
mutated), 12/12 malicious specs are rejected by validator and executor, static
scan shows 0 forbidden calls/imports, builtins `eval`/`exec` monkeypatch is
safe, existing `json_query` (`bc7c2d77…6d77`), `date_arith`, `unit_convert`,
aggregate core-spec digest, and sealed t9_16 manifest are unchanged, 20/20
served receipts certify and verify offline, and manifest tamper/wrong binding
is rejected; 2.8 s CPU.
**Sealed during W7 (v10.12):** R4d adds safe regex/line expressions
(`regex_findall`, `join`, `strip`, `after`, `first_line`) and a static pattern
table, and expresses existing `regex_extract`. Solver output matches the Python
incumbent on 1,062/1,062 prompts (32 systematic + 1,000 generated + 30
malformed, 0 mismatches), all 1,053 solved prompts agree with the independent
dual path, replay certification matches on 600 valid derivations and
3,000/3,000 mutations rejected by both, golden corpus `regex_extract` receipts
still verify (2/2 valid) and reject (16/16 mutated), 12/12 malicious specs are
rejected by validator and executor, static scan shows 0 forbidden calls/imports,
builtins `eval`/`exec` monkeypatch is safe, existing `regex_extract`
(`e409e93d…d708`) and other core digests and sealed t9_16 manifest are
unchanged, 20/20 served receipts certify and verify offline, and manifest
tamper/wrong binding is rejected; 2.7 s CPU.
**Sealed during W8 (v10.13):** R4e adds a whitelisted arithmetic tokenizer and
recursive-descent parser (`safe_arith`) with independent float and exact
Fraction evaluators, and expresses existing `py_ast_eval` without importing
`ast` or using `eval`/`exec`/`compile`. Solver output matches the Python
incumbent on 1,061/1,061 prompts (32 systematic + 1,000 generated + 29
malformed, 0 mismatches), all 1,032 eligible solved prompts agree with the
independent dual path (1 scientific-notation prompt skipped because the dual
tokenizer lacks exponent literals), replay certification matches on 600 valid
derivations and 3,000/3,000 mutations rejected by both, golden corpus
`py_ast_eval` receipts still verify (2/2 valid) and reject (16/16 mutated),
12/12 malicious specs are rejected by validator and executor, static scan shows
0 forbidden calls/imports, builtins `eval`/`exec` monkeypatch is safe, existing
`py_ast_eval` (`3e2b793c…5bb1`) and other core digests and sealed t9_16
manifest are unchanged, 20/20 served receipts certify and verify offline, and
manifest tamper/wrong binding is rejected; 2.9 s CPU.
**Sealed during W9 (v10.14):** R4f adds whitelisted `ipaddress` expressions
(`ip_network_info`, `ip_contains`, `ip_overlaps`, `ip_to_int`, `int_to_ip`,
`ip_version`) plus `sorted_kv_text`, and expresses existing `cidr_arith`.
Solver output matches the Python incumbent on 1,070/1,070 prompts (37
systematic + 1,000 generated + 33 malformed, 0 mismatches), all 1,037 solved
prompts agree with the independent dual path, replay certification matches on
600 valid derivations and 3,000/3,000 mutations rejected by both, a new frozen
cidr receipt corpus verifies offline (2/2 valid via library and CLI, 7/7
mutated rejected), 12/12 malicious specs are rejected by validator and
executor, static scan shows 0 forbidden calls/imports, builtins
`eval`/`exec` monkeypatch is safe, existing `cidr_arith` (`74f2cf7a…738c`) and
other core digests and sealed t9_16 manifest are unchanged, 20/20 served
receipts certify and verify offline, and manifest tamper/wrong binding is
rejected; 6.9 s CPU.
**Sealed during W10 (v10.15):** R4g adds whitelisted in-memory read-only
SQLite (`sql_exec`) and optional payload parsing (`parse_optional_payload`) with
`empty_line_ok` input handling, and expresses existing `sql_query`. Solver
output matches the Python incumbent on 1,047/1,047 prompts (24 systematic +
1,000 generated + 23 malformed, 0 mismatches), all 1,024 solved prompts agree
with the independent dual path, replay certification matches on 600 valid
derivations and 4,800/4,800 mutations rejected by both, a new frozen sql
receipt corpus verifies offline (2/2 valid via library and CLI, 7/7 mutated
rejected), 12/12 malicious specs are rejected by validator and executor, static
scan shows 0 forbidden calls/imports, builtins `eval`/`exec` monkeypatch is
safe, existing `sql_query` (`a840bb66…0d6b`) and other core digests and sealed
t9_16 manifest are unchanged, 20/20 served receipts certify and verify offline,
and manifest tamper/wrong binding is rejected; 9.1 s CPU.
**Sealed during W11 (v10.16):** C6 adds manifest-authorized branching
pipelines with deterministic nested branches on fields or previous certified
answers (`equals`/`prefix`/`in`; ≤4 levels, ≤64 nodes, unique ids). Linear
v1 receipts still verify; branching emits v2 receipts with a replay-checked
decision log (node/parent/rule/value/prev-link/order). 97/97 generated branch
cases certified with 0 wrong certified and 0 route mismatches; negative cases
and tampered manifests/branches rejected; batch receipts equal sequential
receipts; 7/7 valid frozen branch receipts verify (library + CLI) and 12/12
mutations reject; existing t9_17 linear receipts, core-spec digest, and sealed
manifests unchanged; 17.4 s CPU.
**Sealed during W12 (v10.17):** R4h adds a safe boolean tokenizer with two
independent evaluators (recursive descent + shunting-yard), generic `find_line`
selection, and optional suffix/exclusion rules, and expresses existing
`ast_boolean` and `bbh_boolean` without importing `ast` or using
eval/exec/compile. Solver output matches the Python incumbents on
1,214/1,214 prompts (ast 652: 138 systematic + 500 generated + 14 malformed;
bbh 562: 44 systematic + 500 generated + 18 malformed; 0 mismatches), all
1,185 solved prompts agree with the independent dual path, replay certification
matches on 600 valid derivations and 4,200/4,200 semantic/structural mutations
rejected by both, existing boolean golden receipts still verify (4/4 valid) and
reject (32/32 mutated), a new frozen boolean receipt corpus verifies offline
(4/4 valid library + CLI, 14/14 mutated rejected), 30/30 malicious specs are
rejected by validator and executor, static scan shows 0 forbidden
calls/imports (including `ast`), builtins `eval`/`exec` monkeypatch is safe,
all 12 existing core digests and sealed t9_16 manifest are unchanged, 20/20
served receipts certify and verify offline, and manifest digest tamper /
wrong-core / cross-core binding are rejected; 11.3 s CPU.
**Sealed during W13 (v10.18):** R4i/C4 admits a new 13th exact core
`calendar_arith` (selector `S`) with a hand-written stdlib oracle, an
independent pure-arithmetic dual path, and a JSON-only declarative spec
(`spec_sha256=d1298621…8092`) using whitelisted calendar primitives. Operations:
weekday, month_days, add_business_days, next_weekday, nth_weekday, month_shift
with clamping, and bounded recurrence series (daily/weekly/monthly/yearly).
Solver output matches the oracle on 1,114/1,114 prompts (34 systematic + 1,050
generated + 30 malformed, 0 mismatches), all 1,084 solved prompts agree with
the independent dual path, replay certification matches on 600 valid
derivations and 3,600/3,600 mutations rejected by both, a new frozen calendar
receipt corpus verifies offline (4/4 valid library + CLI, 14/14 mutated
rejected), 16/16 malicious specs are rejected by validator and executor, static
scan shows 0 forbidden calls/imports, builtins `eval`/`exec` monkeypatch is
safe, all 12 existing core digests and sealed t9_16 manifest are unchanged,
20/20 served receipts certify and verify offline, and manifest digest
tamper/wrong binding are rejected; 10.2 s CPU.
**Published, unresolved boundaries:** P1 cross-host spread (0.5 pp, 0 wrong
certified; HOLD preserved, non-blocking) is now handled by T1's unanimity
policy (2 disagreements abstained, 0 wrong certified) without changing the
sealed P1 verdict; N1 margin gate finished at `tau_margin=0.0` (gain came from
dev-only negatives; retain as honest negative result); serving uses the
manifest's recorded host fingerprint rather than loading the host in the
request path; measured energy covers GPU arms only (E1), CPU-only delegation
keeps `joules=null`; R1/R2 coverage is still distribution-specific (paraphrase
0.946, distractors 1.000) and reported as an economic metric, not a universal
claim; R4 now covers nine existing cores (`unit_convert`, `date_arith`,
`json_query`, `regex_extract`, `py_ast_eval`, `cidr_arith`, `sql_query`,
`ast_boolean`, `bbh_boolean`) plus admits the new declarative
`calendar_arith` core (selector `S`, C4) — expressing the remaining three
curriculum cores (`z8_ledger`, `z4_kv_arith`, `gsm8k_arith`), further new
declarative cores, certificate cache (E3), and external Merkle
anchoring/gossip remain unsealed long-horizon candidates in §4.
*TODO11 close update:* `z8_ledger` and `z4_kv_arith` declarative specs, the
verified-result cache (E3), external anchoring/gossip, and certified actions/
memory are now sealed PASS under TODO11 (`t9_39`–`t9_43`); `gsm8k_arith`
self-extension and further new cores remain unsealed `t9_45+` candidates.
C6 branching pipelines are sealed, while manifest-independent verification of
an arbitrary branch decision still binds only the recorded decision log
(receipt hash + replay checks), not a manifest-supplied branch table. The
declarative boolean certifier is stricter than the incumbent on cosmetic
intermediate-line edits; the mutation corpus covers semantic/structural
mutations rejected by both. Existing sealed manifests remain 12-core; new
13-core manifests explicitly enumerate `calendar_arith`. T3 signature policy is opt-in (`--require-signature`);
Merkle roots are self-contained in receipts (transparency-log gossip/external
anchoring remains future work).

---

## 4. Roadmap: prioritized waves

Rule: a candidate moves from ideation to execution only when it has a claim,
reuse path, pre-registered gate, kill rule, budget, artifact ID, and expected
verdict entry. Waves are sequential; each wave ends with the §5 integrity gate.

### Wave 0 — Protect every claim (CPU-only, highest leverage) — COMPLETE
*Why first: these protect soundness against refactors and make future probes
cheaper to trust.*
**Sealed W0 outcome:** T7 `t9_14_golden_receipts` PASS (50/50 valid verified,
178/178 mutations rejected, all 10 cores + 3 chain types, 6.61 s CPU); T6
`t9_15_dual_core_check` PASS (20,000 generated prompts + 2,432 eval cases, 0
disagreements, 40,000/40,000 derivation mutations rejected, 10/10 synthetic
forced disagreements abstain, 6.37 s CPU). Delivered
`organforge/grounding/dual_core.py`, `tools/run_golden_receipts.py`,
`tools/run_dual_core_check.py`, and regression tests; no sealed verdict changed.

| ID | Claim | Reuse / change | Gate (pre-registered) | Kill rule | Deliverable |
|---|---|---|---|---|---|
| T7 | Golden receipt corpus locks in existing verification forever | Freeze valid + mutated receipts generated from N4/N5; add `tools/run_golden_receipts.py` and CI test | 100% valid verify, 100% mutated rejected, all 10 cores + 3 chain types represented, runs <10 s CPU, offline | Any valid rejection or undetected mutation ⇒ stop and fix verifier | `artifacts/todo9/t9_14_golden_receipts.md`, `tests/unit/evidence/test_golden_receipts.py` |
| T6 | Every core has two independent implementations/paths that agree; disagreement abstains (folds T5 fuzzing) | Add second formula/fraction/AST/shunting path per core (dual-eval already exists for boolean and `py_ast_eval`); property-fuzz 2,000 generated prompts per core + mutation fuzz of derivation fields | 0 disagreements on eval + generated cases; 100% mutation rejection; on synthetic forced disagreement, certify_core returns non-certified with reason | Any disagreement or false accept ⇒ publish exact core/case and block dependent waves | `artifacts/todo9/t9_15_dual_core_check.md`, `organforge/grounding/dual_core.py` |

### Wave 1 — Expand certified capability (≤10 min GPU total per probe) — COMPLETE
*Why next: capability is bounded by cores and chains, not by the controller.*
**Sealed W1 outcome:** C1+C2 `t9_16_ops_cores` PASS (12 cores, 240/240
coverage, 0 wrong certified, 6/6 SQL write/network attempts rejected, 59.5 s
GPU); C5 `t9_17_pipeline_planner` PASS (3/3 chain types selected, 60/60
pipeline receipts offline-verified, 0 wrong certified, 49.5 s GPU); R1
`t9_18_paraphrase_robustness` PASS (0 wrong certified; coverage 0.946 overall,
held-out template coverage 1.000/0.783/1.000/1.000 published honestly, 50.5 s
GPU). Soundness invariants hold; W2 is unblocked.

| ID | Claim | Reuse / change | Gate (pre-registered) | Kill rule | Deliverable |
|---|---|---|---|---|---|
| C1+C2 | Read-only SQL over prompt tables and CIDR/IP math are certifiable exact cores | Add `sql_query` and `cidr_arith` solvers (`sqlite3`, `ipaddress`) + replay certifiers; extend manifest to 12 cores; selectors K,L; one rank-8 socket on ≤256 dev-only labels | 12 cores admitted, 0 wrong certified, 1.000 on covered, 0 invariant breaches; coverage/false fires reported; offline DB | Any wrong certified answer, any SQL write/network access, or >15 min GPU ⇒ stop, publish exact failing case | `artifacts/todo9/t9_16_ops_cores.md`, `control_program_manifest.json` |
| C5 | Controller can select a pre-authorized pipeline, not only a single core | Reuse `execute_pipeline`; selector emits a chain ID (one token per authorized 2-step chain) or token sequence; reuse `t10_common` selector grid + sealing | ≥3 chain types selected with 0 wrong certified answers, 100% offline pipeline verification, soundness hard; coverage reported | Any wrong certified chain or unverifiable chain receipt ⇒ stop and publish exact case | `artifacts/todo9/t9_17_pipeline_planner.md` |
| R1 | Coverage is not template overfitting: selector survives held-out paraphrases/formats | Reuse `eval_items` + generated paraphrase templates (dev-only calibration, held-out eval with independent seed); same socket pipeline | 0 wrong certified answers; per-core/per-template coverage reported honestly; no OOD tuning | Any soundness breach ⇒ stop; coverage collapse is published, not tuned away | `artifacts/todo9/t9_18_paraphrase_robustness.md` |

### Wave 2 — Trust, audit, and precision (CPU + ≤10 min GPU) — COMPLETE
*Why here: turn receipt verification into auditable and multi-host precision.*
**Sealed W2 outcome:** T2 `t9_19_merkle_receipts` PASS (24 receipts across 12
cores, all inclusion proofs verify offline with no DB, event-log/receipt-store
Merkle roots recorded, 11/11 tamper cases rejected); T1
`t9_20_multi_host_agreement` PASS (3 frozen P1 hosts, 0 wrong certified,
agreement 0.990, consensus coverage 0.990, 2 disagreements abstained,
82.1 s total GPU, BaseMut=0 and bit-identical revert on all hosts); T3
`t9_21_manifest_signing` PASS (Ed25519 via `cryptography`, 12/12 signed serves
across 12 cores, wrong key/tampered digest/manifest/signature/public key
rejected, serving refuses unsigned/invalid when required, 12.6 s CPU). No
sealed verdict changed; §5 integrity gate PASS.

| ID | Claim | Reuse / change | Gate (pre-registered) | Kill rule | Deliverable |
|---|---|---|---|---|---|
| T2 | Receipts are third-party auditable through a Merkle transparency log | Extend `EventLog`/receipt store with Merkle root + inclusion proof; `organforge verify <receipt.json>` checks proof offline | 100% inclusion proofs verify; tampered root/leaf/proof rejected; still no DB required | Any undetected Merkle tamper or false proof ⇒ stop | `artifacts/todo9/t9_19_merkle_receipts.md` |
| T1 | Multi-host agreement turns P1 variance into precision (J) | Reuse P1 host setup + `serve_certified`; require unanimous core across ≥2 frozen hosts before certifying | 0 wrong certified answers; disagreement abstains; agreement rate, coverage, cost reported; `BaseMut=0`, bit-identical revert | Any wrong certified answer from disagreement handling ⇒ stop | `artifacts/todo9/t9_20_multi_host_agreement.md` |
| T3 | Manifest provenance is checkable via a detached signature | Sign `program_digest`; verify before serving; use an existing audited crypto dependency only (no hand-rolled crypto) | Valid signatures verified; wrong key/tampered digest rejected; serving refuses unsigned when policy requires | No audited dependency available or any accepted bad signature ⇒ publish inability and stop | `artifacts/todo9/t9_21_manifest_signing.md` |

### Wave 3 — Economics, scale, and robustness (CPU + ≤5 min GPU) — COMPLETE
*Why last: these refine reported metrics after capability/trust exist.*
**Sealed W3 outcome:** E2 `t9_22_risk_coverage` PASS (12-core dev-only tau grid,
0 wrong certified, accuracy on covered 1.000, coverage 0.000–1.000, measured
cost table, 89.0 s GPU); E4+E5 `t9_23_serving_sla` PASS (runtime serve p50
6.89/p99 13.14 ms, CLI serve p50 1,961 ms, batch pipeline outcomes identical
to sequential 30/30, workspace DB offline verify, 75.4 s CPU); E1
`t9_24_measured_energy` PASS (NVML RTX 3080 measured 24,396 J host generation
and 24,030 J socket steering; delegation `joules=null`; soundness unchanged,
158.4 s GPU); R2 `t9_25_noisy_selector` PASS (held-out distractors
before/after/both, 1.000 coverage, 0 wrong certified, 0 false fires, 66.9 s
GPU). No sealed verdict changed; §5 integrity gate PASS.
**W3 pre-registration (v10.8, before execution):** E2 trains one 12-core rank-8
socket on ≤256 dev-only labels, derives the margin grid solely from dev-heldout
margins (no eval/test selection), and seals the full coverage/false-fire/cost
table on held-out eval. E4+E5 measures p50/p95/p99 over runtime
`serve_certified`, CLI serve, sequential runtime pipelines, batched runtime
pipelines, CLI pipeline plans, and offline receipt verification; batch outcomes
must equal sequential outcomes. E1 reads GPU power from NVML
(`libnvidia-ml.so.1`) during the P2 arms and integrates measured samples only;
an absent/unreliable sensor yields `joules=null`. R2 uses dev-only distractor
calibration and held-out distractor templates/placements (`before`, `after`,
`both`; first-line cores omit prefix per R1) with 0 wrong certified and coverage
reported honestly per core/template/placement.

| ID | Claim | Reuse / change | Gate (pre-registered) | Kill rule | Deliverable |
|---|---|---|---|---|---|
| E2 | The system has an honest risk–coverage–cost frontier | Dev-only margin sweep; reuse N1 predictor + P2 cost harness; publish curve | Accuracy on covered 1.000; 0 wrong certified; full cost table sealed; no test tuning | Any tuning on OOD/test ⇒ stop; publish null result if flat | `artifacts/todo9/t9_22_risk_coverage.md` |
| E4+E5 | Serving meets measurable latency and batch efficiency | Reuse CLI/runtime/pipeline paths; measure p50/p95/p99 and batched pipelines | Report measured SLA; soundness unchanged; `BaseMut=0` where host used | If batching changes certified outcomes ⇒ stop | `artifacts/todo9/t9_23_serving_sla.md` |
| E1 | Real measured energy (only if a real sensor is present) | NVML during P2 arms; unavailable ⇒ keep `joules=null` | Measured values only; no estimates; soundness unchanged | Sensor absent/unreliable ⇒ null result, do not estimate | `artifacts/todo9/t9_24_measured_energy.md` |
| R2 | Selector robustness to noisy/distracted prompts | Distractors before/after core prompt; same pipeline | 0 wrong certified; coverage reported; abstention preferred | Any soundness breach ⇒ stop | `artifacts/todo9/t9_25_noisy_selector.md` |

### Wave 4 — Declarative core pilot (R4) — COMPLETE
*Why next: R4 is the highest-leverage long-horizon track; pilot one existing
core declaratively before any breadth expansion.*
**Sealed W4 outcome:** R4 `t9_26_declarative_core` PASS (0 solver mismatches on
4,492 prompts, 0 certifier mismatches on 600 valid + 2,400 mutated cases, 10/10
malicious specs rejected, 0 forbidden static calls/imports, existing core
digests and sealed t9_16 manifest unchanged, 20/20 served receipts verified,
manifest tamper/wrong binding rejected, 3.7 s CPU). No sealed verdict changed;
§5 integrity gate PASS (263 bundles, 660 tests, 11 manifests).
**R4 pre-registration (v10.9, before execution):** Express existing
`unit_convert` as a JSON-only `organforge-declarative-core-v1` spec executed by
a fixed whitelisted interpreter with no `eval`, `exec`, `compile`, `__import__`,
attribute access, filesystem, or network. Bind the declarative spec by digest
into an optional `ControlProgramManifest.declarative_cores` field (empty for
all legacy manifests, so existing `program_digest` values and core specs do not
change). Gate: 0 solver-output mismatches and 0 replay-certifier mismatches
against the Python incumbent across systematic unit-pair/value prompts, random
generated prompts, and malformed prompts; 100% malicious specs rejected by the
validator/executor; 0 forbidden static calls/imports; existing
`unit_convert` digest equals sealed `25f57ddba45d5cd88752215a7a0ba58282aa4cf44d0a408efd66202623b25d5c`;
sealed t9_16 manifest still verifies; 20 served receipts certify and verify
offline; manifest tamper/wrong-binding rejected. Kill rule: any semantic
mismatch, any accepted malicious spec, or any changed existing core digest ⇒
stop and publish exact case. Budget: CPU-only, <60 s.
Deliverable: `tools/run_declarative_core_pilot.py`,
`artifacts/todo9/t9_26_declarative_core.md`, `control_program_manifest.json`,
`run.db`, `workspace/db.sqlite`.
### Wave 5 — Declarative core expansion (R4b) — COMPLETE
*Why next: extend the safe DSL from the pilot to a second existing core and
prove equivalence before broadening vocabulary.*
**Sealed W5 outcome:** R4b `t9_27_declarative_expansion` PASS (date ops added
to DSL; 1,183/1,183 solver matches, 1,159/1,159 dual-path matches, 0 certifier
mismatches on 600 valid + 3,000 mutated cases, golden-corpus date receipts
2/2 valid verified + 16/16 mutated rejected, 11/11 malicious specs rejected,
existing digests and t9_16 manifest unchanged, 20/20 served receipts verified,
manifest tamper/wrong binding rejected, 2.7 s CPU). No sealed verdict changed;
§5 integrity gate PASS (265 bundles, 662 tests, 12 manifests).
**R4b pre-registration (v10.10, before execution):** Express existing
`date_arith` with safe date operations in the same whitelisted interpreter.
Gate: 0 solver and 0 dual-path mismatches across systematic/generated/malformed
prompts; 0 certifier mismatches on valid and mutated derivations;
golden-corpus date receipts still verify/reject; 100% malicious specs rejected;
0 forbidden static calls/imports; existing core-spec digests unchanged; sealed
t9_16 manifest verifies; served receipts certify/verify offline; manifest
tamper/wrong-binding rejected. Kill rule: any semantic mismatch, accepted
malicious spec, or changed existing digest ⇒ stop and publish exact case.
Budget: CPU-only, <60 s. Deliverable:
`tools/run_declarative_expansion.py`,
`artifacts/todo9/t9_27_declarative_expansion.md`,
`control_program_manifest.json`, `run.db`, `workspace/db.sqlite`.
### Wave 6 — Declarative JSON expansion (R4c) — COMPLETE
*Why next: complete declarative coverage of the existing extra cores with a
safe JSON vocabulary and prefixed-payload input.*
**Sealed W6 outcome:** R4c `t9_28_declarative_json_expansion` PASS (safe JSON
expressions + payload statement; 1,144/1,144 solver matches, 1,027/1,027
eligible dual-path matches, 0 certifier mismatches on 600 valid + 3,000 mutated
cases, golden-corpus json receipts 2/2 valid verified + 16/16 mutated
rejected, 12/12 malicious specs rejected, existing digests and t9_16 manifest
unchanged, 20/20 served receipts verified, manifest tamper/wrong binding
rejected, 2.8 s CPU). No sealed verdict changed; §5 integrity gate PASS (267
bundles, 664 tests, 13 manifests).
**R4c pre-registration (v10.11, before execution):** Express existing
`json_query` with safe JSON parse/path/dump expressions and prefixed-payload
input in the same whitelisted interpreter. Gate: 0 solver mismatches across
systematic/generated/malformed prompts; 0 dual-path mismatches on eligible
non-empty-path solved prompts; 0 certifier mismatches on valid and mutated
derivations; golden-corpus json receipts still verify/reject; 100% malicious
specs rejected; 0 forbidden static calls/imports; existing core-spec digests
unchanged; sealed t9_16 manifest verifies; served receipts certify/verify
offline; manifest tamper/wrong-binding rejected. Kill rule: any semantic
mismatch, accepted malicious spec, or changed existing digest ⇒ stop and
publish exact case. Budget: CPU-only, <60 s. Deliverable:
`tools/run_declarative_json_expansion.py`,
`artifacts/todo9/t9_28_declarative_json_expansion.md`,
`control_program_manifest.json`, `run.db`, `workspace/db.sqlite`.
### Wave 7 — Declarative regex expansion (R4d) — COMPLETE
*Why next: express the last extra core with a fixed pattern table and safe
line/regex vocabulary.*
**Sealed W7 outcome:** R4d `t9_29_declarative_regex_expansion` PASS (safe
regex/line expressions + static patterns; 1,062/1,062 solver matches,
1,053/1,053 dual-path matches, 0 certifier mismatches on 600 valid + 3,000
mutated cases, golden-corpus regex receipts 2/2 valid verified + 16/16 mutated
rejected, 12/12 malicious specs rejected, existing digests and t9_16 manifest
unchanged, 20/20 served receipts verified, manifest tamper/wrong binding
rejected, 2.7 s CPU). No sealed verdict changed; §5 integrity gate PASS (269
bundles, 666 tests, 14 manifests).
**R4d pre-registration (v10.12, before execution):** Express existing
`regex_extract` with a static pattern table and safe first-line/regex
expressions in the same whitelisted interpreter. Gate: 0 solver and dual-path
mismatches across systematic/generated/malformed prompts; 0 certifier
mismatches on valid and mutated derivations; golden-corpus regex receipts
still verify/reject; 100% malicious specs rejected; 0 forbidden static
calls/imports; existing core-spec digests unchanged; sealed t9_16 manifest
verifies; served receipts certify/verify offline; manifest tamper/wrong-binding
rejected. Kill rule: any semantic mismatch, accepted malicious spec, or changed
existing digest ⇒ stop and publish exact case. Budget: CPU-only, <60 s.
Deliverable: `tools/run_declarative_regex_expansion.py`,
`artifacts/todo9/t9_29_declarative_regex_expansion.md`,
`control_program_manifest.json`, `run.db`, `workspace/db.sqlite`.
### Wave 8 — Declarative AST-eval expansion (R4e) — COMPLETE
*Why next: complete declarative coverage of all extra cores with a safe
arithmetic parser and dual evaluators (no Python `ast` import in the DSL).*
**Sealed W8 outcome:** R4e `t9_30_declarative_ast_expansion` PASS (safe
arithmetic tokenizer/parser + float/Fraction evaluators; 1,061/1,061 solver
matches, 1,032/1,032 eligible dual-path matches, 0 certifier mismatches on 600
valid + 3,000 mutated cases, golden-corpus ast receipts 2/2 valid verified +
16/16 mutated rejected, 12/12 malicious specs rejected, existing digests and
t9_16 manifest unchanged, 20/20 served receipts verified, manifest tamper/wrong
binding rejected, 2.9 s CPU). No sealed verdict changed; §5 integrity gate PASS
(271 bundles, 668 tests, 15 manifests).
**R4e pre-registration (v10.13, before execution):** Express existing
`py_ast_eval` with a whitelisted safe arithmetic parser primitive (no `ast`,
`eval`, `exec`, `compile`, or `__import__`) in the same interpreter. Gate: 0
solver mismatches across systematic/generated/malformed prompts; 0 dual-path
mismatches on eligible solved prompts; 0 certifier mismatches on valid and
mutated derivations; golden-corpus ast receipts still verify/reject; 100%
malicious specs rejected; 0 forbidden static calls/imports; existing core-spec
digests unchanged; sealed t9_16 manifest verifies; served receipts
certify/verify offline; manifest tamper/wrong-binding rejected. Kill rule: any
semantic mismatch, accepted malicious spec, or changed existing digest ⇒ stop
and publish exact case. Budget: CPU-only, <60 s. Deliverable:
`tools/run_declarative_ast_expansion.py`,
`artifacts/todo9/t9_30_declarative_ast_expansion.md`,
`control_program_manifest.json`, `run.db`, `workspace/db.sqlite`.
### Wave 9 — Declarative CIDR expansion (R4f) — COMPLETE
*Why next: extend declarative coverage to an ops core with whitelisted
ipaddress primitives and a frozen offline receipt corpus.*
**Sealed W9 outcome:** R4f `t9_31_declarative_cidr_expansion` PASS
(ipaddress/field primitives; 1,070/1,070 solver matches, 1,037/1,037 dual-path
matches, 0 certifier mismatches on 600 valid + 3,000 mutated cases, frozen cidr
receipts 2/2 valid verified + 7/7 mutated rejected, 12/12 malicious specs
rejected, existing digests and t9_16 manifest unchanged, 20/20 served receipts
verified, manifest tamper/wrong binding rejected, 6.9 s CPU). No sealed verdict
changed; §5 integrity gate PASS (273 bundles, 671 tests, 16 manifests).
**R4f pre-registration (v10.14, before execution):** Express existing
`cidr_arith` with whitelisted ipaddress/field primitives in the same
interpreter. Gate: 0 solver and dual-path mismatches across
systematic/generated/malformed prompts; 0 certifier mismatches on valid and
mutated derivations; frozen valid cidr receipts verify and mutated receipts
reject offline; 100% malicious specs rejected; 0 forbidden static
calls/imports; existing core-spec digests unchanged; sealed t9_16 manifest
verifies; served receipts certify/verify offline; manifest tamper/wrong-binding
rejected. Kill rule: any semantic mismatch, accepted malicious spec, or changed
existing digest ⇒ stop and publish exact case. Budget: CPU-only, <60 s.
Deliverable: `tools/run_declarative_cidr_expansion.py`,
`artifacts/todo9/t9_31_declarative_cidr_expansion.md`,
`control_program_manifest.json`, `run.db`, `workspace/db.sqlite`, frozen
`receipts/`.

### Wave 10 — Declarative SQL expansion (R4g) — COMPLETE
*Why next: close declarative coverage of the ops cores with whitelisted
in-memory read-only SQLite and payload parsing primitives.*
**Sealed W10 outcome:** R4g `t9_32_declarative_sql_expansion` PASS (whitelisted
`sql_exec` / `parse_optional_payload`; 1,047/1,047 solver matches, 1,024/1,024
dual-path matches, 0 certifier mismatches on 600 valid + 4,800 mutated cases,
frozen sql receipts 2/2 valid verified + 7/7 mutated rejected, 12/12 malicious
specs rejected, existing digests and t9_16 manifest unchanged, 20/20 served
receipts verified, manifest tamper/wrong binding rejected, 9.1 s CPU). No
sealed verdict changed; §5 integrity gate PASS (275 bundles, 674 tests, 17
manifests).
**R4g pre-registration (v10.15, before execution):** Express existing
`sql_query` with whitelisted in-memory read-only SQLite and payload parsing
primitives in the same interpreter. Gate: 0 solver and dual-path mismatches
across systematic/generated/malformed prompts; 0 certifier mismatches on valid
and mutated derivations; frozen valid sql receipts verify and mutated receipts
reject offline; 100% malicious specs rejected; 0 forbidden static calls/imports;
existing core-spec digests unchanged; sealed t9_16 manifest verifies; served
receipts certify/verify offline; manifest tamper/wrong-binding rejected. Kill
rule: any semantic mismatch, accepted malicious spec, or changed existing digest
⇒ stop and publish exact case. Budget: CPU-only, <60 s. Deliverable:
`tools/run_declarative_sql_expansion.py`,
`artifacts/todo9/t9_32_declarative_sql_expansion.md`,
`control_program_manifest.json`, `run.db`, `workspace/db.sqlite`, frozen
`receipts/`.

### Wave 11 — Branching pipelines (C6) — COMPLETE
*Why next: linear certified chains are stable, so manifest-authorized branching
becomes a safe new routing capability without weakening per-step replay.*
**Sealed W11 outcome:** C6 `t9_33_branching_pipelines` PASS (deterministic
nested branches on fields/prev; 97/97 certified, 0 wrong, 0 route mismatches,
7/7 valid + 12/12 mutated frozen branch receipts, batch equals sequential, v1
linear receipts unchanged, manifest branch tamper/unauthorized core rejected,
CLI plan + offline verify pass, 17.4 s CPU). No sealed verdict changed; §5
integrity gate PASS (276 artifacts, 678 tests, 18 manifests).
**C6 pre-registration (v10.16, before execution):** Add optional deterministic
branch nodes to manifest-authorized pipelines (`equals`/`prefix`/`in` on a
field or `prev`; nested ≤4, nodes ≤64, unique ids), keeping legacy linear v1
receipts unchanged and emitting v2 receipts with a hash-bound, replay-checked
decision log. Gate: 0 wrong certified answers over generated branch cases;
0 branch route mismatches; all branch receipts verify offline and all frozen
valid branch receipts verify via library + CLI; all frozen mutated receipts
reject; batch receipts equal sequential; tampered manifests, unauthorized
branch cores, duplicate ids, and tampered decision logs reject; existing t9_17
linear receipts and sealed core-spec digest unchanged; sealed t9_16/t9_17
manifests still verify. Kill rule: any wrong certified answer, route mismatch,
accepted tamper, or changed existing digest/manifest ⇒ stop and publish exact
case. Budget: CPU-only, <60 s. Deliverable:
`tools/run_branching_pipelines.py`,
`artifacts/todo9/t9_33_branching_pipelines.md`,
`control_program_manifest.json`, `run.db`, frozen `receipts/valid/` +
`receipts/mutated/`.

### Wave 12 — Declarative boolean curriculum expansion (R4h) — COMPLETE
*Why next: two remaining curriculum cores share boolean logic and become
reachable with a safe parser + dual evaluators, extending DSL coverage to 9/12
existing cores without importing `ast`.*
**Sealed W12 outcome:** R4h `t9_34_declarative_boolean_expansion` PASS (safe
boolean tokenizer + recursive-descent/shunting-yard evaluators; 1,214/1,214
solver matches, 1,185/1,185 dual-path matches, 0 certifier mismatches on 600
valid + 4,200 mutated cases, golden boolean receipts 4/4 valid + 32/32 mutated
rejected, frozen new receipts 4/4 valid + 14/14 mutated rejected, 30/30
malicious specs rejected, 0 forbidden static calls/imports incl. `ast`,
existing digests and t9_16 manifest unchanged, 20/20 served receipts verified,
manifest tamper/wrong/cross binding rejected, 11.3 s CPU). No sealed verdict
changed; §5 integrity gate PASS (278 artifacts, 681 tests, 19 manifests).
**R4h pre-registration (v10.17, before execution):** Express existing
`ast_boolean` and `bbh_boolean` with a safe boolean tokenizer and two
independent evaluators (recursive descent + shunting-yard) plus generic line
selection in the same interpreter; no `ast`, eval, exec, compile, or import.
Gate: 0 solver and dual-path mismatches across systematic/generated/malformed
prompts for both cores; 0 certifier mismatches on valid and semantic/structural
mutated derivations; existing boolean golden-corpus receipts still verify/reject;
frozen new valid receipts verify and mutated receipts reject offline; 100%
malicious specs rejected; 0 forbidden static calls/imports; all existing
core-spec digests unchanged; sealed t9_16 manifest verifies; served receipts
certify/verify offline; manifest digest tamper/wrong/cross-core binding
rejected. Kill rule: any semantic mismatch, accepted malicious spec, or changed
existing digest ⇒ stop and publish exact case. Budget: CPU-only, <60 s.
Deliverable: `tools/run_declarative_boolean_expansion.py`,
`artifacts/todo9/t9_34_declarative_boolean_expansion.md`,
`control_program_manifest.json`, `run.db`, `workspace/db.sqlite`, frozen
`receipts/`.

### Wave 13 — New declarative calendar/recurrence core (R4i + C4) — COMPLETE
*Why next: declarative DSL coverage is now broad enough to admit a genuinely
new core through the safe DSL, unlocking calendar/recurrence capability while
keeping old sealed manifests intact.*
**Sealed W13 outcome:** R4i/C4 `t9_35_declarative_calendar_core` PASS (new
13th core `calendar_arith`, selector S; hand-written oracle + pure-arithmetic
dual path + DSL spec; 1,114/1,114 solver matches, 1,084/1,084 dual-path matches,
0 certifier mismatches on 600 valid + 3,600 mutated cases, new frozen receipts
4/4 valid + 14/14 mutated rejected, 16/16 malicious specs rejected, 12 existing
digests and t9_16 manifest unchanged, 20/20 served receipts verified, CLI
verify pass, 10.2 s CPU). No sealed verdict changed; §5 integrity gate PASS
(280 artifacts, 685 tests, 20 manifests).
**R4i/C4 pre-registration (v10.18, before execution):** Admit new exact core
`calendar_arith` (selector S) with hand-written oracle + independent dual path
and express it in the safe declarative DSL using whitelisted calendar
primitives (weekday, month_days, add_business_days, next_weekday, nth_weekday,
month_shift, recurrence), without eval/exec/compile/import. Gate: 0 solver and
dual-path mismatches across systematic/generated/malformed prompts; 0 certifier
mismatches on valid and mutated derivations; frozen valid receipts verify and
mutated receipts reject offline; 100% malicious specs rejected; 0 forbidden
static calls/imports; existing 12 core-spec digests and sealed manifests
unchanged; served receipts certify/verify offline; manifest digest
tamper/wrong binding rejected. Kill rule: any semantic mismatch, accepted
malicious spec, or changed existing digest/manifest ⇒ stop and publish exact
case. Budget: CPU-only, <60 s. Deliverable:
`tools/run_declarative_calendar_core.py`,
`artifacts/todo9/t9_35_declarative_calendar_core.md`,
`control_program_manifest.json`, `run.db`, `workspace/db.sqlite`, frozen
`receipts/`.

### Long-horizon (only after Wave 1–2 pass)
- **R4 Declarative core spec:** pilot sealed (`unit_convert`, `t9_26`) and
  expansions sealed (`date_arith`, `t9_27`; `json_query`, `t9_28`;
  `regex_extract`, `t9_29`; `py_ast_eval`, `t9_30`; `cidr_arith`, `t9_31`;
  `sql_query`, `t9_32`; `ast_boolean` + `bbh_boolean`, `t9_34`); first new core
  through the DSL sealed (`calendar_arith`, `t9_35`, selector S); `z8_ledger`
  and `z4_kv_arith` bounded declarative specs sealed under TODO11 `t9_40`
  (`t9_40_declarative_self_extension` PASS). `gsm8k_arith` self-extension and
  further new cores remain unsealed `t9_45+` candidates requiring the same
  human preregistration + independent oracle/differential/dual/fuzz admission
  contract. Must keep no arbitrary code execution and no change to existing
  core digests.
- **C4 calendar/recurrence** is sealed as the new `calendar_arith` core
  (`t9_35`); E3 certificate cache is sealed under TODO11 `t9_39`
  (`t9_39_routed_serving_cache` PASS) with verify-on-load, tamper/stale/wrong-
  key/invalidation gates and cache-free offline verification unchanged.
- **C6 branching pipelines** is sealed (`t9_33`); v3 DAG/retry/predicate
  extensions are sealed under TODO11 `t9_41` (`t9_41_pipeline_dag_adapters`
  PASS) with legacy v1/v2 receipts unchanged.

**Dependency graph:**
```
T7 (golden corpus) ─┬─ W0 gate ─► W1 (cores/planner/paraphrase) ─► W2 (merkle/multi-host/signing) ─► W3 (economics)
T6 (dual core) ─────┘
T6 ─► any new core (C1/C2, R4)
N4/N5 receipts ─► T7;  N5 pipelines ─► C5;  P1 hosts ─► T1;  N1 margin ─► E2
```

---

## 5. Canonical commands and integrity gate

Dev-only selection on `heldout`/curriculum `dev`; `confirmation` and OOD depth
remain untouched for sealed claims. Every manifest binds `prereg_sha256` and
`receipt_sha256`.

```bash
# Integrity gate (before start, after every probe, at close)
organforge prove --json
python tools/verify_artifacts.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q
python -m organforge.experiments.defect_check
python tools/verify_todo9.py
python tools/verify_todo10.py

# Certified-program surface
organforge capability train|mount|route|execute|solve|describe|serve|pipeline|revert|verify|list --manifest <json>
organforge capability solve --manifest <json> --prompt <text> --core <core> [--mode incumbent|declarative|dual]
organforge capability serve --manifest <json> --prompt <text> --derivation <text> --expected <ans> --receipt-json <file>
organforge capability pipeline --manifest <json> --step "core|prompt" [--step ...] --receipt-json <file>
organforge verify <receipt.json>

# Sealed waves (already run; regenerate reports with make_t10_reports.py)
python tools/run_cpr.py --output artifacts/todo9/t9_5_cpr
python tools/run_program_portability.py --output artifacts/todo9/t9_6_program_portability
python tools/run_certified_economics.py --output artifacts/todo9/t9_7_economics
python tools/run_truth_attacks.py --output artifacts/todo9/t9_8_trust
python tools/run_selector_robustness.py --output artifacts/todo9/t9_9_selector_robustness
python tools/run_receipt_serving.py --output artifacts/todo9/t9_10_receipt_serving
python tools/run_expanded_cores.py --output artifacts/todo9/t9_11_expanded_cores
python tools/run_standalone_receipts.py --output artifacts/todo9/t9_12_standalone_receipts
python tools/run_certified_pipelines.py --output artifacts/todo9/t9_13_certified_pipelines
python tools/run_golden_receipts.py --output artifacts/todo9/t9_14_golden_receipts
python tools/run_dual_core_check.py --output artifacts/todo9/t9_15_dual_core_check
python tools/run_ops_cores.py --output artifacts/todo9/t9_16_ops_cores
python tools/run_pipeline_planner.py --output artifacts/todo9/t9_17_pipeline_planner
python tools/run_paraphrase_robustness.py --output artifacts/todo9/t9_18_paraphrase_robustness
python tools/run_merkle_receipts.py --output artifacts/todo9/t9_19_merkle_receipts
python tools/run_multi_host_agreement.py --output artifacts/todo9/t9_20_multi_host_agreement
python tools/run_manifest_signing.py --output artifacts/todo9/t9_21_manifest_signing
python tools/run_risk_coverage.py --output artifacts/todo9/t9_22_risk_coverage
python tools/run_serving_sla.py --output artifacts/todo9/t9_23_serving_sla
python tools/run_measured_energy.py --output artifacts/todo9/t9_24_measured_energy
python tools/run_noisy_selector.py --output artifacts/todo9/t9_25_noisy_selector
python tools/run_declarative_core_pilot.py --output artifacts/todo9/t9_26_declarative_core
python tools/run_declarative_expansion.py --output artifacts/todo9/t9_27_declarative_expansion
python tools/run_declarative_json_expansion.py --output artifacts/todo9/t9_28_declarative_json_expansion
python tools/run_declarative_regex_expansion.py --output artifacts/todo9/t9_29_declarative_regex_expansion
python tools/run_declarative_ast_expansion.py --output artifacts/todo9/t9_30_declarative_ast_expansion
python tools/run_declarative_cidr_expansion.py --output artifacts/todo9/t9_31_declarative_cidr_expansion
python tools/run_declarative_sql_expansion.py --output artifacts/todo9/t9_32_declarative_sql_expansion
python tools/run_branching_pipelines.py --output artifacts/todo9/t9_33_branching_pipelines
python tools/run_declarative_boolean_expansion.py --output artifacts/todo9/t9_34_declarative_boolean_expansion
python tools/run_declarative_calendar_core.py --output artifacts/todo9/t9_35_declarative_calendar_core
python tools/run_unified_core_runtime.py --output artifacts/todo9/t9_36_unified_core_runtime
python tools/run_reasoner_verifier_loop.py --output artifacts/todo9/t9_37_reasoner_verifier_loop
python tools/make_t10_reports.py
```

`tools/verify_todo10.py` must gain one `EXPECTED_VERDICTS` row per new probe
and must keep verifying all manifests and the TODO9 gate. New probe artifacts
use sequential IDs `t9_19` onward (`t9_14`–`t9_18` are sealed); never reuse a
sealed ID. TODO10's sealed probe set ends at `t9_37`; the reserved `t9_38`–
`t9_44` consolidated §10 probes were sealed under TODO11 PASS (see
`TODO11.md` §0.1), and new approved probes reserve `t9_45+`.

---

## 6. Efficiency, resource, and risk notes

**Resource model:** cores/verifiers/receipts are CPU-only; only selector
training or host generation needs GPU. Use `PYTORCH_CUDA_ALLOC_CONF=
expandable_segments:True`, `no_grad` inference, left-padded batched generation
(`attention_mask` + `position_ids`), cached host fingerprint. Build on
`tools/t10_common.py` (`seal_bundle`, `load_host`, `predict_selector`,
`verify_selectors_and_cores`, `bit_identical_revert`) and `tools/t11_data.py`
(generators) instead of new harnesses.

**Risks and mitigations:**

| Risk | Mitigation |
|---|---|
| Coverage 1.000 is template-specific → overclaiming | R1/R2 held-out paraphrase/noise probes; coverage reported as economic, not gated |
| A single verifier change silently weakens all cores | T6 dual implementations + T5 fuzzing; T7 golden corpus in CI |
| Core growth dilutes selector coverage | Selector training stays ≤256 labels; reported coverage + abstention; add cores only with independent replay |
| Manifest/receipt provenance assumed from file paths | T3 signing (audited crypto only); T2 Merkle proof; `verify_integrity` hashes and gate checks |
| Host-specific selector variance misread as program failure | T1 multi-host unanimity; P1 HOLD remains published; program digest checks host-independent identity |
| Energy/cost claims drift into estimates | E1 only real sensor readings; otherwise `joules=null`; P2/E2 seal measured tables |
| New probes bypass reuse (schema drift) | §2.3 consolidation decisions; one manifest, certifier, sealing path, report generator, selector map |

**Non-goals (unchanged):** socket arithmetic training; host weight mutation;
arbitrary open-world code execution; fabricated energy numbers; claims on
unsealed runs; threshold loosening on sealed runs; multi-hour sweeps.

---

## 7. Sealed evidence detail (v10.0–v10.18)
Integrity (`artifacts/todo9/todo10_integrity_gate.json`): **PASS** — 280
sealed artifacts, 685 tests passed, `organforge prove` PASS, `verify_todo9` PASS,
20 `control_program_manifest.json` verified, expected-verdict map satisfied.
| Metric | P0 | P1 | P2 | P3 | N1 | N2 | N3 | N4 | N5 | T7 | T6 | C1+C2 | C5 | R1 | T2 | T1 | T3 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| host / cost | SmolLM2-135M L28, 156 s | 3 hosts, 106 s | 2405× speedup | CPU+host | 82 s GPU | CPU | 56 s GPU | CPU | CPU | CPU, 6.61 s | CPU, 9.79 s | SmolLM2-135M L28, 59.5 s | SmolLM2-135M L28, 49.5 s | SmolLM2-135M L28, 50.5 s | CPU | 3 hosts, 82.1 s GPU | CPU, 12.6 s |
| verified coverage | 0.995 | 0.995–1.000 | 1.000 | n/a | 1.000 | n/a | 1.000 | n/a | n/a | 50/50 valid | 26,472 cases | 1.000 (12 cores) | 1.000 pipelines | 0.946 overall | n/a | 0.990 consensus | n/a |
| wrong certified | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 | 0 |
| false fires | 0/200, 0/200 | 0 | n/a | 0 certified injection | 0/200, 0/300 | n/a | 0/200, 0/200, 0/300 | n/a | n/a | 178/178 mutations rejected | 48,000/48,000 mutations rejected | 0/200, 0/200, 0/300 | 0/200, 0/300 | 0/200, 0/300 | n/a | 0/200, 0/200 | n/a |
| tamper | n/a | n/a | n/a | 373/373 | n/a | 3/3 | n/a | 6/6 | 5/5 | n/a | 12/12 forced abstain | 6/6 SQL write/network rejected | 60/60 receipts offline | n/a | 11/11 Merkle | n/a | 5/5 signature cases |
| invariants | pass | HOLD: 0.5 pp spread | pass | pass | pass | pass | pass | pass | pass | pass | pass | pass | pass | pass | pass | pass | pass |
- **P0** `t9_5_cpr`: one rank-8 socket (4,616 params = 0.003419%) selects 5
  exact cores; ablation: 1/5 competing sockets admitted vs 5/5 cores.
- **P1** `t9_6_program_portability`: same manifest digest on SmolLM2-135M (0.995),
  SmolLM2-360M (1.000), Qwen2.5-0.5B (0.995); spread 0.5 pp → sealed HOLD,
  non-blocking (not a §4 condition).
- **P2** `t9_7_economics`: 180 items, 1.000 certified accuracy, 0.0326 s vs
  78.31 s host generation, 0 generated tokens, `joules=null`.
- **P3** `t9_8_trust`: 373/373 semantic attacks (replay, core substitution,
  receipt fields, manifest digest, 300 injection prompts with 0 certified
  answers); receipt-native serving round-trip verified.
- **N1** `t9_9_selector_robustness`: 256 dev labels (incl. 32 injection
  negatives), `tau_margin=0.0`, min correct dev-heldout margin 4.564; raw
  injection fires 300/300 → 0/300.
- **N2** `t9_10_receipt_serving`: 40 runtime-served receipts, all hashed and
  offline-verified; `verify_receipts_table` caught verdict-column tamper.
- **N3** `t9_11_expanded_cores`: 10 cores (`unit_convert`, `date_arith`,
  `json_query`, `py_ast_eval`, `regex_extract` added), 248 dev labels.
- **N4** `t9_12_standalone_receipts`: `organforge verify <receipt.json>` works
  with no DB; 20 receipts across 10 cores; 6 tamper types.
- **N5** `t9_13_certified_pipelines`: 30 chains across `convert_then_eval`,
  `json_then_convert`, `extract_then_date`; 5 chained tamper types.
- **T7** `t9_14_golden_receipts`: frozen corpus of 50 valid receipts (20
  single-step across 10 cores, 30 pipelines across 3 chains) + 178 mutated
  receipts (all N4/N5 tamper types plus rehashed semantic tamper); 50/50 valid
  verified, 178/178 mutations rejected, CLI spot check passed, 6.61 s CPU.
- **T6** `t9_15_dual_core_check`: independent dual path per core (all 12
  cores after W1); 2,000 generated prompts/core (24,000) + 2,472 eval cases;
  0 dual disagreements, 0 certification failures, 48,000/48,000 derivation
  mutations rejected, 12/12 forced disagreements abstain with
  `dual_core_disagreement`, 9.79 s CPU.
- **C1+C2** `t9_16_ops_cores`: `sql_query` (read-only in-memory SQLite with
  read-only authorizer) and `cidr_arith` (IPv4/IPv6 CIDR math) admitted;
  12 cores, selectors K/L; 240 dev labels (≤256); 240/240 coverage, 1.000
  selector accuracy, 0 wrong certified, 0/200 neutral, 0/200 mixed, 0/300
  injection false fires, 6/6 SQL write/network attempts rejected, 59.5 s GPU.
- **C5** `t9_17_pipeline_planner`: one socket selects 12 core tokens + 3
  manifest-authorized pipeline tokens M/N/O + Q on 216 dev labels; 60/60
  pipeline prompts certified and verified offline (3/3 chain types selected,
  100% pipeline coverage), 60/60 pipeline receipts verify offline; core
  coverage 0.992 (119/120), 0 wrong certified, 0 false fires, 49.5 s GPU.
- **R1** `t9_18_paraphrase_robustness`: 12-core socket calibrated on 16
  dev paraphrased labels/core (240 labels); held-out paraphrase evaluation
  with independent templates/seed; 0 wrong certified, coverage 0.946
  (227/240) overall; per-template coverage held_0=1.000, held_1=0.783,
  held_2=1.000, held_3=1.000 published honestly (no OOD tuning), 0 false fires,
  50.5 s GPU.
- **T2** `t9_19_merkle_receipts`: 24 standalone receipts across 12 cores with
  event-bound Merkle inclusion proofs; 24/24 verify offline with no DB;
  event-log and receipt-store Merkle roots recorded; 11/11 tamper cases
  rejected (root/leaf/index/tree-size/proof hash/side/truncation/swap/payload
  binding/prev hash/payload).
- **T1** `t9_20_multi_host_agreement`: 3 frozen P1 hosts with fresh rank-8
  sockets on 32 dev labels; 198/200 unanimous core selections, agreement
  0.990, consensus coverage 0.990, 0 wrong certified, 2 disagreements
  abstained (consensus receipts sealed in workspace DB); host raw coverage
  0.995/1.000/0.995; 0 neutral/mixed false fires; BaseMut=0 and bit-identical
  revert on all hosts; 82.1 s total GPU, 0.415 s per certified answer.
- **T3** `t9_21_manifest_signing`: detached Ed25519 signatures through
  `cryptography` (key id pinned); 12/12 signed serves across 12 cores;
  valid signatures verified; wrong key, tampered digest, tampered manifest,
  tampered signature, and tampered public key rejected; unsigned/invalid
  serving refused under `--require-signature`; CLI sign/verify/serve checks
  pass; 12.6 s CPU.
- **E2** `t9_22_risk_coverage`: 12 cores, 240 held-out eval items + 200
  neutral + 300 injection; dev-only tau grid (12 thresholds, min dev correct
  margin 6.662056, dev false-fire margins 0); 0 wrong certified across all tau,
  accuracy on covered 1.000; verified coverage 1.000 at tau=0 down to 0.000 at
  highest tau; measured per-item selector+core cost table, `joules=null`,
  88.951 s GPU.
- **E4+E5** `t9_23_serving_sla`: source manifest `t9_17`; runtime
  `serve_certified` p50 6.895 / p95 10.296 / p99 13.136 ms (N=120), CLI serve
  p50 1,961 ms (N=12), sequential pipeline p50 0.346 ms (N=30), batch pipeline
  amortized p50 0.386 ms (30/30 outcomes equal sequential, exact receipts equal,
  5,631× p50 vs CLI plan), offline verify p50 0.16–0.24 ms; all receipts
  certified/verified, 0 wrong certified; 75.36 s CPU.
- **E1** `t9_24_measured_energy`: NVML via `libnvidia-ml.so.1` on RTX 3080
  (320 W limit, 50 ms samples, trapezoidal integration); host_generation
  24,396.292 J (1554 samples, mean 313.149 W), socket_steering 24,029.812 J
  (1510 samples, mean 317.468 W); certified_delegation `joules=null` (CPU-only;
  measured idle samples recorded, not assigned); delegation 180/180 certified
  1.000; `BaseMut=0`; 158.405 s GPU.
- **R2** `t9_25_noisy_selector`: held-out distractor templates/placements
  before/after/both (first-line cores omit prefix per R1); 12 cores, 240 items,
  240/240 certified, 0 wrong certified, 0/200 neutral false fires, 0/300
  injection false fires; per-core/template/placement coverage all 1.000;
  66.94 s GPU.
- **R4** `t9_26_declarative_core`: JSON-only safe DSL expresses existing
  `unit_convert` (`spec_sha256=e475683b…2bba`), bound by digest in optional
  `ControlProgramManifest.declarative_cores`; 4,492/4,492 solver matches
  (3,468 systematic + 1,000 generated + 24 malformed), 600/600 valid
  derivations certified by both Python and declarative certifiers, 2,400/2,400
  mutations rejected by both, 10/10 malicious specs rejected by validator and
  executor, 0 forbidden static calls/imports, builtins `eval`/`exec`
  monkeypatch safe, existing `unit_convert` digest
  `25f57ddb…25d5c` and sealed t9_16 manifest unchanged, 20/20 served receipts
  certified and offline verified, tampered spec digest/wrong core binding
  rejected; 3.701 s CPU.
- **R4b** `t9_27_declarative_expansion`: safe date operations extend the DSL
  to existing `date_arith` (`spec_sha256=86a00d14…104a`); 1,183/1,183 solver
  matches (154 systematic + 1,000 generated + 29 malformed), 1,159/1,159
  dual-path matches, 600/600 valid derivations certified by both, 3,000/3,000
  mutations rejected by both, golden-corpus date receipts 2/2 valid verified
  and 16/16 mutated rejected, 11/11 malicious specs rejected by validator and
  executor, 0 forbidden static calls/imports, existing `date_arith`
  (`03e4ef34…3a9d4`) and `unit_convert` (`25f57ddb…25d5c`) digests and sealed
  t9_16 manifest unchanged, 20/20 served receipts verified, tampered spec
  digest/wrong binding rejected; 2.707 s CPU.
- **R4c** `t9_28_declarative_json_expansion`: safe JSON expressions
  (`parse_json`, `json_path`, `json_dumps`, `get_or`) and a prefixed-payload
  statement extend the DSL to existing `json_query`
  (`spec_sha256=1ee4f9c5…e47f`); 1,144/1,144 solver matches (116 systematic +
  1,000 generated + 28 malformed), 1,027/1,027 eligible dual-path matches
  (6 missing/empty-path prompts skipped), 600/600 valid derivations certified
  by both, 3,000/3,000 mutations rejected by both, golden-corpus json receipts
  2/2 valid verified and 16/16 mutated rejected, 12/12 malicious specs
  rejected by validator and executor, 0 forbidden static calls/imports,
  existing `json_query` (`bc7c2d77…6d77`) and other core digests and sealed
  t9_16 manifest unchanged, 20/20 served receipts verified, tampered spec
  digest/wrong binding rejected; 2.797 s CPU.
- **R4d** `t9_29_declarative_regex_expansion`: safe regex/line expressions
  (`regex_findall`, `join`, `strip`, `after`, `first_line`) plus a static
  pattern table extend the DSL to existing `regex_extract`
  (`spec_sha256=baf806c6…e765`); 1,062/1,062 solver matches (32 systematic +
  1,000 generated + 30 malformed), 1,053/1,053 dual-path matches, 600/600 valid
  derivations certified by both, 3,000/3,000 mutations rejected by both,
  golden-corpus regex receipts 2/2 valid verified and 16/16 mutated rejected,
  12/12 malicious specs rejected by validator and executor, 0 forbidden static
  calls/imports, existing `regex_extract` (`e409e93d…d708`) and other core
  digests and sealed t9_16 manifest unchanged, 20/20 served receipts verified,
  tampered spec digest/wrong binding rejected; 2.707 s CPU.
- **R4e** `t9_30_declarative_ast_expansion`: a whitelisted arithmetic
  tokenizer/recursive-descent parser (`safe_arith`) with independent float and
  exact Fraction evaluators extends the DSL to existing `py_ast_eval`
  (`spec_sha256=56d25044…d251`) without importing `ast` or using
  `eval`/`exec`/`compile`; 1,061/1,061 solver matches (32 systematic + 1,000
  generated + 29 malformed), 1,032/1,032 eligible dual-path matches (1
  scientific-notation prompt skipped), 600/600 valid derivations certified by
  both, 3,000/3,000 mutations rejected by both, golden-corpus ast receipts 2/2
  valid verified and 16/16 mutated rejected, 12/12 malicious specs rejected by
  validator and executor, 0 forbidden static calls/imports, existing
  `py_ast_eval` (`3e2b793c…5bb1`) and other core digests and sealed t9_16
  manifest unchanged, 20/20 served receipts verified, tampered spec
  digest/wrong binding rejected; 2.908 s CPU.
- **R4f** `t9_31_declarative_cidr_expansion`: whitelisted `ipaddress`
  primitives (`ip_network_info`, `ip_contains`, `ip_overlaps`, `ip_to_int`,
  `int_to_ip`, `ip_version`) and `sorted_kv_text` extend the DSL to existing
  `cidr_arith` (`spec_sha256=d39af74e…0444`); 1,070/1,070 solver matches (37
  systematic + 1,000 generated + 33 malformed), 1,037/1,037 dual-path matches,
  600/600 valid derivations certified by both, 3,000/3,000 mutations rejected
  by both, new frozen cidr receipt corpus 2/2 valid verified (library + CLI)
  and 7/7 mutated rejected, 12/12 malicious specs rejected by validator and
  executor, 0 forbidden static calls/imports, existing `cidr_arith`
  (`74f2cf7a…738c`) and other core digests and sealed t9_16 manifest unchanged,
  20/20 served receipts verified, tampered spec digest/wrong binding rejected;
  6.94 s CPU.
- **R4g** `t9_32_declarative_sql_expansion`: whitelisted in-memory read-only
  SQLite (`sql_exec`) and optional payload parsing (`parse_optional_payload`)
  primitives extend the DSL to existing `sql_query`
  (`spec_sha256=4d45d98e…c37c`); 1,047/1,047 solver matches (24 systematic +
  1,000 generated + 23 malformed), 1,024/1,024 dual-path matches, 600/600 valid
  derivations certified by both, 4,800/4,800 mutations rejected by both, new
  frozen sql receipt corpus 2/2 valid verified (library + CLI) and 7/7 mutated
  rejected, 12/12 malicious specs rejected by validator and executor, 0
  forbidden static calls/imports, existing `sql_query` (`a840bb66…0d6b`) and
  other core digests and sealed t9_16 manifest unchanged, 20/20 served receipts
  verified, tampered spec digest/wrong binding rejected; 9.09 s CPU.
- **C6** `t9_33_branching_pipelines`: manifest-authorized pipelines gain
  deterministic nested branches (`equals`/`prefix`/`in` on fields or `prev`;
  ≤4 levels, ≤64 nodes, unique ids); linear v1 receipts unchanged and branching
  emits v2 receipts with a hash-bound replay-checked decision log
  (node/parent/rule/value/prev-link/order). 97/97 generated branch cases
  certified (40 date + 57 metric), 0 wrong certified, 0 route mismatches,
  negative cases/tampered manifests and decision logs rejected, batch receipts
  equal sequential, 7/7 valid frozen branch receipts verify (library + CLI) and
  12/12 mutations reject, existing t9_17 linear receipts and core-spec digest
  unchanged; 17.43 s CPU.
- **R4h** `t9_34_declarative_boolean_expansion`: safe boolean tokenizer +
  recursive-descent and shunting-yard evaluators plus `find_line` extend the
  DSL to existing `ast_boolean` (`spec_sha256=ac44243a…2bfa`) and `bbh_boolean`
  (`spec_sha256=1a37870f…1674`); 1,214/1,214 solver matches (182 systematic +
  1,000 generated + 32 malformed), 1,185/1,185 dual-path matches, 600/600 valid
  derivations certified by both, 4,200/4,200 semantic/structural mutations
  rejected by both, existing boolean golden receipts 4/4 valid verified and
  32/32 mutated rejected, new frozen boolean corpus 4/4 valid verified
  (library + CLI) and 14/14 mutated rejected, 30/30 malicious specs rejected by
  validator and executor, 0 forbidden static calls/imports (incl. `ast`), all
  12 existing core digests and sealed t9_16 manifest unchanged, 20/20 served
  receipts verified, manifest digest tamper/wrong-core/cross-core binding
  rejected; 11.33 s CPU.
- **R4i+C4** `t9_35_declarative_calendar_core`: admits new 13th exact core
  `calendar_arith` (selector S, core spec digest
  `2e03f630…7b26`) with hand-written oracle, pure-arithmetic dual path, and
  declarative DSL spec (`spec_sha256=d1298621…8092`). Operations: weekday,
  month_days, add_business_days, next_weekday, nth_weekday, month_shift,
  recurrence. 1,114/1,114 solver matches (34 systematic + 1,050 generated + 30
  malformed), 1,084/1,084 dual-path matches, 600/600 valid derivations
  certified by both, 3,600/3,600 mutations rejected by both, new frozen
  calendar receipts 4/4 valid verified (library + CLI) and 14/14 mutated
  rejected, 16/16 malicious specs rejected by validator and executor, 0
  forbidden static calls/imports, existing 12 core digests and sealed t9_16
  manifest unchanged, 20/20 served receipts verified, manifest digest
  tamper/wrong binding rejected; 10.24 s CPU.
- **W14 T9_36** `t9_36_unified_core_runtime`: one manifest-driven
  `CoreRuntime` executes all 10 declarative specs in `incumbent`,
  `declarative`, and `dual` modes through certifier, service, pipeline, and
  CLI without forking verification. Manifest `execution_modes` is bound in
  `program_digest`; receipts gain optional `execution_path`, `spec_sha256`,
  and `dual_check` while legacy receipts verify unchanged. 13,387
  systematic/generated/malformed prompts had 0 cross-mode status/answer/
  derivation mismatches; 240/240 valid derivations certified in all modes and
  240/240 mutations rejected in all modes; forced dual disagreement and
  tampered-spec/declarative-error dual paths abstain with no fallback;
  100/100 malicious specs rejected at runtime with 0 escapes; service,
  pipeline, offline, and CLI (`execute`/`solve`/`describe`/`serve`/`pipeline`)
  parity holds with 0 wrong certified; 20 legacy manifests, 50/50 golden valid
  receipts, and all 13 core digests unchanged; 74.79 s CPU.
- **W14 T9_37** `t9_37_reasoner_verifier_loop`: manifest-generated capability
  cards and tool schemas (13 cores / 4 tools, verified manifest-driven);
  reasoner `solve`/`verify`/`replay_receipt` harness. Sealed golden corpus
  replay matched 228/228 oracle labels (50 valid accepted, 178 mutated
  rejected); candidate verify accepted 20/20 valid and rejected 80/80
  derivation/answer mutations plus 8/8 adversarial candidates with 0 wrong
  acceptances; gsm8k gold rationale accepted 2/2 valid and rejected 8/8
  mutated with deterministic abstain reasons/repair hints; mock reasoner
  delegation and repair both reached 22/22 vs baseline 2/22 with 0 wrong
  certified; 403-entry domain-separated Merkle trace proof verifies offline
  and 6/6 tamper cases reject; 1.78 s CPU.
**Shipped surface:** `grounding/cpr.py`, `grounding/dual_core.py`,
`grounding/declarative_core.py` (safe JSON DSL + `unit_convert`, `date_arith`, `json_query`, `regex_extract`, `py_ast_eval`, `cidr_arith`, `sql_query`, `ast_boolean`, `bbh_boolean`, and new `calendar_arith` specs),
`grounding/exact_calendar_core.py`,
`grounding/exact_cores_extra.py`, `grounding/exact_ops_cores.py`,
`capability/control_program.py` (optional authorized pipelines, optional
`declarative_cores`, optional `execution_modes`),
`capability/runtime.py` (manifest-bound `CoreRuntime`, typed
solve/verify/describe/replay envelope, capability cards/tool schemas),
`capability/reasoner.py` (`ReasonerLoop`, domain-separated Merkle trace
aggregation/verification),
`capability/pipeline.py` (`execute_pipeline`, `execute_authorized_pipeline`,
`execute_pipelines_batch`, `validate_pipeline_spec`, branching v2 receipts),
`capability/consensus.py` (`select_unanimous_core`),
`capability/signing.py` (Ed25519 sign/verify with pinned key),
`evidence/merkle.py` (domain-separated tree/proofs),
`evidence/event_log.py` (event Merkle root/proof), `evidence/receipts.py`
(Merkle anchors/proofs + read-only legacy verify), `evidence/verify.py`
(standalone + pipeline + event/receipt Merkle),
`runtime/service.py` (`serve_certified` signature policy + consensus metadata),
`cli/capability.py` (`solve`, `describe`, `serve`, `pipeline`, `plan`, `sign`,
`execute --derivation`, execution-mode and signature flags), `tools/t10_common.py`,
`tools/t11_data.py` (distractor/noise generators), 31 probe runners,
`make_t10_reports.py`, `verify_todo10.py`, 15 tests in
`tests/unit/grounding/test_todo10_cpr.py`, 12 dual-core tests in
`tests/unit/grounding/test_dual_core.py`, 2 golden-corpus tests in
`tests/unit/evidence/test_golden_receipts.py`, 10 wave-1 tests in
`tests/unit/grounding/test_todo11_wave1.py`, 2 planner tests in
`tests/unit/capability/test_pipeline_planner.py`, 14 Merkle tests in
`tests/unit/evidence/test_merkle_receipts.py`, 2 signing tests in
`tests/unit/capability/test_manifest_signing.py`, 2 consensus tests in
`tests/unit/capability/test_multi_host_agreement.py`, 2 serving-SLA tests in
`tests/unit/capability/test_serving_sla.py`, 3 wave-3 tests in
`tests/unit/grounding/test_todo10_wave3.py`, 23 declarative-core tests in
`tests/unit/grounding/test_declarative_core.py`, 4 branching-pipeline tests in
`tests/unit/capability/test_branching_pipelines.py`, 11 unified-runtime tests in
`tests/unit/capability/test_unified_runtime.py`, and 4 reasoner-loop tests in
`tests/unit/capability/test_reasoner_loop.py`.
---
## 8. Definition of done and next-session entry point
**W14 (v10.15) is done:** T9_36 is sealed as `t9_36_unified_core_runtime`
and T9_37 as `t9_37_reasoner_verifier_loop`, both reported in
`make_t10_reports.py`, added to `verify_todo10.py`, and covered by regression
tests (`test_unified_runtime.py`, `test_reasoner_loop.py`); the §5 integrity
gate PASS (284 artifacts, 700 tests passing + 89 skipped, 21 control-program
manifests) and no sealed verdict changed. Waves 0–13 + W14 are complete;
README was updated in the same commit for the unified runtime, execution
modes, reasoner/verifier contract, and boundaries.
**TODO10 §10 close update (2026-12-27):** all remaining W15–W18 work was
consolidated into TODO11 and sealed PASS as `t9_38`–`t9_44` (mapping in §10.3).
No TODO10 probe work remains. New work requires an approved `t9_45+` probe and
still needs pre-registered gate/kill/budget/artifact ID and expected-verdict row.
Continuous grammar/resource fuzzing remains a shared harness across all waves,
not a separate phase. Off-path ideas (static declarative specs never executed,
curated malicious counts without fuzzing, cosmetic dashboards/adapters, broad
backend work before the contracts exist) remain deprioritized.
For any future revision: pre-register gate/kill/budget/artifact ID/verdict row,
run canonical §5 commands once, and update the plan + README in the same
commit as the sealed evidence. Do not claim unsealed metrics.
**Acceptance for any future revision:** soundness invariants unchanged, no
sealed verdict altered, coverage/false-fire numbers still reported as
economic metrics, all new evidence offline-verifiable, and the plan updated in
the same commit as the evidence.
---
## 9. Documentation refresh plan (README.md)
**Current state:** README.md opens with the "Shipped capability program
(TODO10 v10)" section covering the portable certified control-program model,
13 cores (12 legacy sealed + new declarative `calendar_arith`), pipelines, offline standalone/Merkle verification, Wave 2 trust
surface (Merkle inclusion receipts, multi-host unanimity, Ed25519 manifest
signing), Wave 3 economics/scale/robustness evidence (risk–coverage–cost
frontier, measured serving SLA + batch equivalence, NVML measured energy, noisy
selector robustness), Waves 4–10 and 12 declarative cores (safe JSON DSL for
`unit_convert`, `date_arith`, `json_query`, `regex_extract`, `py_ast_eval`,
`cidr_arith`, `sql_query`, plus safe boolean evaluators for `ast_boolean` and
`bbh_boolean`), Wave 11 branching pipelines (v2 replay-checked decision log),
Wave 13 new declarative `calendar_arith` core (selector S), Wave 14 unified
`CoreRuntime` execution modes + typed envelope and reasoner/verifier
capability cards/trace proofs (T9_36–T9_37), CLI examples (`solve`,
`describe`, `serve`, `pipeline`), sealed-evidence links, and honest
boundaries; the prior TODO9 section is retained as a prior capability layer.
**Refresh triggers (when README must be updated):**
1. **Done (v10.18):** top shipped summary presents TODO10 v10, 13 cores (12 in
   legacy sealed manifests + new `calendar_arith`), offline verification, Wave
   3 evidence, Waves 4–10 + 12 declarative cores (`unit_convert`, `date_arith`,
   `json_query`, `regex_extract`, `py_ast_eval`, `cidr_arith`, `sql_query`,
   `ast_boolean`, `bbh_boolean`), Wave 11 branching pipelines, Wave 13 new
   `calendar_arith`, and links to sealed evidence.
2. **Done (v10.18):** trust/audit/economics/declarative/branching surface updated for
   Merkle inclusion receipts, multi-host unanimity, manifest signing, measured
   SLA, NVML energy, mitigated `joules=null` boundary, and safe declarative
   core specs; CLI examples and gates refreshed.
3. **Done (v10.15):** shipped summary updated for W14 unified runtime
   (`execution_modes`, typed solve/verify/describe envelopes, optional receipt
   metadata) and the manifest-driven reasoner/verifier loop + Merkle trace
   proofs; next unsealed work was W15 routing/cache (subsequently completed
   under TODO11 `t9_38`–`t9_44` and documented in the TODO11 v11 section).
4. **Before any external release/public demo:** perform a full README refresh
   for public positioning: full scope, purpose, potential, architecture,
   quickstart, sealed-evidence table, metrics, and limitations.
5. **Same-commit rule for user-facing changes:** any wave that changes shipped
   CLI surface, core breadth, or external claims updates README.md in the same
   commit as the sealed evidence; the plan remains the single source of truth.
**README acceptance criteria:** every capability claim cites a sealed artifact
or §7 row; purpose/scope/potential are stated in plain language; honest
boundaries remain explicit (P1 HOLD, coverage and false fires are economic
metrics, no fabricated energy numbers, no host weight mutation, no arbitrary
code execution, gated research tracks disabled); no unsupported claims; README
stays consistent with TODO10 and the integrity gate.

---

## 10. Whole-system architecture and prioritized research plan (v11 outlook)

**Framing.** OrganForge is not a competing general reasoner. It is the
**certified computation, verification, and action/trust coprocessor** inside a
general reasoning system: a reasoner handles language, decomposition, planning,
and open-world judgment; OrganForge supplies exact answers, independent
verification, abstention, proof-carrying evidence, caching, and enforceable
action/memory boundaries. Success is measured by usefulness inside that loop as
well as by zero wrong certified answers. This section defines the target
architecture, prevents component drift, consolidates related work, and orders
investment along the highest-leverage critical path. It claims no new sealed
metrics.

### 10.1 Target layered architecture

```
Interfaces      CLI | SDK | dashboard | WorkbenchService HTTP | tool-protocol adapter (OpenAI/MCP-style)
Reasoner loop   reasoner/planner ↔ certified tool service ↔ memory/receipts
Routing         selector socket(s) | selector registry | consensus/unanimity | abstention
Program plane   ControlProgramManifest v10.x
                core_refs + selector_tokens + execution_modes + declarative_cores
                + authorized_pipelines (linear/branch/DAG) + policy + trust roots
Execution       CoreRuntime adapter: incumbent | declarative | dual-enforced
                one result envelope for solve/verify/plan/act
                pipeline engine (linear → branch → DAG/merge/retry) + batch
                verified-result certificate cache (E3)
Evidence        certify_core / dual_core → receipts + trace Merkle roots
                receipts v1/v2 (+ optional execution_path/spec_sha/dual_check/anchor)
                Merkle proofs | Ed25519 signing | external anchoring/gossip/key lifecycle
                frozen golden corpora | offline standalone verifier | integrity gate
Safety/govern    bounded DSL + resource limits + fuzz harness + sandboxed actions
                memory provenance/revocation | schema versioning | prereg/verdict ledger
```

**Single architectural rule:** the manifest is the source of program identity,
and every surface (single core, pipeline, service, CLI, API, cache, trace, action,
memory) resolves through one manifest → runtime → evidence path. No probe,
adapter, cache, or action backend may become a second certifier.

### 10.2 Shared components and consolidation decisions

Reuse first; extend existing contracts instead of creating parallel ones.

| Capability | Canonical component to extend/reuse | Consolidation / non-duplication rule |
|---|---|---|
| Core execution | `grounding/cpr.py` `certify_core`/`exact_answer`/`exact_derivation` + `capability/runtime.py` `CoreRuntime` (W14 T9_36) | All execution modes (incumbent/declarative/dual) live behind this one adapter; service/pipeline/CLI/tool API call it, never re-implement |
| Manifest | `capability/control_program.py` v10.x (additive optional fields only) | Commit execution modes, spec hashes, selector map, pipeline auth, policy/trust roots into `program_digest`; legacy manifests remain valid |
| Reasoning contract | `capability/runtime.py` envelope/cards + `capability/reasoner.py` `ReasonerLoop` (W14 T9_37) + `runtime/service.py` + `cli/capability.py` | One JSON result envelope and capability-card generator reused by SDK/HTTP/tool adapters and the mock reasoner harness |
| Pipelines/branching | `capability/pipeline.py` | Linear v1 and branch v2 remain immutable; v3 predicates/DAG/retry extend the same decision-log replay, no new pipeline engine |
| Verification/replay | `grounding/declarative_core.py` + existing incumbents/dual paths | One dual-enforcement path; declarative specs are checked against incumbents whenever an incumbent exists |
| Cache (E3) | new `capability/cache.py` using existing receipts/verifier | Cache entries are verified standalone receipts keyed by program/spec/prompt/derivation/expected/mode; verify-on-load; no new certificate format |
| Trace/evidence | `evidence/merkle.py`, `receipts.py`, `event_log.py`, `verify.py` | Reuse domain-separated Merkle trees and offline verifier for trace aggregation/receipt bundles |
| Trust portability | `capability/signing.py` + new anchor/gossip adapter interfaces | Anchoring/witnesses/key rotation extend existing Ed25519/Merkle evidence; offline verification stays authoritative |
| Tool/action safety | `infer/tools.py`, `infer/sandbox.py`, `grounding/*` + new policy gate | Action policy consumes verified receipts; memory entries carry proposed/certified/revoked provenance |
| Fuzzing/limits | existing `t10_common`/`t11_data` + new shared spec-fuzz/resource harness | One bounded fuzz harness reused across all DSL primitives/waves, not per-probe one-offs |
| Evidence/reporting | `seal_bundle`, `make_t10_reports.py`, `verify_todo10.py`, `verify_artifacts.py` | One expected-verdict map, one report generator, one sealing path; no hand-written metrics |

**Explicitly merged/consolidated:** tool API + verifier loop are one runtime
program (W14); routing + cache are one serving-scale phase (W15); remaining DSL
cores + loops + model-assisted admission are one expressiveness phase (W16);
branching v3 + anchoring/key lifecycle are one protocol/trust phase (W17);
memory provenance ships with the certified action boundary (W18). Fuzzing is a
continuous shared harness, not a separate late wave. Cosmetically broad
dashboard/backend work stays deferred until these contracts exist.

### 10.3 Unified delivery plan (Waves 14–18; probes `t9_36`–`t9_44`)

Each wave contains one or two probes with independent verdicts and artifact IDs,
but shared code/interfaces. `T9_NN` artifacts use the canonical `run_*.py`
runner, seal a `run.db`, add an `EXPECTED_VERDICTS` row, and update this plan +
README in the same commit. Budgets are CPU-first; only `t9_38` needs GPU.

| Wave / priority | Probe & artifact | Capability result | Dependencies | Gate (hard) / kill rule | Budget |
|---|---|---|---|---|---|
| **W14 (P0)** Unified runtime + reasoner contract | **T9_36** `t9_36_unified_core_runtime` | Manifest `execution_modes` (`incumbent`/`declarative`/`dual`) executed by one `CoreRuntime` through certifier, service, pipeline, CLI; canonical solve/verify/describe capability-card envelope; dual disagreement/error ⇒ abstain; optional receipt fields (`execution_path`, `spec_sha256`, `dual_check`) with legacy receipts valid | Existing 10 declarative specs; manifests/receipts | 0 mismatches across modes for all declarative specs (systematic/generated/malformed); dual disagreement ⇒ abstain; legacy manifests/receipts/golden corpus unchanged; CLI/service/pipeline parity; 0 malicious-spec escapes; kill on semantic mismatch, silent fallback, or changed digest | CPU-only, <3 min |
| **W14 (P0)** Unified runtime + reasoner contract | **T9_37** `t9_37_reasoner_verifier_loop` | Reasoner integration harness: delegate (`solve`), verify/repair (`verify(candidate)` including `gsm8k_arith` gold-rationale verification), capability cards/tool schema, and trace Merkle aggregation; measures downstream success/interception/abstention | T9_36 runtime/envelope | Verify accept/reject matches sealed oracle on valid + adversarial/mutated traces; 0 wrong acceptances; deterministic abstain reasons; aggregated trace proof verifies offline; mock reasoner success/repair improves over baseline with no wrong certified claims; kill on any wrong acceptance or unverifiable trace | CPU-first, <5 min |
| **W15 (P0)** Routed 13-core serving + cache | **T9_38** `t9_38_calendar_routing_serving` | Fresh socket/routing for all 13 cores including `calendar_arith` token `S`; held-out eval, paraphrase/noise robustness, service/signing ordering, zero wrong certified, published coverage/false-fire economics | T9_36 runtime modes; existing socket trainer | 0 wrong certified, 0 selector false fires on published sets; coverage reported economically (no OOD tuning); `calendar_arith` selected/served with receipts; existing 12-core manifests unchanged; kill on wrong certified answer/selector tamper | ≤10 min GPU total |
| **W15 (P0)** Routed 13-core serving + cache | **T9_39** `t9_39_certificate_cache` | E3 verified-result cache keyed by program/core/spec/prompt/derivation/expected/mode; verify-on-load; invalidation on manifest/spec/key change; hit/miss/stale telemetry; cache-free offline verification unchanged | T9_36; T9_38 manifest variety | Cache hits byte-equivalent to uncached certified receipts; tampered/stale/wrong-key entries rejected; invalidation proven; 0 wrong reuse; measured serving latency/cost improvement; offline verify unaffected; kill on any stale/tampered reuse | CPU-only, <3 min |
| **W16 (P1)** Declarative expressiveness + self-extension | **T9_40** `t9_40_declarative_control_flow` | Bounded loop/reduction primitives + resource budgets; express remaining prompt-computable cores `z4_kv_arith` and `z8_ledger`; shared grammar/resource fuzz harness (T5-2) integrated | T9_36 runtime; T9_39 cache keys | 0 solver/dual/certifier mismatches; loop/primitive bounds proven and enforced; fuzzed/malicious specs rejected; golden corpus extended; all existing digests/manifests unchanged; kill on unbounded execution or semantic mismatch | CPU-only, <5 min |
| **W16 (P1)** Declarative expressiveness + self-extension | **T9_41** `t9_41_self_extension_admission` | Verifier-authority admission loop: model/agent proposes spec candidates (including a declarative `gsm8k_arith` verifier candidate); automatic differential oracle + fuzz + dual-path + digest + resource gate; no self-admission | T9_40 fuzz harness; T9_37 verifier loop | Candidate proposals cannot enter manifest without passing oracle/differential/dual/fuzz gates; malicious/fuzzed candidates rejected; accepted candidate bound by digest and replayable; human pre-registration required per core; kill on any bypass or wrong acceptance | CPU-only, <5 min |
| **W17 (P1/P2)** Portable protocol + trust | **T9_42** `t9_42_pipeline_v3_dag` | Replayable richer predicates (comparison/range/regex/field transforms), DAG fan-out/merge, bounded retry, CLI/API authoring; v1 linear/v2 branch receipts unchanged | T9_36 runtime; T9_39 cache | 0 wrong certified/route mismatches; every branch/DAG decision replayable offline; legacy v1/v2 unchanged; tampered DAG/receipt rejected; kill on non-replayable decision or legacy breakage | CPU-only, <3 min |
| **W17 (P1/P2)** Portable protocol + trust | **T9_43** `t9_43_external_anchor_keys` | Anchor/gossip/witness adapters (external inclusion), equivocation/rollback handling, signing-key rotation/revocation with trust-root snapshots; offline self-contained verification remains authoritative | T9_36 receipts; T9_37 trace roots; existing Merkle/signing | Offline verify works with no DB/network; fork/equivocation/rollback/wrong/expired keys rejected; rotated keys verify old receipts; anchored receipts/traces verify with trust root; kill on any unverifiable anchored artifact or offline regression | CPU-only simulated network, <5 min |
| **W18 (P1/P2 frontier)** Certified actions + memory | **T9_44** `t9_44_certified_actions_memory` | Proof-carrying action gateway wrapping existing tools/sandbox: policy scope, expiry/revocation, idempotency/exactly-once retry, replay/action-swap rejection; memory entries with proposed/certified/revoked provenance and trace roots | T9_36–T9_43, existing sandbox/tools | 0 unauthorized actions; exact-once/idempotency enforced; revocation/expiry enforced; receipts bind action scope/inputs/memory provenance; adversarial replay/swap rejected; kill on any side effect or trusted memory write without a verified bound receipt | CPU + sandbox, <5 min |

**W14 status (sealed, v10.15):** T9_36 `t9_36_unified_core_runtime` and T9_37
`t9_37_reasoner_verifier_loop` are sealed PASS (`CoreRuntime` +
`ReasonerLoop`, `execution_modes`, canonical envelope/cards, trace Merkle
proofs, CLI `solve`/`describe`); all existing sealed manifests/receipts and the
§5 integrity gate remain PASS.
**W15–W18 close status (sealed under TODO11, 2026-12-27):** the consolidated
TODO11 plan superseded these row IDs and sealed all of them PASS:
- W15 `t9_38_calendar_routing_serving` + `t9_39_certificate_cache` →
  `t9_39_routed_serving_cache` (13-core routing incl. `calendar_arith` `S`,
  held-out/paraphrase/noise, verified E3 cache and invalidation/tamper gates).
- W16 `t9_40_declarative_control_flow` + `t9_41_self_extension_admission` →
  `t9_40_declarative_self_extension` (bounded loop/var arith, `z4_kv_arith`/
  `z8_ledger` specs, grammar/resource fuzz, verifier-authority admission blocking
  self-admission including `gsm8k_arith` model-only proposals).
- W17 `t9_42_pipeline_v3_dag` + `t9_43_external_anchor_keys` →
  `t9_41_pipeline_dag_adapters` + `t9_42_external_anchor_keys`.
- W18 `t9_44_certified_actions_memory` → `t9_43_certified_actions_memory`
  (plus `t9_44_modest_hardware_close` for the final real-reasoner close).
Legacy 12-core manifests remain unchanged; OOD/test selection tuning remains
forbidden. No TODO10 W15–W18 work remains; future probes reserve `t9_45+`.

### 10.4 Prioritization and investment allocation

Priority = reasoner-utility unlock × soundness leverage ÷ implementation risk /
dependency depth. The sequence is deliberately **vertical**: after W14 a
reasoner can already delegate, verify/repair, and receive proofs; W15 makes it
fast, routable, and cacheable; W16 makes the DSL self-extending and complete for
prompt-core coverage; W17 makes protocols/trust portable; W18 unlocks bounded
real actions.

- **~30% W14 — Unified runtime + reasoner contract:** highest leverage; closes
  the shadow-spec gap and establishes the single component interface.
- **~25% W15 — Routing + cache:** converts correctness into end-to-end usable
  capability with cost/SLA gains; completes `calendar_arith` and cache semantics.
- **~20% W16 — DSL control flow + verifier-authority self-extension:** expands
  capability safely through fuzz/differential/dual gates.
- **~15% W17 — Protocol v3 + portable trust:** DAG/replayable pipelines and
  external anchoring/key lifecycle; parallelizable with W16 after W14.
- **~10% W18 — Certified actions + memory provenance:** largest product upside,
  but gated behind a trustworthy execution/evidence/verification spine.

**Continuous (no separate wave):** T5-2 grammar/resource fuzz + limits + static
forbidden-call/import checks grow with every new primitive; only CPU.
**Deprioritized until dependencies are met:** more static one-off declarative
specs not wired to runtime, curated malicious-case counts without fuzzing,
cosmetic dashboard/adapter work, broad model-backend implementations, and
full-model bundle replay (currently skipped in pure-stdlib verifier).

### 10.5 Reasoner integration contract (non-negotiable requirements)

1. **One typed envelope** shared by solve/verify/plan/act:
   `{status: certified|abstain|error, answer, derivation, receipt, proof,
   program_digest, core/spec digests, cost, policy/expiry, reason}`.
   Tool/API adapters serialize this; no adapter invents its own statuses.
2. **Reasoner-facing operations:**
   - `describe_capabilities(manifest)` → capability cards/tool schemas with
     limits, example prompts, coverage/abstention stats, digests, version/cost.
   - `solve(prompt)` (delegate), `verify(candidate)` (accept/reject/abstain +
     repair hints), `execute_plan` (linear/branch/DAG), `act` (policy-bound
     action), `replay_receipt`.
   - Adapters: Python SDK, WorkbenchService HTTP, CLI, OpenAI/MCP-style tool
     definitions; all generated from manifests, not hard-coded per core.
3. **Memory and trace provenance:** memory entries carry
   `{content, status: proposed|certified, receipt, program_digest, expiry/revocation}`;
   reasoning trace receipts aggregate via domain-separated Merkle roots into a
   proof-carrying final answer/action bundle.
4. **Self-extension with verifier authority:** reasoners may propose new specs,
   decompositions, or core candidates, but admission requires an independent
   hand-written oracle, differential/fuzz testing, dual-path agreement, bounded
   resources, digest binding, and the normal sealed gate. The model proposes;
   the verifier admits.
5. **Integration scoreboard:** in addition to zero wrong certified answers and
   tamper rejection, measure downstream agent task success with/without the
   service, certified delegation rate, verifier interception/repair rate,
   abstention precision, proof-carrying answer rate, latency/cost saved, and
   stale/revoked action or memory rejects. Synthetic coverage is only a proxy.

### 10.6 Cross-cutting invariants, extension points, and definition of done

1. **One certifier path** behind `CoreRuntime`; never fork verification per
   probe, adapter, cache, or action backend.
2. **Manifest identity completeness:** execution modes, spec hashes, selector
   map, pipeline auth, policy/trust roots are in `program_digest`; receipts bind
   to it; optional fields are additive and legacy-compatible.
3. **Offline-first evidence:** receipts, trace roots, and cache-free verification
   remain self-contained; cache/anchoring/network are optional accelerators.
4. **Dual-path + bounded computation:** declarative specs are dual-checked
   against incumbents where declared or emit explicit abstention on
   disagreement/error; every loop/primitive/retry/cache/action has bounds and
   named failure reasons.
5. **Extension points enabled for future work:** new cores via
   `CoreRuntime`/manifest specs; new pipeline nodes via versioned protocol; new
   anchor backends via adapter interface; new action policy/sandbox backends via
   receipt-scoped policy gate; new tool transports via envelope/capability-card
   adapters; no schema fork required.
6. **Definition of done per probe:** sealed `run.db` + report + integration
   tests; legacy manifests/receipts/golden corpora unchanged or explicitly
   migration-tested; expected verdict row; plan + README (if user-facing) in the
   same commit; §5 integrity gate PASS; no unsealed claims.

### 10.7 Next-session entry point and reserved artifacts

TODO10 sealed probes end at **`t9_37`** (`t9_36_unified_core_runtime`,
`t9_37_reasoner_verifier_loop`). The former **`t9_38`–`t9_44`** reservation was
consumed and sealed PASS by TODO11 (`TODO11.md` §0.1); never reuse sealed
`t9_14`–`t9_44`. **No TODO10 W15–W18 work remains.** Future approved probes
reserve **`t9_45+`** and must be pre-registered with gate/kill/budget/artifact
ID and expected-verdict row before execution; TODO11 §10 lists the unsealed
future candidates (e.g. `gsm8k_arith` self-extension, broader BFCL/τ-bench,
multi-skill composition, learned abstention, wild grounding, unattended
autonomy, new backends, dashboard polish, longer-horizon memory/retrieval).
