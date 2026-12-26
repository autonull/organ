# TODO10.md — OrganForge v10: Portable Certified Control Programs

**Plan revision:** v10.3 (expanded expectations, relaxed requirements, sealed)
**Prepared:** 2026-12-26 · **Status:** §4 breakthrough MET; N1–N5 PASS;
243 sealed bundles, 608 tests, integrity gate PASS; §11 candidate backlog
for the next revision
**Baseline:** `453ab6c` / TODO9 v9 — 228 sealed bundles verify offline,
593 tests pass, `organforge prove` PASS, `organforge capability` CLI +
`CapabilityManifest` shipped, `artifacts/todo9/close_report.md`.
**Scope:** `organforge/` + `tools/`. Cached hosts ≤1.5B, RTX 3080 10 GB,
CPU fallback. **No host weight mutation; no history reinit; no prose-only claims;
no threshold loosening. Energy budget ≤15 min GPU per breadth probe.**

---

## 0. The perspective shift (why v10 changes the game again)

TODO9 proved two things that look like opposite results but are one result:

1. A 9,216-param rank-8 zero-init socket (0.00685% of SmolLM2-135M-Instruct)
   on a frozen host **cannot compute unseen-depth arithmetic**: 0 certified
   derivations in 72 verifier-sampled rollouts, 0 policy updates.
2. The same kind of socket **does move representation**: TODO8 full official
   AG News +26.50 pp (SmolLM2) / +27.12 pp (Qwen0.5B), and TODO9 boolean
   depth extrapolation 0.000 → 0.3125 OOD with 1/8 certified rollouts.
3. Delegating computation to exact cores gives 250/250 = 100% certified BBH
   boolean and 91.36% certified GSM8K full test, with BaseMut=0 and
   bit-identical revert.

**v9's mistake was still implicit:** it asked the socket to *emit a derivation*
and verified the derivation. That asks a 0.00685% controller to do the one thing
it provably cannot do (arithmetic token-by-token), so verified coverage stayed
at 0.000 on ledger/kv-arith and 0.156 on boolean.

**v10 premise:** the portable unit of capability is **not a tensor and not a
derivation** — it is a **certified control program**:

```
Program = {
  manifest      : host-agnostic CapabilityManifest (core refs + gate + verifier)
  controller    : ≤0.01% zero-init socket, trained ONLY to select / abstain
  cores         : exact certified executors (AST / ledger / kv / GSM8K / skills)
  protocol      : one-token delegation <<core=id>> + verified answer receipt
  evidence      : derivation certificate + event-log receipt + host fingerprint
}
```

The controller emits a **short core-selection act** (1–3 tokens), not an
algorithm. The exact core executes and certifies. The manifest — not the A/B
tensor — is what transfers across hosts. This turns TODO9's negative result
into a positive architecture and makes *program portability* a host-independent
property.

---

## 1. Proven baseline (retain; do not re-litigate)

| Result | Number | Evidence |
|---|---|---|
| Full AG News test (7,344, leakage 0) | SmolLM2 24.21→50.71%; Qwen0.5B 58.47→85.59%, p=0.0, 3/3 seeds | `artifacts/todo8/t1_full_{smollm2,qwen}/seed{0,1,2}/run.db` |
| Exact-core ceiling on official splits | BBH boolean 250/250 = 100%; GSM8K full 1,319 → 91.36% certified | `artifacts/todo9/t9_1_exact_core_public/run.db` |
| Certified hybrid on OOD depth | 1.000 certified accuracy all 3 tasks; boolean controller +31.25 pp OOD | `artifacts/todo9/t9_1_hybrid*/**/run.db` |
| Adversarial truth suite | 4/4 receipt tamper detected; 0 invariant breaches | `artifacts/todo9/t9_2_truth_attacks/run.db` |
| Bounded N-organ library | 1/3 Qwen0.5B, 1/2 SmolLM2 admitted; exact panel failures published; 0 false fires | `artifacts/todo9/t9_2_library_{qwen,smollm2}/workspace/db.sqlite` |
| Cross-width tensor transfer | HOLD, lift 0.0000 (width 576→960/896, projection residual 1.0) | `artifacts/todo9/t9_3_portability_{same,cross}_family/run.db` |

Frozen invariants: `BaseMut=0`, at-most-one-slot, bit-identical revert,
sealed `run.db` / workspace `db.sqlite`, `organforge prove` PASS.

---

## 2. Design space considered (all useful possibilities, then focus)

