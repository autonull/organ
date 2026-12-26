# TODO10.md — OrganForge v10: Portable Certified Control Programs

**Plan revision:** v10 (draft, perspective-shifted)
**Prepared:** 2026-12-26 · **Status:** ready for breadth-first execution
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

# Capability-program surface (v9, reused)
organforge capability train|mount|route|execute|revert|verify|list --manifest <json>
organforge capability execute --manifest <json> --prompt <text> --derivation <text>

# v10 breadth probes (new)
python tools/run_cpr.py --output artifacts/todo9/t9_5_cpr
python tools/run_program_portability.py --output artifacts/todo9/t9_6_program_portability
python tools/run_certified_economics.py --output artifacts/todo9/t9_7_economics
python tools/run_truth_attacks.py --output artifacts/todo9/t9_8_trust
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
