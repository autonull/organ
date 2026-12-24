# TODO7.md — OrganForge: Get Real Results, Fast

**Plan revision:** v7 (results-first rewrite)
**Prepared:** 2026-12-25
**Baseline:** `089f987` (TODO6 close; 70 sealed bundles verify). Re-verify at R0.
**Scope:** `autonull/` only. CPU-only. Hosts ≤1.5B (SmolLM2-135M-Instruct, Qwen2.5-0.5B-Instruct).
**Mission:** produce sealed, real capability numbers this week. Every track ends in a verdict with
accuracy, lift, p, and cost — not a document about maybe doing something. Meta-work is deferred
until at least one public-benchmark PASS exists.

> **Rule 1 — real or HOLD.** No simulated success, no tuning toward a verdict. A sealed HOLD is a
> result: publish the number, name the boundary, move to the next target.
> **Rule 2 — smoke before escalate.** Tiny panel, one seed, minutes. No signal → drop the target,
> next. Signal → pre-register → 3-seed fresh-OOD confirmation the same day.
> **Rule 3 — one primary gate.** organ vs base, exact McNemar, effect floor ≥10 pp, α=0.01,
> sham collapses toward chance, null ≈ base (zero-socket no-op sanity), invariants, sealed receipt
> verified offline. No gates the code doesn't enforce. Prompt-only/LoRA are secondary comparisons.
> **Rule 4 — protect the record.** No history reinit. Tag at close. Receipts on every run.

---

## Results ledger (write numbers here, not in prose)

Maintain `RESULTS.md` from R0 onward. Every track appends one row per sealed verdict:

| Track | Task | Host | Base→Organ | Lift | p (McNemar) | Verdict | Bundle | Verify |
|---|---|---|---|---|---|---|---|---|

Seed it at R0 with the existing TODO5/6 sealed numbers (semantic label, parity, preserve-capability,
8-skill library) so the board is not empty on day one. A row is only added with a bundle path and a
working `organforge verify <bundle>` command. PASS and HOLD both get rows.

---

## Result tracks (ordered by time-to-number)

### R0 — Baseline lock + board seed (≤1 hour)
- [ ] `organforge prove`, `tools/verify_artifacts.py`, pytest. Record revision, test count, bundle count.
- [ ] Confirm hosts in HF cache; record per-host config from `config.json`:
      **Qwen2.5-0.5B-Instruct = 24 layers, d=896 → bus ~18 (do NOT use default 28).**
      **SmolLM2-135M-Instruct = 30 layers, d=576 → bus ~28 (default ok).**
- [ ] Create `RESULTS.md`; seed with existing sealed TODO5/6 numbers + verify commands.
- **Deliverable:** baseline receipt + non-empty results board. **Stop rule:** if prove/verify fails, fix before any experiment.

### R1 — Promote the preserve-capability gate (≤half day) — *first shipped capability*
Candidate A v7 is confirmed (fresh3 OOD 3/3, +23.4 pp, base-right 97–100%) but not promoted.
- [ ] Run sham / null / prompt-only controls on the learned error-probe gate (existing `--error-probe-*`).
      Prompt-only = frozen few-shot skill variant run as base; secondary comparison, not the primary gate.
- [ ] Service-path mount/route/revert demo with the gate (`tools/run_service_demo.py` pattern).
- [ ] Pre-register controls before OOD; seal; promote only on PASS.
- **Deliverable:** promoted capability + sealed control receipt, or a named HOLD. Append row to `RESULTS.md`.
- **Stop rule:** control fails → keep gate experimental, proceed to R2. Do not stall the campaign.

### R2 — First public-benchmark verdict (≤1 day) — *the headline*
Screen the ladder below cheaply; escalate the first target with dev signal. Do not pre-commit to one.

| Priority | Target | Why mechanism-compatible | Answer format | Host |
|---|---|---|---|---|
| 1 | **SST-2 / AG News** (public classification) | latent structure + real headroom; same pattern as the verified semantic skill | single-token A/B(/C/D), format disclosed in manifest | SmolLM2-135M |
| 2 | **BBH `boolean_expressions`** | algorithmic, checkable, base near chance | True/False (single token) | SmolLM2-135M |
| 3 | **GSM8K single-token-answer subset** | stretch; filter to single-token numeric answers | one token | Qwen0.5B |

- [ ] Implement the public-slice skill (loader, parser, target format) — `get_skill()` only knows synthetic `hf_*` today.
- [ ] Screen base accuracy on dev; need ~15–70% headroom. Freeze dev / confirmation / fresh-OOD inventories,
      disjoint, leakage audit = 0. Disclose any answer-format adaptation in the manifest.