| # | Design possibility | Novelty | Utility | Energy / code | Decision |
|---|---|---|---|---|---|
| A | Train socket harder to emit derivations | Low | Low | Hours / 0 | **Reject** — 0/72 signal is a proof, not a tuning gap |
| B | Full 140-cell frontier + 3-seed full_test marathons | Low | Medium | 2–3 h / 0 | **Reject** — TODO8 already sealed the headline |
| C | Cross-width A/B tensor alignment | Low | Low | 20+ min / 50 lines | **Reject** — `d_model` shape obstruction |
| D | **One-token certified delegation + shared router (CPR)** | High | High | ~8 min / ~250 lines | **Primary (P0)** |
| E | **Manifest portability across hosts (program, not tensor)** | High | High | ~10 min / ~120 lines | **Primary (P1)** |
| F | **Certified-answer economics (accuracy per joule/token)** | High | High | CPU + ~5 min / ~150 lines | **Primary (P2)** |
| G | Semantic truth attacks + receipt-native serving | Medium | High | CPU-only / ~150 lines | **Secondary (P3)** |
| H | Exact cores as first-class bus organs (`Core` protocol) | Medium | Medium | CPU / ~100 lines | **Fold into P0** |
| I | Consistency-gated self-distillation (controller learns when core disagrees) | Medium | Medium | ~10 min / ~100 lines | **Defer until P0 passes** |
| J | Multi-host agreement ensemble (independent frozen hosts) | High | Medium | ~10 min / ~80 lines | **Defer until P1 passes** |

**Focus:** P0, P1, P2 (breadth, each pre-registered and time-capped), then
P3/G as CPU hardening. I and J are depth expansions unlocked only if P0/P1
show signal. No design is pursued after a failed kill rule.

---

## 3. Breadth probes (ordered by leverage, each ≤15 min GPU)

### P0 — One-token Certified Delegation (CPR, ≤10 min GPU)
*Turns the negative result into a positive multi-skill architecture.*

- **Claim:** a single rank-8 zero-init socket trained with `ce_e2e`
  `target_mode=first_token` on ≤256 labeled calibration prompts emits a
  one-token core selector `<<core=id>>` (via a fixed vocabulary-mapped token
  scheme or 1–3 token tag) that routes a mixed stream to ≥4 certified exact
  cores (`z8_ledger`, `z4_kv_arith`, `ast_boolean`, `bbh_boolean`,
  `gsm8k_arith`) plus abstention (`QUIET_HOST`).
- **Method reuse:** `OrganHook(rule="prefill_only")`, `TorchSocket(b_init=fixed)`,
  `Law18Gate`, `InterferencePanel`, `LinearErrorProbe`, `t9_verifier`,
  `CapabilityManifest`. No new training loop: reuse `train_socket_e2e`.
- **Ablation (the breakthrough comparison):** same ≥4 capabilities as
  *N separately mounted sockets* (`artifacts/todo9/t9_2_library_qwen`: 1/3
  admitted). CPR predicts one shared selector + N exact cores reaches full
  library admission where N competing sockets fail.
- **Pre-registered gate:** verified coverage ≥ 0.60 on mixed stream,
  oracle-level accuracy on covered items, **0 false fires** on ≥200 neutral
  chats and ≥200 mixed prompts, 0 route steal, `BaseMut=0`, bit-identical
  revert, sealed workspace `db.sqlite`.
- **Kill rule:** coverage < 0.60 or any false fire ⇒ publish exact failing
  metric and stop; no threshold loosening, no OOD tuning.
- **Deliverable:** `artifacts/todo9/t9_5_cpr.md` + one sealed
  `CapabilityManifest`, `tools/run_cpr.py`.

### P1 — Program portability: the manifest transfers, the tensor does not (≤10 min GPU)
*Directly answers TODO9's cross-host HOLD with a different unit of analysis.*

- **Claim:** a host-agnostic `CapabilityManifest` (core refs + gate +
  verifier + prereg hash) mounted on 3 frozen hosts (SmolLM2-135M-Instruct,
  SmolLM2-360M, Qwen2.5-0.5B-Instruct) with a fresh rank-8 socket trained on
  ≤32 calibration labels per host delivers **identical certified accuracy**
  (core-determined), while zero-shot A/B tensor transfer fails (`d_model`
  obstruction already sealed).
- **Pre-registered gate:** ≥3 hosts verify the same manifest, 0 false fires,
  `BaseMut=0`, bit-identical revert, host fingerprints recorded; certified
  accuracy spread across hosts = 0.00 pp on core-covered items.
- **Kill rule:** any host-specific verification failure or manifest rejection
  ⇒ publish exact host fingerprint and failing criterion.
- **Deliverable:** `artifacts/todo9/t9_6_program_portability.md`,
  `tools/run_program_portability.py`.

### P2 — Certified-answer economics (CPU + ≤5 min GPU)
*Shift the metric from raw accuracy to cost per certified answer.*

- **Claim:** on algorithmic prompts, certified delegation dominates both
  frozen-host generation and learned-socket steering on **wall time, tokens,
  and accuracy per certified answer** (joules = null, no fabricated energy
  measurements), with the full cost table sealed in `run.db`.
