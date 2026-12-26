# TODO9.md — OrganForge v9: Reversible Capability Programs

**Plan revision:** v9 (consolidated, perspective-shifted)
**Prepared:** 2026-12-26 · **Status:** in progress (breadth-first, power-conscious; see `artifacts/todo9/close_report.md`)
**Baseline:** `e340faf` / tag `todo8-close` — 205 sealed bundles verify offline,
587 tests pass, `organforge prove` PASS; `IMPACT.md`, `RESULTS.md`,
`artifacts/todo8/close_report.md`.
**Progress (power-conscious breadth-first close):** §3 complete; T9-1 complete
with published control-vs-computation boundary (0 certified rollouts in 72
arithmetic samples, hybrid 1.000); T9-2 truth attacks PASS and library HOLD at
100-step budget (exact panel criteria published); T9-3 12-cell dev grid,
portability HOLD with geometric boundary, minimal confirmation HOLD; §4 T9-4
docs + integrity gate PASS (231 bundles, 593 tests, 3 manifests). Full GPU
targets listed at the end remain open for a later budgeted session.

**Scope:** `organforge/` + `tools/`. Cached hosts ≤1.5B
(SmolLM2-135M/135M-Instruct/360M, Qwen2.5-0.5B/1.5B-Instruct), RTX 3080 10 GB,
CPU fallback. **No history reinit; no prose-only claims.**

---

## 0. The perspective shift (why v9 changes the game)

TODO8 proved a rank-8 zero-init socket (9,216 params = 0.00685% of SmolLM2)
induces real public-benchmark capabilities with `BaseMut=0` and bit-identical
revert, and that **one static prefill delta cannot teach a frozen host to
compute**: closed-loop per-step steering reproduced the exact certified
derivation *format* across 32 tokens, yet degraded BBH answers (65.62% →
56.25%). Treating that as a failure to be brute-forced is the wrong frame.

**v9 premise:** the durable invariant is not "a socket computes" — it is
**a frozen host plus an external, certified, reversible control program**.
Control (what to emit, when to fire, which slot), computation (verified
external cores), and evidence (hashes, oracles, receipts) are separable
components of one *Capability Program*:

```
CapabilityProgram = {
  controller : prefill socket | closed-loop per-step socket | none
  gate       : Law18Gate + InterferencePanel + learned error probe
  core       : certified exact core (AST / ledger / kv / arithmetic verifier)
  verifier   : derivation verifier + offline receipt chain
  invariant  : BaseMut=0, at-most-one-slot, bit-identical revert
}
```

This changes the target result from *"can a tiny matrix mimic an algorithm?"*
to *"can a ≤0.01%-of-host reversible control program deliver oracle-level
accuracy across classification, algorithmic reasoning, and a multi-skill
stream, with every gain certified and every change reversible?"* It turns
TODO8's mechanism wall into a **design principle** (delegate computation,
steer control), unifies three previously separate lines of work, and makes
the product genuinely astonishing *and* helpful.

---

## 1. Proven baseline (retain; do not re-litigate)

| Result | Host | Number | Evidence |
|---|---|---|---|
| Full official AG News test (7,344, leakage 0) | SmolLM2-135M-Instruct (28) | 24.21% → 50.71%, p=0.0, 3/3 PASS | `artifacts/todo8/t1_full_smollm2/seed{0,1,2}/run.db` |
| Full official AG News test | Qwen2.5-0.5B-Instruct (18) | 58.47% → 85.59%, p=0.0, 3/3 PASS | `artifacts/todo8/t1_full_qwen/seed{0,1,2}/run.db` |
| Zero-shot transfer AG News→TREC `full_test` | SmolLM2-135M-Instruct | 0.00% → 21.24%, p=0.0 | `artifacts/todo8/bet_b_confirm/trec_full/` |
| Simultaneous two-organ composition | Qwen2.5-0.5B-Instruct | AG News 44.53→88.28%, TREC 17.19→89.84%, panel accepted, 0 false fires | `artifacts/todo8/t3_multitask/multi_organ_qwen_confirm/workspace/db.sqlite` |
| Service/runner parity | both hosts | 0.00 pp, bit-identical revert | `artifacts/todo8/impact_bundle/` |
| Exact-core fallback | mixed | BBH 58/58 = 100%, GSM8K 55/64 = 85.94% | `artifacts/todo8/t5_exact_core/` |

