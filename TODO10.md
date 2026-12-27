# TODO10.md — OrganForge v10: Portable Certified Control Programs

**Plan revision:** v10.14 (Waves 0–4 + W5–W9 declarative expansions complete; sealed state)
**Prepared:** 2026-12-26 · **Status:** §4 breakthrough MET; P0–P3, N1–N5, T7,
T6, C1+C2, C5, R1, T2, T1, T3, E2, E4+E5, E1, R2, R4 pilot, R4b–R4f
expansions sealed; 273 bundles, 671 tests, 16 control-program manifests,
integrity gate PASS; remaining work is optional long-horizon expansion in §4.
**Baseline:** `453ab6c` / TODO9 v9 (228 bundles, 593 tests) → v10.3 sealed
state `fe8dee3` (243 bundles, 608 tests) → W0 (245 bundles, 620 tests) → W1
(248 bundles, 634 tests) → W2 (255 bundles, 652 tests) → W3 (261 bundles, 657
tests) → W4 (263 bundles, 660 tests) → W5 (265 bundles, 662 tests) → W6
(267 bundles, 664 tests) → W7 (269 bundles, 666 tests) → W8 (271 bundles, 668
tests) → W9 (273 bundles, 671 tests,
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
  through the DSL sealed (`calendar_arith`, `t9_35`, selector S); next unsealed
  expansion step is to express the remaining three curriculum cores
  (`z8_ledger`, `z4_kv_arith`, `gsm8k_arith`) and/or admit further new cores
  through the safe DSL only after proving equivalence to hand-written oracles
  and extending dual-path/golden-corpus coverage. Must keep no arbitrary code
  execution and no change to existing core digests.
- **C4 calendar/recurrence** is sealed as the new `calendar_arith` core
  (`t9_35`); E3 certificate cache remains an optional extension to fold into
  existing components only if no new schema drift arises or with a
  pre-registered cache-consistency gate.
- **C6 branching pipelines** is sealed (`t9_33`); future work may extend branch
  predicates only with replay-verifiable receipt semantics and frozen corpus
  coverage.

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
organforge capability train|mount|route|execute|serve|pipeline|revert|verify|list --manifest <json>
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
python tools/make_t10_reports.py
```

`tools/verify_todo10.py` must gain one `EXPECTED_VERDICTS` row per new probe
and must keep verifying all manifests and the TODO9 gate. New probe artifacts
use sequential IDs `t9_19` onward (`t9_14`–`t9_18` are sealed); never reuse a
sealed ID. Current sealed probe set ends at `t9_35`.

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
**Shipped surface:** `grounding/cpr.py`, `grounding/dual_core.py`,
`grounding/declarative_core.py` (safe JSON DSL + `unit_convert`, `date_arith`, `json_query`, `regex_extract`, `py_ast_eval`, `cidr_arith`, `sql_query`, `ast_boolean`, `bbh_boolean`, and new `calendar_arith` specs),
`grounding/exact_calendar_core.py`,
`grounding/exact_cores_extra.py`, `grounding/exact_ops_cores.py`,
`capability/control_program.py` (optional authorized pipelines + optional
`declarative_cores`),
`capability/pipeline.py` (`execute_pipeline`, `execute_authorized_pipeline`,
`execute_pipelines_batch`, `validate_pipeline_spec`, branching v2 receipts),
`capability/consensus.py` (`select_unanimous_core`),
`capability/signing.py` (Ed25519 sign/verify with pinned key),
`evidence/merkle.py` (domain-separated tree/proofs),
`evidence/event_log.py` (event Merkle root/proof), `evidence/receipts.py`
(Merkle anchors/proofs + read-only legacy verify), `evidence/verify.py`
(standalone + pipeline + event/receipt Merkle),
`runtime/service.py` (`serve_certified` signature policy + consensus metadata),
`cli/capability.py` (`serve`, `pipeline`, `plan`, `sign`,
`execute --derivation`, signature flags), `tools/t10_common.py`,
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
`tests/unit/grounding/test_declarative_core.py`, and 4 branching-pipeline tests
in `tests/unit/capability/test_branching_pipelines.py`.
---
## 8. Definition of done and next-session entry point
**W13 (v10.18) is done:** R4i/C4 is sealed as
`t9_35_declarative_calendar_core`, reported in `make_t10_reports.py`, added to
`verify_todo10.py`, and covered by regression tests (including frozen receipt
offline verification); the §5 integrity gate PASS (280 artifacts, 685 tests, 20
control-program manifests) and no sealed verdict changed. Waves 0–13 are
complete; README was updated in the same commit for the new `calendar_arith`
core and its boundaries.
**Next session:** follow the prioritized critical path in **§10**. Do not start a
new track without first writing its pre-registered gate/kill/budget/artifact ID
and expected-verdict row. The critical path order is: runtime declarative
execution + dual enforcement (W14) → certified tool-service interface + 13-core
routing including `calendar_arith` (W15) → certificate cache (W16) →
verifier-first reasoning integration + trace aggregation (W17) → DSL iteration,
remaining prompt-computable cores, and model-assisted admission (W18) → external
anchoring + key lifecycle (W19) → branching v3/DAG + authoring (W20) → certified
action boundary + memory provenance (W21). Continuous grammar/resource fuzzing
runs across every wave. Existing off-path ideas (more static declarative specs
that are never executed, more static malicious-case lists without fuzzing,
cosmetic dashboards/adapters) are explicitly deprioritized until the critical
path makes them safe and useful.
For any future revision: pre-register gate/kill/budget/artifact ID/verdict row,
run canonical §5 commands once, and update this plan + README in the same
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
Wave 13 new declarative `calendar_arith` core (selector S), CLI examples,
sealed-evidence links, and honest boundaries; the prior TODO9 section is
retained as a prior capability layer.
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
3. **Before any external release/public demo:** perform a full README refresh
   for public positioning: full scope, purpose, potential, architecture,
   quickstart, sealed-evidence table, metrics, and limitations.
4. **Same-commit rule for user-facing changes:** any wave that changes shipped
   CLI surface, core breadth, or external claims updates README.md in the same
   commit as the sealed evidence; the plan remains the single source of truth.
**README acceptance criteria:** every capability claim cites a sealed artifact
or §7 row; purpose/scope/potential are stated in plain language; honest
boundaries remain explicit (P1 HOLD, coverage and false fires are economic
metrics, no fabricated energy numbers, no host weight mutation, no arbitrary
code execution, gated research tracks disabled); no unsupported claims; README
stays consistent with TODO10 and the integrity gate.

---

## 10. Whole-system architecture and prioritized research portfolio (post-v10.18)

**Why this section exists.** Waves 0–13 proved sound answer certification,
offline receipts, trust primitives, declarative core expression, new-core
admission, and branching pipelines. The next bottleneck is not another isolated
core or one-off spec: it is turning the proven pieces into one operable,
programmable, routable, cacheable, and externally trustworthy system, then using
that system to unlock guarded action. This section sets the architecture and
investment order; it claims no new sealed metrics.

### 10.1 Target layered architecture

```
Interfaces      CLI | SDK | dashboard | WorkbenchService HTTP | tool protocol adapter
Reasoner loop   LLM/planner/agent ↔ certified tool service (solve/verify/act) ↔ memory
Routing         selector socket(s) | selector registry | consensus/unanimity | abstention
Program plane   ControlProgramManifest v10.x
                core_refs + selector_tokens + execution_modes + declarative_cores
                + authorized_pipelines (linear/branch/DAG) + policy + key/trust roots
Execution       CoreRuntime adapter: incumbent | declarative | dual-enforced
                pipeline engine (linear > branch > DAG/merge/retry) + batch
                verified-result certificate cache (E3)
Evidence        certify_core / dual_core / derived receipts
                receipts v1/v2 (+ optional execution_path/spec_sha/dual_check)
                Merkle roots + proofs | Ed25519 signing | external anchoring/gossip
                frozen golden corpora | offline standalone verifier | integrity gate
Safety/govern    bounded DSL + resource limits + sandboxed actions + fuzzing
                key rotation/revocation | schema versioning | prereg/verdict ledger
```

**Core architectural rule:** the manifest is the single source of program
identity. Every execution surface (single core, pipeline, service, CLI, cache,
action authorization) resolves through the same manifest → runtime → evidence
path. No probe-specific side path is allowed to become a second certifier.

### 10.2 Missing interfaces to build (in dependency order)

1. **`CoreRuntime` declarative execution contract.** Resolve per-core execution
   mode from manifest (`incumbent`, `declarative`, `dual`), execute the bound
   declarative spec through `execute_declarative_core`, and in `dual` mode require
   both incumbent and declarative agreement before certification. Extend
   receipts optionally with `execution_path`, `spec_sha256`, and `dual_check`
   while keeping legacy receipts valid. Expose the same path through
   `certify_core`, `serve_certified`, `execute_authorized_pipeline`, and CLI.
2. **Selector lifecycle contract.** A core is not end-to-end shippable until a
   trained socket/selector selects it with zero wrong certified answers and
   published coverage/false-fire metrics; adding token `S` requires a fresh
   selector probe, paraphrase/noise robustness, and multi-host agreement check.
3. **Verified-result cache contract (E3).** Key = hash of program digest, core
   spec digest, optional declarative spec digest, prompt, derivation, expected
   answer, and execution mode. Cache only certified artifacts, verify cache
   integrity on load, invalidate on manifest/key/spec change, and preserve
   offline self-contained receipt verification without requiring the cache.
4. **Transparency anchoring/key-lifecycle contract (external Merkle).** Separate
   `AnchorBackend` and gossip/witness interfaces; receipts remain offline
   verifiable with embedded proofs, while optional anchoring returns external
   inclusion evidence. Add signing-key rotation/revocation without rewriting old
   receipts (`key_id` + trust-root snapshot).
5. **Pipeline v3 contract.** Keep v1 linear and v2 branching receipts immutable;
   add strictly replay-verifiable predicates (comparison/range/regex/field
   transforms), DAG fan-out/merge semantics, bounded retries, and CLI authoring.
6. **Certified-action contract (frontier).** A certified receipt becomes a
   policy-scoped capability token for a guarded tool/sandbox action; cache and
   receipts remain attached, side effects are idempotent/bounded, and
   verification never requires trusting model output as authority.

### 10.3 Prioritized critical path

Priority score = user/ecosystem unlock × soundness leverage ÷ implementation
risk and dependency depth. GPU is used only where selector training requires it;
everything else stays CPU-first.

| Order | Wave | Investment | Why now / critical-path role | Dependencies | Pre-registered gate & kill rule | Budget |
|---|---|---|---|---|---|---|
| 1 | **W14 (P0)** | Runtime declarative execution + dual enforcement | Converts 10 validated DSL specs from shadow proofs into an actual programmable backend; unlocks future cores without new Python solvers; closes a correctness gap (specs currently validated but not executed by `certify_core`/service/CLI) | existing manifest/spec digests | 0 mismatches between runtime modes across systematic/generated/malformed prompts for all declarative specs; dual disagreement => abstain; legacy receipts/manifests unchanged; CLI/serve/pipeline parity; 0 malicious-spec escapes; kill on any semantic mismatch, silent fallback, or changed digest | CPU-only, <3 min |
| 2 | **W15 (P0)** | Certified tool-service interface + 13-core selector/routing for `calendar_arith` (token S) | Turns the runtime into an actual component of a reasoning system: manifest → capability cards/tool schemas, typed `solve`/`verify`/`describe` calls, abstain/fallback envelope, one-document integration loop, and trained routing for token S; proves the registry generalization | W14 manifest modes; existing socket trainer | 0 wrong certified, 0 selector false fires on published sets; coverage reported economically; `calendar_arith` routed/served; tool schema round-trips; planner integration harness improves downstream task success with zero wrong certified; existing 12-core manifests unchanged; kill on any wrong certified answer, selector-map tamper, or untyped/silent failure | ≤10 min GPU total per probe + CPU integration |
| 3 | **W16 (P1)** | E3 certificate cache | Direct serving-scale and cost win once all execution paths share one certification boundary; cache must understand spec/manifest/key identity and expose hit/miss/stale telemetry to the reasoner | W14/W15 | 100% cache hits equal non-cached certified receipt output; tampered/stale/wrong-key entries rejected; invalidation on manifest/spec change; no wrong certification; offline verify unaffected; kill on any stale/tampered reuse | CPU-only, <3 min |
| 4 | **W17 (P0/P1)** | Verifier-first reasoning integration + reasoning-trace aggregation | Makes OrganForge useful beyond delegation: a reasoner proposes candidate derivations/answers, certified verifiers accept/reject/abstain with exact reasons, repair loops use failures, and trace receipts aggregate into a proof-carrying response; treats `gsm8k_arith` as a gold-rationale verifier contract | W14/W15 runtime + envelope | Candidate accept/reject matches sealed oracle for all verification-capable cores; wrong acceptance = 0 over adversarial/mutated traces; abstain reasons deterministic; aggregated trace proof verifies offline; integration harness reduces downstream errors/repair cost; kill on any wrong acceptance or unverifiable trace | CPU-first, <5 min |
| 5 | **W18 (P1)** | DSL iteration/reductions + remaining prompt-computable cores (`z4_kv_arith`, `z8_ledger`) + model-assisted core admission | Finishes declarative prompt-core coverage, gives bounded control flow, and turns LLM-generated spec proposals into safe candidates through automatic fuzz/differential-oracle/dual-path gates bounded by explicit resource limits | W14 runtime; W16 cache keys; T5-2 fuzzing | 0 solver/dual/certifier mismatches; bounded loop termination/resource proofs; malicious/fuzzed specs rejected; golden corpus extended; proposed specs cannot self-admit; kill on any unbounded execution, semantic mismatch, or changed digest | CPU-only, <5 min |
| 6 | **W19 (P1)** | External Merkle anchoring/gossip + key rotation/revocation | Trust portability beyond one DB/host and multi-party accountability; receipt/trace roots can be anchored/witnessed while offline verification stays authoritative | W14 receipt fields; W17 trace aggregation; existing Merkle/signing | Offline verification works with no DB/network; fork/equivocation/rollback/wrong-key/expired-key cases rejected; rotated keys verify old receipts; kill on any unverifiable anchored receipt or offline regression | CPU-only simulated network, <5 min |
| 7 | **W20 (P2)** | Branching v3: richer predicates, DAG fan-out/merge, bounded retry, CLI/API authoring | Turns pipelines into reusable deterministic reasoning subroutines; preserves v1/v2 compatibility | W14, W16, W18 | 0 wrong certified/route mismatches; every decision replayable offline; legacy v1/v2 receipts unchanged; tampered DAG/receipt rejected; kill on non-replayable decision or legacy breakage | CPU-only, <3 min |
| 8 | **W21 (P1/P2 frontier)** | Certified action boundary + memory provenance: guarded tool use / sandboxed side effects / certified facts | Highest product leverage once verification, cache, trace aggregation, and trust anchoring exist: certified receipts scope bounded actions and memory entries, with revocation/expiry and idempotency | W14–W20, existing sandbox/tools | 0 unauthorized actions; exact-once/idempotency on retry; revocation/expiry enforced; receipts bind action scope/inputs/memory provenance; adversarial replay/action-swap rejected; kill on any side effect or trusted memory entry without a verified bound receipt | CPU + sandbox, <5 min |
| cross-cutting | **T5-2 (ongoing)** | DSL grammar/resource fuzzing, process timeout/memory limits, adversarial interpreter tests | Hardens every new primitive; catches spec bypasses systematically rather than curated cases | runs alongside W14+ | bounded runtime/memory; no forbidden calls/imports; any escape stops release; fuzz corpus grows with each primitive | CPU-only per wave |

### 10.4 Investment allocation (research portfolio)

- **~35% Runtime unification + certified tool-service/routing (W14–W15):**
  highest leverage; without it new cores/specs are proof artifacts, not a usable
  component of a reasoning system.
- **~20% Verifier-first reasoning integration (W17):** turns the service from a
  solver into a verifier/repair/aggregation subsystem inside a reasoner loop.
- **~15% Performance/correctness infrastructure (W16, T5-2 fuzzing):** converts
  correctness into cost/SLA advantage and protects the base.
- **~15% Expressiveness + self-extension + pipelines (W18, W20):** expands the
  space of certifiable programs after runtime/cache/verifier contracts are stable.
- **~5% Trust portability (W19):** external anchoring/key lifecycle; important
  for multi-party deployment but lower immediate leverage than execution.
- **~10% Frontier certified actions + memory provenance (W21):** high upside, but
  only after the certified execution/evidence/verifier spine is end-to-end.

**Explicitly deprioritize until critical-path dependencies are met:** more static
one-off declarative specs that do not change runtime execution; more curated
malicious-spec counts without grammar fuzzing; cosmetic dashboard/adapter work;
broad model-backend implementation; bundle full-model replay (currently skipped
in pure-stdlib verifier). These become useful after W14–W16, not before.

### 10.5 Architectural invariants for every future wave

1. **One certifier path:** `certify_core` + manifest-bound runtime; never fork
   verification per probe or CLI command.
2. **One manifest identity:** program digest must commit to execution modes,
   declarative spec hashes, selector mapping, pipeline authorization, and trust
   roots; receipts must bind to that identity.
3. **Offline-first evidence:** receipts, proofs, and cache-free verification must
   remain self-contained; network anchoring/cache are optional accelerators.
4. **Dual-path enforcement:** declared declarative specs are either dual-checked
   against the incumbent or explicitly labeled declarative-only with abstention
   on disagreement/error.
5. **Bounded computation:** every DSL primitive, loop, pipeline retry, cache
   key, and action policy has explicit limits and failure reasons.
6. **Same-commit evidence/plan/README rule:** every future wave lands code,
   sealed evidence, plan update, integrity gate, and user-facing README claims in
   one commit; no unsealed claim.

### 10.6 Next-session entry point

Start **W14** with a pre-registered gate in §4 before implementation. W14 must
first prove runtime declarative execution in `dual` mode for all current
declarative cores while preserving every sealed manifest/receipt. Only after W14
passes should W15 expose the certified tool-service contract and train/serve
token `S`, followed by W16 cache and W17 verifier-first reasoning integration.
W18/W19 may run in parallel only if both respect the same manifest/evidence
contracts; W20/W21 remain gated behind those foundations.

### 10.7 Being useful as a component of a general reasoning system

OrganForge does not need to be the reasoner. Its job is to be the **certified
coprocessor and action/trust substrate** that a reasoner calls when precision,
provability, cost, or safety matters. The integration design must therefore be
explicit from W15 onward:

1. **Reasoner-facing tool contract, not a research API.**
   - `describe_capabilities(manifest)` → machine-readable capability cards
     (schemas, example prompts, limits, coverage/abstention statistics, digests,
     version, cost class) reusable as OpenAI/MCP-style tool definitions.
   - `solve(capability/prompt)` = `{status: certified|abstain|error, answer,
     derivation, receipt, spec/program digests, cost}`.
   - `verify(candidate)` = accept/reject/abstain with exact reason and optional
     repair hints; suitable for checking model-generated intermediate work.
   - `execute_plan` (linear/branch/DAG) and later `act` (policy-scoped action
     tied to a verified receipt).
   - `replay/receipt` endpoint so a reasoner or auditor can attach proofs to its
     answer or memory write.
2. **Three concrete modes inside a reasoning loop.**
   - **Delegate:** model decomposes a problem and calls a certified core for a
     formalizable subtask (calculation, parse, query, calendar, unit conversion).
   - **Verify/repair:** model proposes a derivation/answer; OrganForge certifies
     the exact parts, returns structured failure reasons, and the reasoner
     repairs or falls back.
   - **Guard/act:** verified receipts gate bounded tool or memory operations so
     side effects and trusted facts are proof-carrying, never model-asserted.
3. **Memory and trace provenance.**
   Memory entries can carry `{content, status: proposed|certified, receipt,
   program_digest, expiry/revocation}`. A reasoning trace aggregates receipts
   into a Merkle root so the final answer or action can present a compact,
   independently checkable proof bundle.
4. **Self-extension loop with verifier authority.**
   The reasoner may propose new DSL specs/core decompositions, but admission
   requires automatic differential testing against an independent oracle,
   fuzzing within resource limits, dual-path agreement, digest binding, and the
   sealed gate. The model proposes; the verifier admits.
5. **Integration metrics are the real scoreboard.**
   Alongside zero wrong certified answers and receipt integrity, measure
   downstream agent task success with/without the certified service, certified
   delegation rate, verifier interception/repair rate, abstention precision,
   proof-carrying answer rate, latency/cost saved, and stale/revoked memory or
   action rejects. Coverage on synthetic curricula is only a proxy; usefulness
   inside a reasoning loop is the research outcome.