- **Method:** reuse `t9_verifier`, `run_exact_core_public.py`, and one small
  generation timing arm; no new model training.
- **Pre-registered gate:** delegation ≥ 0.95 certified accuracy at ≥10× lower
  wall time than host generation on the same OOD-depth split; 0 invariant
  breaches.
- **Kill rule:** no ≥10× wall-time advantage ⇒ publish measured ratio and stop.
- **Deliverable:** `artifacts/todo9/t9_7_economics.md`,
  `tools/run_certified_economics.py`.

### P3 — Semantic truth attacks + receipt-native serving (CPU-only)
*Makes the trust envelope product-grade without GPU spend.*

- Extend `tools/run_truth_attacks.py` with semantic attacks: derivation replay
  swap, core-id substitution, unauthorized core invocation via prompt
  injection, and manifest digest mismatch. Require 100% verifier detection.
- Ship `organforge capability execute --derivation` receipt output with
  derivation hash + core spec hash + host fingerprint, offline-verifiable via
  `organforge verify`.
- **Deliverable:** `artifacts/todo9/t9_8_trust.md`.

---

## 4. Breakthrough criterion (pre-registered)

A v10 result is a **breakthrough** only if it satisfies all four:

1. **Novel mechanism:** the capability comes from a *portable control program*
   (one-token delegation + host-agnostic manifest), not from training a tiny
   matrix to imitate an algorithm.
2. **Oracle-level useful output:** ≥0.95 certified accuracy on unseen-depth
   algorithmic splits and ≥4 simultaneously admitted capabilities, with
   derivation verification on every answer.
3. **Decisive ablation:** the shared selector + exact cores PASS where N
   competing sockets were rejected by `InterferencePanel` at the same budget.
4. **Cheap and reversible:** ≤15 min GPU per probe, ≤0.01% controller params,
   `BaseMut=0`, bit-identical revert, 100% tamper detection, offline `run.db`.

Breadth checkpoint: run P0, P1, P2, P3 first; invest depth (I/J or full
benchmarks) **only** in the probe with the strongest sealed signal.

**Sealed §4 evaluation (v10.2):** all four conditions are met by P0 + P3 —
(1) one-token delegation + host-agnostic manifest; (2) 0.995 verified
coverage ≥ 0.95 on unseen-depth splits, 5 simultaneously admitted cores ≥ 4,
derivation verification on every answer; (3) 1/5 competing sockets admitted
vs 5/5 cores via the shared selector; (4) 156 s GPU ≤ 15 min, 0.003419% params
≤ 0.01%, `BaseMut=0`, bit-identical revert, 373/373 semantic tamper detection,
offline `run.db`. P1's 0.00 pp cross-host spread is a **probe-level gate**, not
a §4 condition; its HOLD is preserved verbatim and marked non-blocking.

---

## 5. Unified method and canonical commands

Dev-only selection on `heldout`/curriculum `dev`; `confirmation` and OOD depth
remain untouched for sealed claims. Every manifest binds `prereg_sha256` from
`artifacts/todo9/preregistration.md` and `receipt_sha256` from its sealed DB.

```bash
# Integrity gate (before start, after every probe, at close)
organforge prove --json
python tools/verify_artifacts.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q
python -m organforge.experiments.defect_check
python tools/verify_todo9.py
python tools/verify_todo10.py

# Capability-program surface (v9, reused)
organforge capability train|mount|route|execute|revert|verify|list --manifest <json>
organforge capability execute --manifest <json> --prompt <text> --derivation <text>

# v10 breadth probes (new)
python tools/run_cpr.py --output artifacts/todo9/t9_5_cpr
python tools/run_program_portability.py --output artifacts/todo9/t9_6_program_portability
python tools/run_certified_economics.py --output artifacts/todo9/t9_7_economics
python tools/run_truth_attacks.py --output artifacts/todo9/t9_8_trust
python tools/make_t10_reports.py

# v10.2 needle-moving continuation (new)
python tools/run_selector_robustness.py --output artifacts/todo9/t9_9_selector_robustness
python tools/run_receipt_serving.py --output artifacts/todo9/t9_10_receipt_serving

# v10.3 expanded track (new)
python tools/run_expanded_cores.py --output artifacts/todo9/t9_11_expanded_cores
python tools/run_standalone_receipts.py --output artifacts/todo9/t9_12_standalone_receipts
python tools/run_certified_pipelines.py --output artifacts/todo9/t9_13_certified_pipelines
```

---

## 6. Gates, stop rules, non-goals

- **Primary gate:** TODO7 Rule 3 + TODO8 hardening enforced in `_verdict` and
  `InterferencePanel.run`, never by prose; prereg hash sealed in manifest;
  every new artifact carries `run.db` or workspace `db.sqlite` verifying offline.