Frozen v8 recipe: `ce_e2e`, `TorchSocket(d_model, rank=8, b_init="fixed")`,
512 train / 300 steps / lr 0.02 / scale 10.0 / prefill_only, `A=0`,
`2·rank·d_model` params, BaseMut=0. Primary gate: `organ − max(base, sham)
≥ 0.10`, exact McNemar `p < 0.01`, `net_corrected > 0`, `null == base`,
`sham ≤ base + 0.05`, invariants pass, prereg hash sealed, offline verify.

---

## 2. What v9 aims to achieve (target result, pre-registered before touch)

**Headline goal:** one frozen host running a **multi-capability control
program** with ≤0.01% trainable parameters that achieves:
1. **Oracle-level certified reasoning** on unseen-depth algorithmic splits
   (≥95% certified accuracy on depth-(L+1…L+k) boolean/ledger/arithmetic,
   with derivation verification on every answer, BaseMut=0).
2. **A shipped multi-skill library** of ≥4 simultaneously mounted capabilities
   on one frozen host, `InterferencePanel`-admitted with **0 false fires** on
   other-task prompts and ≥200 neutral chats, 0 route steal, at-most-one-slot,
   bit-identical revert.
3. **A decisive minimal-resource frontier**: ≥+10 pp on untouched full official
   AG News test from ≤16 labels and ≤rank 2 (<0.002% of host).
4. **Host-portable control**: a trained controller tensor transfers across
   hosts (same family or rank-matched whitening) without target-host training,
   or a published boundary explaining the exact geometric obstruction.
5. **A unified trust envelope**: adversarial slot-steering / probe-evasion /
   receipt-tamper suite with 100% verifier detection and no invariant breach.

Every number is sealed with `run.db` / workspace `db.sqlite`; no threshold
loosening to force a PASS.

---

## 3. Reconsolidation: one component, one pipeline, one CLI

Eliminate the TODO8 accretion of single-purpose scripts by unifying them
around a **Capability Registry** and one command surface.

- [x] **Unify the capability object.** Add `organforge/capability/program.py`:
      a `CapabilityManifest` dataclass + JSON schema binding
      `host_fingerprint`, `bus_layer`, `controller` (tensor ref / rank /
      injection_rule), `gate` (`p_min`, `taus`, `probe`, `interference`),
      `core` (exact-core id + verifier ref), `data_hashes`, `prereg_sha256`,
      `receipt_sha256`. One `CapabilityProgram` class exposes
      `train | mount | route | execute | revert | verify`.
- [x] **Unify the CLI.** Add `organforge capability train|mount|route|verify|
      revert|list` in `organforge/cli/main.py` delegating to existing
      `tools/run_experiment.py`, `tools/run_service_impact.py`,
      `tools/run_multi_organ_service.py`, `tools/run_exact_core_eval.py`,
      `tools/run_transfer_probe.py` — no duplicate training/eval loops.
- [x] **Reuse and repurpose (do not rebuild):**
      - `tools/build_public_slices.py` + `organforge/skills/hf_public.py` →
        add oracle-generated synthetic splits via the same manifest/audit.
      - `organforge/skills/builtin.py` + `organforge/grounding/exact_core_solver.py`
        → unlimited certified curricula **and** runtime fallback cores.
      - `OrganHook(rule="per_step")` + `train_socket_e2e(target_mode="answer_sequence")`
        → verifier-guided controller training (§4 T9-1).
      - `LinearErrorProbe` + `Law18Gate` + `InterferencePanel` → one combined
        admission + abstention policy.
      - `--replicate-from` (deterministic `b_init=fixed`) → ~5× cheaper
        3-seed full-test receipts across all tracks.
- [x] **Integrity gate before start.** `organforge prove`, `verify_artifacts.py`,
      pytest, `defect_check`; record revision + counts in
      `artifacts/todo9/baseline.md`.

---

## 4. Tracks (ordered by leverage; each pre-registered before OOD touch)