- [ ] Smoke each target (16 train / 8 eval, one seed, ≤5 min). Record lift + invariants.
- [ ] Pick the best signal. Write one-paragraph pre-registration (template below) BEFORE touching OOD.
- [ ] Confirm: 3 seeds, fresh OOD, `--conditions base organ sham null`, effect floor 0.10, α 0.01.
- [ ] Prompt-only baseline = base condition with a frozen few-shot prompt (skill variant, no runner surgery). Mandatory.
- [ ] Matched-LoRA arm: implement only if R2 PASS (fast-follow, timeboxed). Skip if HOLD.
- **Deliverable:** `artifacts/todo7/r2_public_result.md` + `RESULTS.md` row — sealed PASS or HOLD, numbers, p, cost, boundary.
- **Stop rule:** all three smoke dead → publish the boundary report, go to R3/R4. Invariant failure → fix harness (TODO4), don't tune.
- **Mechanism-fit note:** socket-only steering reaches latent-structure tasks (classification). Algorithmic
  targets (boolean_expressions, GSM8K) may be out of reach without an exact core. If they smoke dead, that
  is the boundary — do not grind. Exact-core fallback (wire certified `z8_ledger`/`z4_kv_arith` into an
  HF-compatible skill) is the follow-on for algorithmic lifts; fold into R4/R5 only if R2 classification PASSes.

### R3 — Cross-family portability of the best result (≤half day)
- [ ] Take R2's best skill (or the verified semantic skill if R2 HOLD) to the other host with a fresh OOD panel.
- [ ] If the new host has no headroom, use the R1 error-probe gate (preserve-capability) — that is what it is for.
- [ ] 3-seed confirmation, same gate.
- **Deliverable:** cross-family numbers (PASS/HOLD) + identical core/skill hashes where claimed. Append row.
- **Stop rule:** no signal on second family → record the boundary; do not force it.

### R4 — Visible growth on the proven family (≤half day)
Pick ONE, whichever smokes fastest:
- [ ] **16-skill library** rerun (double TODO6's 8) with the batched trainer; mean-lift gate, no task degraded.
- [ ] **Length extrapolation:** train L≤4 on the verified parity family (HF-ready), test L=8/16 fresh OOD.
      (Ledger family needs HF-format work first; prefer parity for speed.)
- **Deliverable:** a growth number (skills mounted, mean lift, or extrapolation accuracy) + sealed receipt. Append row.
- **Stop rule:** smoke dead → skip; this is a bonus, not the headline.

### R5 — Multi-token live-bus attempt (≤half day, gated stretch)
Only if R2 PASS and budget remains. This is the upstream multi-token claim, tested on our runner.
- [ ] Smoke: does prefill-only steering change a multi-token `generate()` outcome on a real slice (dyck / CRUXEval-O)?
- [ ] Signal → pre-register + confirm. No signal → documented wall, stop.
- **Deliverable:** sealed verdict or a named mechanism wall. No flag promotion on noise. Append row.

---

## Pre-registration template (one paragraph, fill before OOD)
> Target: ___. Host: ___ (fingerprint ___). Bus layer: ___. Skill/split hashes: dev ___, confirmation ___,
> fresh-OOD ___ (disjoint, leakage 0). Method frozen on dev: rank ___, lr ___, steps ___, trainer batched,
> injection prefill_only, delta scale ___, max_new ___. Seeds: 0/1/2. Conditions: base/organ/sham/null
> (+prompt-only secondary). Primary gate: organ−max(base,sham) ≥ 0.10 AND exact McNemar p < 0.01 AND
> net fixes > 0. Cost recorded: wall time, trainable params (joules = null on CPU). Any post-hoc change voids the receipt.

## Canonical commands (verified against the runner at baseline)
```bash
# smoke (exploratory; supports no claim). bus-layer is HOST-SPECIFIC (see R0).
python tools/run_experiment.py --model-id SmolLM2-135M-Instruct --bus-layer <host-layer> \
  --skill-id <skill> --max-train-items 16 --max-eval-items 8 --train-steps 10 \
  --max-new 2 --injection-rule prefill_only --target-mode prefill \
  --parse-completion-only --use-chat-template --conditions base organ \
  --purpose exploratory --output artifacts/todo7/smoke_<target>

# confirmation (only after pre-registration; note --eval-split ood is REQUIRED, default is heldout)
python tools/run_experiment.py --model-id <host> --bus-layer <host-layer> \
  --skill-id <skill> --eval-split ood --use-chat-template --parse-completion-only \
  --max-new 2 --conditions base organ sham null \
  --purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01 \
  --output artifacts/todo7/confirm_<target>

# integrity
python -m organforge.experiments.defect_check
python tools/verify_artifacts.py