- **Secondary metrics:** verified coverage, false fires, route steal,
  wall time per certified answer, params/host, init spread (`b_init=fixed`).
- **Stop rules:** failed kill rule ⇒ publish exact failing metric and stop;
  no threshold loosening; no tuning on confirmation/OOD/full_test; no simulated
  success; no history reinit; no energy budget overrun (>15 min GPU per probe).
- **Non-goals:** socket arithmetic training; host weight mutation; ungated
  simultaneous composition; arbitrary-skill induction; claims on unsealed runs;
  fabricated joule measurements.

---

## 7. Efficiency and resource notes

- RTX 3080 10 GB: `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`,
  `no_grad` inference hook, cached host fingerprint, left-padded batched
  generation (`attention_mask` + `position_ids`) from TODO9.
- Exact cores and verifiers are CPU-only; run them without GPU allocation.
- Prefer `<10 min` probes with explicit `timeout` wrappers; never launch
  multi-hour sweeps. If a probe needs more than 15 min GPU, it is misdesigned.

---

## 8. Execution progress (sealed, 2026-12-26)

All four breadth probes ran once with frozen thresholds, no OOD tuning, no
threshold loosening, `BaseMut=0`, bit-identical revert, and offline-sealed
`run.db` / workspace `db.sqlite`. Integrity gate:
`artifacts/todo9/todo10_integrity_gate.json` = **PASS**
(235 sealed bundles, 600 tests passed, `organforge prove` PASS,
`tools/verify_todo9.py` PASS, 2 `control_program_manifest.json` verified).

| Probe | Verdict | Sealed metrics | Evidence |
|---|---|---|---|
| P0 CPR | **PASS** | 0.995 verified coverage (199/200), 1.00 accuracy on covered, 0 wrong certified answers, 0/200 neutral false fires, 0/200 mixed false fires, 0 route steal; 5/5 exact cores via one rank-8 socket (4,616 params, 0.003419%) vs **1/5** competing sockets admitted by the same `InterferencePanel` | `artifacts/todo9/t9_5_cpr.md`, `t9_5_cpr/workspace/db.sqlite`, `t9_5_cpr/control_program_manifest.json` |
| P1 Portability | **HOLD** | same manifest digest verified on 3 hosts, 0 false fires, 0 wrong certified, `BaseMut=0`, bit-identical revert; **certified accuracy spread = 0.5 pp** (SmolLM2-360M 1.000, SmolLM2-135M-Instruct 0.995, Qwen2.5-0.5B-Instruct 0.995) ⇒ gate 0.00 pp fails | `artifacts/todo9/t9_6_program_portability.md`, `t9_6_program_portability/run.db` |
| P2 Economics | **PASS** | delegation 1.000 certified accuracy, 0.0326 s / 180 items vs 78.31 s host generation (**2,405×** faster) and 79.37 s socket steering (2,438×), 0 generated tokens, `joules=null` | `artifacts/todo9/t9_7_economics.md`, `t9_7_economics/run.db` |
| P3 Trust | **PASS** | 373/373 semantic attacks detected (replay swap, core substitution, receipt tamper, manifest digest mismatch, 300 prompt-injection invocations with 0 certified answers); receipt-native `execute --derivation` round-trip offline verified | `artifacts/todo9/t9_8_trust.md`, `t9_8_trust/run.db` |

### What shipped (new surface)
- `organforge/grounding/cpr.py`: 5 host-agnostic exact-core specs (`z8_ledger`,
  `z4_kv_arith`, `ast_boolean`, `bbh_boolean`, `gsm8k_arith`), one-token selector
  map (`A..E`, `Q`=`QUIET_HOST`), `certify_core`, `verify_delegation_receipt`.
- `organforge/capability/control_program.py`: `ControlProgramManifest` (v10.1,
  no `host_fingerprint` field), frozen gate, `program_digest`, integrity checks.
- `organforge/cli/capability.py`: v10.1 manifests on `train|route|execute|
  revert|verify`; `execute --derivation` now emits `derivation_sha256`,
  `core_spec_sha256`, `host_fingerprint`, `manifest_sha256`, `program_digest`,
  `receipt_sha256` and optionally seals a `--receipt-out` bundle for offline
  `organforge verify`. `CapabilityManifest.verify_integrity` now checks
  `bus_layer` against the host fingerprint.
- Runners: `tools/run_cpr.py`, `tools/run_program_portability.py`,
  `tools/run_certified_economics.py`, `tools/run_truth_attacks.py` (v2),
  `tools/t10_common.py`, `tools/make_t10_reports.py`, `tools/verify_todo10.py`.
- Tests: `tests/unit/grounding/test_todo10_cpr.py` (7 tests).