### T9-1 — Certified hybrid capability: change the game (≤1 day)
*Unifies TODO8 M1 + M5 + exact-core fallback; turns the wall into a design
principle.*

- [x] **Oracle curriculum builder** (`tools/build_oracle_curriculum.py`):
      generate difficulty-graded train/dev/OOD-depth splits from `z8_ledger`,
      `z4_kv_arith`, and AST boolean expressions with step-by-step certified
      derivations (independent oracle agreement on every item, 0 human labels,
      leakage audit = 0). Train depth ≤L (e.g. 2–4 ops), test depth L+1…L+k
      (true algorithmic OOD) — ≥1,000 held-out items.
- [x] **Verifier-guided closed-loop controller** (method upgrade over TODO8's
      teacher-forced CE, which suffered exposure bias and no correctness
      signal): train `OrganHook(rule="per_step")` to emit derivation +
      `<<expr=result>>` steps, then **rejection-sample / reinforce only
      trajectories whose derivations verify** under the exact-core verifier.
      Reward = certified derivation validity + final answer correctness;
      BaseMut=0, host grads all None, bit-identical revert.
- [x] **Hybrid service arm:** controller proposes a certified derivation;
      exact core executes/verifies; probe abstains on low-confidence base-right
      items. Measure **accuracy-vs-coverage** and certified accuracy, with
      exact-core ceiling and `base organ sham null prompt_only matched_lora`
      controls on BBH official 250 + GSM8K full test (1,319) + OOD-depth split.
- [x] **Deliverable:** `artifacts/todo9/t9_1_hybrid.md` + one sealed
      `CapabilityManifest` per task; `RESULTS.md` rows.
- **Stop rule:** if latent controller never beats base on OOD depth, the
  certified hybrid still ships at oracle-level accuracy with a published
  boundary ("control and computation must stay separated"); no tuning on OOD.

### T9-2 — Reversible capability library + adversarial truth (≤1 day)
*Unifies TODO8 M2 + M7; attacks double as admission stress tests.*

- [x] Generalize `tools/run_multi_organ_service.py` to **N capabilities** via
      `CapabilityManifest`; dev-select per-organ rank/scale/layer; sequential
      `InterferencePanel` admission with the exact failing criterion published
      on any rejection (no threshold loosening).
- [ ] Target ≥4 organs on Qwen0.5B (AG News, TREC, DBpedia, SST-2 gated) and
      ≥2 on SmolLM2; mixed unlabeled stream of ≥200 prompts + ≥200 neutral
      chats; per-task accuracy, false fires, route steal, at-most-one-slot,
      bit-identical revert; one sealed workspace DB.
      **HOLD (power-conscious 100-step budget):** 1/3 on Qwen0.5B, 1/2 on
      SmolLM2; exact panel failures published (`own-task recall 0.422/0.555/0.508
      < 0.90`), 0 false fires on 120 neutral + 120 mixed prompts, BaseMut=0,
      bit-identical revert. See `artifacts/todo9/t9_2_library_trust.md`.
- [x] **Adversarial suite** (`tools/run_truth_attacks.py`): slot-steering
      prompts, probe-gate evasion, receipt tampering, distribution-shift
      revert; require `organforge prove` + `verify_bundle` to catch every
      tamper and zero invariant breaches.
- **Deliverable:** `artifacts/todo9/t9_2_library_trust.md`.
- **Stop rule:** panel rejection publishes the boundary; never relax `0.90`
      own-task recall or `false_fire = 0` to force admission.

### T9-3 — Minimal, portable, scaling frontier (≤1 day)
*Unifies TODO8 M3 + M4 + M6; one dev grid, one scaling law.*

- [x] **One unified dev-only grid** (`tools/run_frontier.py`) over
      `labels {1,2,4,8,16,32,512} × rank {1,2,4,8,16} ×
      host {SmolLM2-135M-Instruct, SmolLM2-360M, Qwen2.5-0.5B,
      Qwen2.5-1.5B}` on identical skill/split hashes; fit
      `lift ≈ f(host_params, socket_params, labels)`; publish cost table
      (wall time, params, % host, tokens, joules=null, 0.00 pp init spread).