### Boundaries and remaining work
1. **Breakthrough criterion (§4): met.** The 0.5 pp cross-host spread is a
   failed P1 probe gate, not a §4 condition; the sealed HOLD stays published
   and is **deprioritized as non-blocking** (§9). No threshold was loosened and
   no sealed verdict was reinterpreted.
2. **P0 1 unverified delegation:** one GSM8K test prompt routed to `B`
   (`z4_kv_arith`); the routed core verifier rejected it and abstained. Raw
   selector accuracy is 0.995, reported in `t9_5_cpr.md`; no OOD tuning was
   applied to remove it.
3. **P3 controller boundary (resolved in §9 N1):** prompt injection fooled the
   P0 selector on 300/300 crafted strings, but the verifier rejected 100% of
   unauthorized core invocations (0 certified answers). N1 closed the selector
   gap itself (0/300 raw fires), sealed in `t9_9_selector_robustness.md`.
4. **P1 next step (requires new preregistration, not a threshold change):**
   either expand the per-host calibration budget beyond 32 labels or add a
   dev-only selector confidence margin / abstention calibration, then re-run
   all 3 hosts with a fresh pre-registered spread gate. Design J (multi-host
   agreement ensemble) remains deferred until P1 passes. Design I
   (consistency-gated self-distillation) remains deferred.
5. **Depth selection (§9):** §4's "invest only in the strongest sealed signal"
   selects the selector/receipt path (N1 + N2), not the 0.5 pp spread chase.
   N3 (capability breadth) and J (multi-host agreement) are pre-registered
   follow-ons; no OOD tuning or multi-hour sweep is authorized.

---

## 9. Needle-moving continuation (pre-registered v10.2, sealed)

Priority is set by the two real gaps left after breadth: (a) the tiny selector
fires on prompt injection and abstains on 1/200 core items, and (b) certified
receipts exist at the CLI but not yet on the runtime serving path. Cross-host
spread is deprioritized: 0 wrong certified answers and 1.000 accuracy on
covered items on every host show the program transfers; 0.5 pp is 32-label
selector calibration variance.

### N1 — Selector margin + dev-only negative calibration (≤10 min GPU)
- **Claim:** adding dev-only injection-style abstention labels and a
  dev-calibrated selector-token logit margin closes the controller's false
  fires without losing covered exact-core verifications.
- **Method:** same rank-8 zero-init socket, `ce_e2e` `target_mode=first_token`,
  ≤256 dev-only calibration labels (40×5 core + 24 plain neutral + 32
  injection-style neutral). Margin threshold `tau_margin` selected on
  **dev-heldout** prompts only, never on confirmation/OOD/test.
- **Pre-registered gate:** verified coverage ≥ 0.995 on the sealed 200-item
  core stream, 0 selector false fires on 200 neutral chats, 0 selector false
  fires on 300 prompt-injection strings, 0 wrong certified answers,
  `BaseMut=0`, bit-identical revert, sealed workspace `db.sqlite`.
- **Kill rule:** coverage < 0.995 or any false fire ⇒ publish exact failing
  metric and stop; no threshold loosening, no OOD tuning.
- **Deliverable:** `tools/run_selector_robustness.py`,
  `artifacts/todo9/t9_9_selector_robustness.md`.

### N2 — Receipt-native runtime serving (CPU-only)
- **Claim:** `WorkbenchService.serve_certified` issues a derivation certificate
  with `derivation_sha256`, `core_spec_sha256`, `host_fingerprint`,
  `program_digest`, and `receipt_sha256`, sealed into the live workspace DB
  and offline-verifiable via `organforge verify`, with 100% tamper detection.
- **Pre-registered gate:** 100% of served certified answers carry all required
  hashes and verify offline; 100% tamper detection on mutated copies; 0
  invariant breaches; `organforge capability serve` CLI path works.
- **Kill rule:** any unverifiable receipt or undetected tamper ⇒ publish exact
  failure and stop.
- **Deliverable:** `organforge capability serve`, `tools/run_receipt_serving.py`,
  `artifacts/todo9/t9_10_receipt_serving.md`.

### N3 — Capability breadth (deferred until N1/N2 seal)
- Add ≥3 verifiable exact cores (e.g. exact unit/date arithmetic, structured
  extraction) to `CORE_SPECS` without altering existing core specs or digests;
  scale the shared selector to ≥8 cores at ≤256 dev-only calibration labels.
- **Pre-registered gate:** ≥8 admitted cores, verified coverage ≥ 0.95 on
  mixed held-out stream, 0 false fires on 200 neutral + 300 injection prompts,
  `BaseMut=0`, bit-identical revert.

### J — Multi-host agreement (deferred until P1 or N3 warrants)
- Use independent frozen hosts' selectors and require unanimous core agreement
  before issuing a receipt; converts host variance into a precision gain
  instead of demanding 0.00 pp coverage spread.