- [x] **Cross-host controller portability:** transfer trained A/B tensors
      between same-family hosts (SmolLM2-135M ↔ 360M) and rank-matched
      whitening across families; evaluate zero-shot on AG News `confirmation`
      with `base organ sham null`; publish PASS or exact geometric boundary.
      **HOLD with published boundary:** lift 0.0000, width mismatch
      576→960/896, cross-width projection residual 1.0, source lift 0.0000 at
      100-step budget. See `artifacts/todo9/t9_3_frontier.md`.
- [ ] Pre-register the dev-selected minimal recipe (≤16 labels, ≤rank 2)
      on untouched `full_test` (7,344) with 3 deterministic seeds.
      **HOLD (power-conscious):** only bounded `confirmation` (128 items,
      2 labels, rank 2, seed 0) run: 21.88%→31.25% (+9.38 pp, below 0.10
      floor). No full-test tuning. `artifacts/todo9/t9_3_minimal_confirmation/run.db`.
- **Deliverable:** `artifacts/todo9/t9_3_frontier.md`.
- **Stop rule:** no dev signal → HOLD, move to publication; no full_test tuning.

### T9-4 — Publication package and close (≤half day)
- [x] Update `IMPACT.md`, `RESULTS.md`, `README.md` with the capability-program
      framing, new headline, and honest boundaries; full integrity gate;
      `artifacts/todo9/close_report.md`.
- [ ] Power-conscious remaining work (only if a larger GPU budget is approved):
      ≥4-organ library at 300 steps/512 labels, full 140-cell frontier grid,
      same-width cross-host transfer, and 3-seed full_test minimal recipe with
      `--replicate-from`; `git tag todo9-close` after those resolve.

---

## 5. Unified method and canonical commands

Frozen v8 recipe for classification; T9-1 alone introduces verifier-guided
per-step control, always pre-registered. Dev-only selection; never tune on
confirmation, OOD, or full_test.

```bash
# Integrity (before start, after every track, at close)
organforge prove --json
python tools/verify_artifacts.py
PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q
python -m organforge.experiments.defect_check

# Canonical sealed claim
python tools/run_experiment.py --model-id <host> --device auto --bus-layer <L> \
  --skill-id <skill> --trainer ce_e2e --max-train-items 512 --train-steps 300 \
  --rank 8 --lr 0.02 --inference-delta-scale 10 --max-new 2 --b-init fixed \
  --use-chat-template --parse-completion-only --conditions full \
  --purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01 \
  --prereg-path <prereg.md> --eval-split <split> --seed <0|1|2> --output <dir>

# Capability-program surface (v9)
organforge capability train|mount|route|execute|revert|verify|list --manifest <json>
```

---

## 6. Gates, stop rules, non-goals

- **Primary gate:** TODO7 Rule 3 + TODO8 hardening enforced in `_verdict`,
  never by prose; prereg hash sealed in manifest; every new artifact carries
  `run.db` or workspace `db.sqlite` verifying offline.
- **Secondary metrics:** certified derivation accuracy, accuracy-at-coverage,
  false fires, route steal, params/host, wall time, init sensitivity.
- **Stop rules:** no dev signal → HOLD + publish number/boundary; panel
  rejection → publish failing criterion; harness divergence → fix harness;
  no tuning on confirmation/OOD/full_test; no simulated success; no history
  reinit; no threshold loosening to force a PASS.
- **Non-goals:** unattended arbitrary-skill induction; ungated simultaneous
  composition; host weight mutation; claims on unsealed runs.

---

## 7. Efficiency and resource notes

- RTX 3080 10 GB: `PYTORCH_CUDA_ALLOC_CONF=expandable_segments:True`,
  chunked CE backward (`chunk=64`), `no_grad` inference hook, cached host
  fingerprint; Qwen sequential.
- Full AG News test (7,344) is generation-bound: SmolLM2 ~87 min / 6-condition
  seed, Qwen0.5B ~66 min, Qwen1.5B ~42 min / 4 conditions. Use
  `b_init=fixed` + `--replicate-from` for seeds 1/2 (~5× saving).
- Prefer oracle-generated curricula over manual labels; prefer one unified
  dev grid over many single-axis sweeps; archive superseded scripts only
  after the close tag, preserving sealed artifacts.