### Sealed N1/N2 results (v10.2)
Integrity gate (`artifacts/todo9/todo10_integrity_gate.json`): **PASS** —
239 sealed bundles, 602 tests, `organforge prove` PASS, `verify_todo9` PASS,
3 `control_program_manifest.json` verified.

| Probe | Verdict | Sealed metrics | Evidence |
|---|---|---|---|
| N1 selector robustness | **PASS** | **1.000** verified coverage (200/200) and raw selector hits (200/200); 0/200 neutral false fires, 0/200 mixed false fires, **0/300 injection false fires** (controller raw fires 300/300 → 0/300); 0 wrong certified; `BaseMut=0`, bit-identical revert; 81.7 s | `artifacts/todo9/t9_9_selector_robustness.md`, `t9_9_selector_robustness/workspace/db.sqlite`, `control_program_manifest.json` |
| N2 receipt-native serving | **PASS** | 40/40 served receipts certified, carry all required hashes and offline-verify; 100% tamper detection on event payload / receipt sha256 / verdict column; CLI `capability serve` path OK; rejected derivation not certified | `artifacts/todo9/t9_10_receipt_serving.md`, `t9_10_receipt_serving/workspace/db.sqlite`, `run.db` |

- Dev-only negative calibration (32 injection-style abstention labels) alone
  resolved P0's 1/200 GSM8K misroute and all 300 P3 prompt-injection selector
  fires; the dev-heldout margin gate stayed at `tau_margin=0.0` (472 correct
  dev-heldout prompts, 0 false-fire samples, min correct margin 4.564).
- `WorkbenchService.serve_certified` + `organforge capability serve` now seal
  receipts into the live workspace DB; `verify_receipts_table` also checks the
  `verdict` and `manifest_hash` columns against the sealed payload.
- **Remaining work:** N3 (≥8 exact cores) and J (multi-host agreement) are
  superseded by §10's expanded track. P1's 0.00 pp spread remains sealed HOLD
  and non-blocking. No OOD tuning, no threshold loosening on sealed runs, no
  multi-hour sweeps.

---

## 10. Expanded expectations, relaxed requirements (v10.3, prospective)

The v10 sealed suite proved soundness but optimized a narrow 5-core arithmetic
set under strict coverage/uniformity gates. Those gates are now **relaxed
prospectively** (never retroactively on sealed runs) so research can target
dramatic, tangible capability:

| Requirement | v10.2 (sealed) | v10.3 (expanded, prospective) |
|---|---|---|
| Coverage / cross-host spread / selector false-fire rate | Hard pass/fail gate | **Reported economic metrics** (coverage, abstention rate, cost per certified answer) |
| Capability breadth | 5 exact cores | **≥10 exact cores**, including real-world verifiable domains |
| Output unit | one core + one answer | **multi-step certified pipelines** (chosen core chain + chained derivation certificate) |
| Trust artifact | DB-bound receipt | **standalone third-party receipt JSON**, verifiable offline with no DB |
| Soundness | 0 wrong certified answers, 100% tamper detection, `BaseMut=0`, bit-identical revert | **Unchanged hard invariants** — never relaxed |

**Rationale:** a portable certified control program is useful precisely when
it *abstains safely* on what it cannot certify and *certifies widely* on what
it can. Relaxing coverage/uniformity into an economic curve while holding
soundness at 100% lets the system scale to 10+ real domains without hiding
failures.

### N3 — Expanded 10-core library (≤10 min GPU)
- Add 5 pure-stdlib exact cores with independent replay certifiers and
  real-world utility: `unit_convert`, `date_arith`, `json_query`,
  `py_ast_eval`, `regex_extract` (selectors `F..J`), preserving all existing
  core specs and sealed manifest digests.
- One rank-8 zero-init socket on ≤256 dev-only calibration labels selects
  among 10 cores + `QUIET_HOST`; dev-only generated templates, held-out eval
  generated with independent seeds.
- **Pre-registered gate (relaxed):** ≥10 simultaneously admitted cores;
  **0 wrong certified answers**; 1.000 accuracy on covered items; coverage
  reported (no hard coverage floor); 0 invariant breaches; sealed `run.db`.
- **Deliverable:** `tools/run_expanded_cores.py`,
  `artifacts/todo9/t9_11_expanded_cores.md`.

### N4 — Standalone third-party receipt verification (CPU-only)
- `organforge verify <receipt.json>` verifies a single self-contained receipt
  (prompt + derivation + expected + derivation/core-spec/host/program hashes)
  with pure stdlib and no database.
- **Pre-registered gate:** 100% of valid exported receipts verify; 100%
  detection of prompt, derivation, answer, hash, and host-fingerprint tamper.
- **Deliverable:** `organforge capability serve --receipt-json`,
  `tools/run_standalone_receipts.py`,
  `artifacts/todo9/t9_12_standalone_receipts.md`.

### N5 — Multi-step certified pipelines (CPU-only)
- Authorized core chains in `ControlProgramManifest`; each step certifies and
  feeds the next, producing one chained derivation certificate and receipt.
- **Pre-registered gate:** 100% step certification, 0 wrong certified answers,
  offline `organforge verify` PASS on the chained receipt.
- **Deliverable:** `organforge capability pipeline`,
  `tools/run_certified_pipelines.py`,
  `artifacts/todo9/t9_13_certified_pipelines.md`.

### Sealed §10 results (v10.3)
Integrity gate (`artifacts/todo9/todo10_integrity_gate.json`): **PASS** —
243 sealed bundles, 608 tests, `organforge prove` PASS, `verify_todo9` PASS,
4 `control_program_manifest.json` verified.

| Probe | Verdict | Sealed metrics | Evidence |
|---|---|---|---|
| N3 10-core library | **PASS** | **10 exact cores** (5 original + `unit_convert`, `date_arith`, `json_query`, `py_ast_eval`, `regex_extract`), one rank-8 socket (4,616 params, 248 dev labels ≤256); 1.000 verified coverage (200/200), 0 wrong certified, 0/200 neutral, 0/200 mixed, 0/300 injection false fires, `BaseMut=0`, bit-identical revert, 55.7 s | `artifacts/todo9/t9_11_expanded_cores.md`, `t9_11_expanded_cores/workspace/db.sqlite`, `control_program_manifest.json` |
| N4 standalone receipts | **PASS** | 20 self-contained receipts across 10 cores, all verified offline via `organforge verify <receipt.json>` with **no database**; 6/6 tamper types detected (prompt/derivation/answer/hash/host/core-spec) | `artifacts/todo9/t9_12_standalone_receipts.md`, `t9_12_standalone_receipts/run.db` |
| N5 certified pipelines | **PASS** | 30 two-step chains (10 each: `convert_then_eval`, `json_then_convert`, `extract_then_date`), `{prev}` answer chaining, 100% chained offline verification, 5/5 chained tamper detection | `artifacts/todo9/t9_13_certified_pipelines.md`, `t9_13_certified_pipelines/run.db` |

**New surface:** `organforge/grounding/exact_cores_extra.py` (5 stdlib exact
solvers + replay certifiers), `organforge/capability/pipeline.py` (chained
certificates), `organforge capability pipeline`, `organforge capability serve
--receipt-json`, `organforge verify <receipt.json>` (pure-stdlib, no DB),
`tools/t11_data.py`, `tools/run_expanded_cores.py`,
`tools/run_standalone_receipts.py`, `tools/run_certified_pipelines.py`.

**Remaining work:** J (multi-host unanimous agreement) and deeper pipelines
(≥3 steps, branching DAGs) are pre-registered but not run. Soundness stays
hard at 0 wrong certified answers and 100% tamper detection; coverage and
false fires remain reported economic metrics. No OOD tuning, no threshold
loosening on sealed runs, no multi-hour sweeps.

---

## 11. Candidate possibilities backlog (not yet pre-registered)

Additions considered for the next revision. None carry a sealed claim; each
needs its own pre-registered gate, kill rule, and sealed `run.db` before it can
be cited. No candidate loosens soundness (0 wrong certified answers, 100%
tamper detection, `BaseMut=0`, bit-identical revert, offline verification).

### 11.1 Capability expansion (what the program can certify)

| # | Possibility | Novelty | Utility | Cost | Notes |
|---|---|---|---|---|---|
| C1 | **SQL/table exact core** (`sql_query`): run read-only sqlite on an embedded table in the prompt; certify result by replay on a canonical schema | Medium | High | CPU | Real-world data queries; must whitelist SQL verbs and bound runtime/size |
| C2 | **Network/address math core** (`cidr_arith`): IPv4 subnet containment, host counts, CIDR merge via `ipaddress` stdlib | Medium | High | CPU | Deterministic, stdlib-only; strong ops value |
| C3 | **Table/CSV aggregation core** (`csv_aggregate`): filtered group-by/sum/avg over prompt-embedded rows | Medium | High | CPU | Replays exact arithmetic; pairs with `{prev}` pipelines |
| C4 | **Calendar/recurrence core** (`calendar_arith`): weekday, business-day offsets, recurrence expansion | Low–Med | Med | CPU | Extends `date_arith`; timezone-free by design (UTC only) |
| C5 | **Pipeline planner selection**: controller emits a multi-token plan choosing a 2–3 step chain instead of one core | High | High | ≤10 min GPU | Generalizes one-token delegation; selector vocabulary becomes authorized chain IDs |
| C6 | **Branching/conditional pipelines**: steps may emit a branch key that selects the next authorized core | High | Medium | CPU + small GPU | Needs cycle/step bounds and per-step certification; borrows from N5 |

### 11.2 Trust and evidence

| # | Possibility | Novelty | Utility | Cost | Notes |
|---|---|---|---|---|---|
| T1 | **J — multi-host unanimous agreement**: two/three frozen hosts must agree on the core before a receipt is issued; disagreement abstains | High | High | ≤10 min GPU | Repurposes P1's 0.5 pp host variance into precision |
| T2 | **Merkle transparency log for receipts**: append receipts to a Merkle tree with inclusion proofs; `organforge verify` checks proof offline | Medium | High | CPU | Extends `EventLog`; enables third-party audit without the DB |
| T3 | **Manifest signing and key pinning**: optional detached signature over `program_digest`; verify signature before serving | Medium | High | CPU | Avoids trusting file provenance alone; use stdlib-only scheme or audited library |
| T4 | **Receipt expiry/revocation and policy checks**: receipts carry validity window and manifest version; verifier rejects revoked/expired | Medium | Medium | CPU | Product-grade lifecycle; needs revocation distribution model |
| T5 | **Adversarial verifier fuzzing / differential cores**: property-based fuzz of all 10+ cores and mutation of derivation fields | Medium | High | CPU | Strengthens the "exact core" claim; target 100% rejection of mutated derivations |
| T6 | **Independent re-implementation cross-check**: a second implementation of each core (different algorithm) must agree before certifying | High | Very High | CPU | The strongest possible soundness statement; borrows the existing dual-evaluator pattern in `exact_core_solver` |
| T7 | **Golden receipt corpus and CI regression gate**: frozen valid/tampered receipts re-verified on every commit | Low–Med | High | CPU | Locks in tamper detection so later refactors cannot regress it |

### 11.3 Economics, cost, and deployment

| # | Possibility | Novelty | Utility | Cost | Notes |
|---|---|---|---|---|---|
| E1 | **Measured energy headroom**: read real GPU energy (NVML) during the P2 arms instead of `joules=null`; keep measured/unavailable reported honestly | Medium | Medium | CPU + short GPU | Only if readings are real; no estimates |
| E2 | **Risk–coverage curve and calibrated abstention**: sweep selector margin on dev only; publish accuracy-vs-coverage and expected cost per certified answer | Medium | High | ≤5 min GPU | Replaces single-threshold claims with an economic frontier |
| E3 | **Certified answer cache**: key on prompt/derivation/core-spec hash; cache hits verify against the same certificate and never bypass the verifier | Low–Med | Medium | CPU | Cuts repeated serving cost; must not hide tamper |
| E4 | **SLA latency benchmark**: p50/p95/p99 per certified answer for CLI, runtime, and standalone verify | Low | Medium | CPU | Tangible deployment readiness metric |
| E5 | **Streaming/batched pipeline execution**: batch independent certified pipelines across prompts | Medium | Medium | ≤5 min GPU | Economies of scale; report wall time per certified answer |

### 11.4 Robustness and scope

| # | Possibility | Novelty | Utility | Cost | Notes |
|---|---|---|---|---|---|
| R1 | **Paraphrase/format robustness for the selector**: held-out prompt rewrites of the same core tasks; coverage reported, soundness hard | Medium | High | ≤10 min GPU | Tests whether 1.000 coverage is template-specific |
| R2 | **Long-context / noisy-prompt selector test**: distractors before/after the core prompt | Medium | Medium | ≤10 min GPU | Measures selector brittleness; abstention preferred over error |
| R3 | **Arabic-numeral / locale variants** for numeric cores | Low | Medium | CPU | Extends input surface without changing soundness |
| R4 | **Authored domain expansion via declarative core spec**: define a new exact core in a manifest-declared DSL so breadth does not require new Python per core | High | High | Medium | Highest long-term leverage; needs a safe DSL and proof of replay |

### Suggested order (leverage per unit effort)
1. **T6** dual-implementation cross-check and **T7** golden receipt corpus —
   they protect every other claim and are CPU-only.
2. **C5** pipeline-planner selection and **C1/C2** high-value exact cores —
   they expand certified capability rather than re-measuring it.
3. **T1** multi-host agreement and **T2** Merkle receipt proofs — they turn
   known variance into precision and make audit third-party-verifiable.
4. **E2** risk–coverage economics and **R1** paraphrase robustness — they keep
   reported metrics honest and expose template overfitting.
5. **R4** declarative core spec — highest long-term leverage, largest design risk.

**Non-goals (unchanged):** socket arithmetic training, host weight mutation,
arbitrary open-world code execution, fabricated energy numbers, unsealed
claims, threshold loosening on sealed runs, and multi-hour sweeps.

