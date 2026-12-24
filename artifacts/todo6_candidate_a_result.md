# Candidate A result — preserve-capability on Qwen2.5-0.5B-Instruct

## Goal
Keep a competent host's known skill while adding capability on base-wrong
items. Qwen2.5-0.5B-Instruct already scores ~81% on semantic dev.

## Dev exploration (held-out dev only; OOD untouched before pre-registration)
Model: `Qwen2.5-0.5B-Instruct`, bus layer 22, rank 8, 50 steps, max_new 2,
16 held-out dev items, seed 0.

| Method | Base | Organ | Base-right subset | Base-wrong subset |
|---|---:|---:|---:|---:|
| Naive all-item organ | 81.25% | 75.00% | 92.3% | 0.0% |
| Residual (base-wrong train) | 81.25% | 93.75% | 92.3% | 100.0% |
| Residual + confidence gate (margin < 0.2468) | 81.25% | 93.75% | 100.0% | 66.7% |

The confidence gate threshold was swept analytically from dev margins in
`tools/explore_preserve_capability.py`
(`artifacts/todo6/candidate_a_gate_explore/gate_sweep.json`). The residual+gate
method preserves all base-right dev items while fixing 2/3 base-wrong items;
all invariants and sealed receipt pass.

## Pre-registered OOD confirmation
`artifacts/todo6/candidate_a_preregistration.md` froze the skill split hashes,
model fingerprint, residual training + gate threshold 0.24676895141601562,
3 seeds, effect floor 0.10, and McNemar alpha 0.01 before touching OOD.

OOD result (32 items, seeds 0/1/2; all seeds identical):
- Base 62.50% -> organ 65.63% (+3.13 pp), exact McNemar p = 1.0, net +1 item
- Base-right subset: 100% preserved (20/20)
- Base-wrong subset: 8.3% (1/12 fixed)
- Invariants and sealed receipts pass
- Strict pre-registered verdict: **HOLD** for all 3 seeds (below effect floor
  and alpha).

## Interpretation
Residual+gate preserves known capability but the dev gain does not transfer to
OOD semantic items under this frozen threshold/training budget: the organ fixes
only 1/12 OOD base-wrong items. Treat this as an honest boundary result, not a
promoted skill. Remaining work: improve OOD generalization of residual target
construction or calibrate a more robust abstention signal without tuning on OOD.

Artifacts: `artifacts/todo6/candidate_a_*`.

## Follow-up v2 — residual on all 64 train candidates + fresh OOD panel
Dev-only sweep (`--max-train-items 64 --max-eval-items 32`) used 18 residual
base-wrong train items and selected gate margin 0.7500457763671875:
base 78.13% -> routed 96.88% (+18.75 pp), base-right 100%, base-wrong 85.7%
(6/7 fixed), sealed dev receipt/invariants pass
(`artifacts/todo6/candidate_a_v2_dev/`).

Pre-registered on a **fresh OOD panel** of 32 words unused by v1
train/dev/OOD (`hf_semantic_label_fresh_instruct`;
`artifacts/todo6/candidate_a_v2_preregistration.md`). Fresh OOD result across
seeds 0/1/2 (identical outcomes):
- Base 56.25% -> organ 84.38% (**+28.13 pp**, net +9, exact McNemar p = 0.02246)
- Base-wrong subset 0% -> 78.6% (11/14 fixed)
- Base-right subset 88.9% (2/18 degraded)
- All invariants and sealed receipts verify offline
- Strict pre-registered verdict: **HOLD** on all 3 seeds (p >= alpha 0.01;
  effect exceeds floor).

The stronger residual method transfers a large OOD lift to a fresh panel, but
still misses strict alpha 0.01 on n=32 and slightly degrades 2 base-right
items. Next: a pre-registered larger fresh panel and/or a more conservative
abstention rule to protect base-right while preserving the lift.

Artifacts: `artifacts/todo6/candidate_a_v2_*`.

## Follow-up v3 — large fresh OOD panel (64 items)
Pre-registered (`artifacts/todo6/candidate_a_v3_preregistration.md`) on
`hf_semantic_label_large_instruct`, a fresh 64-word OOD panel disjoint from v1
and v2, using the unchanged v2 residual+gate method.

Result across seeds 0/1/2 (identical outcomes):
- Base 70.31% -> organ 84.38% (+14.06 pp, net +9, exact McNemar p = 0.07835)
- Base-right subset 86.7% (6/45 degraded)
- Base-wrong subset 0% -> 78.9% (15/19 fixed)
- All invariants and sealed receipts verify offline
- Strict pre-registered verdict: **HOLD** on all 3 seeds (p >= alpha 0.01).

The effect is positive on both fresh panels (+28.1 pp on 32 items; +14.1 pp on
64 items) and base-wrong recovery is strong, but overall significance and
base-right preservation still miss the strict bar. Do not promote; next
improvement must come from a better abstention rule chosen on dev (not OOD).

Artifacts: `artifacts/todo6/candidate_a_v3_*`.

## Follow-up v4 — abstention / zero-target diagnostics (dev + seen-OOD probe)
Added weighted socket training (`sample_weights` in `train_socket`) and
zero-target regularization on base-right training states
(`--right-zero-weight`). Dev sweep (`candidate_a_v4_explore/`):
- weight 0.0: organ-always 93.75%; chosen gate 0.75 -> 96.88%, base-right 100%
- weight 0.05: same as 0.0
- weight 0.1: organ-always 96.88%; chosen gate 0.75 -> 96.88%, base-right 100%
- weight 0.25: organ-always 90.63%, lower lift
Zero-target regularization did not improve the selected dev gate. On the
already-seen v2 OOD panel (diagnostic only, not confirmation):
- weight 0.1 + gate 0.75: unchanged (+28.1 pp, base-right 88.9%)
- weight 0.0 + a more conservative dev-selected threshold 0.37665:
  base 56.25% -> 78.13% (+21.9 pp, p=0.0391), base-right 94.4% (1/18
  degraded), base-wrong 57.1% (8/14 fixed), all invariants pass.

Lower-threshold abstention trades some lift for better base-right preservation.
A new pre-registered fresh panel is needed before promoting any v4 variant;
results here are exploratory only.

Artifacts: `artifacts/todo6/candidate_a_v4_*`.

## Follow-up v5 — pre-registered conservative abstention on fresh2 OOD
Pre-registered (`artifacts/todo6/candidate_a_v5_preregistration.md`) on
`hf_semantic_label_fresh2_instruct`, a 64-word OOD panel from new words
disjoint from all prior semantic/parity inventories. Gate threshold
0.3766498565673828 selected by the stated dev-only rule (smallest threshold
with 100% base-right and >=50% base-wrong recovery).

Fresh2 OOD result across seeds 0/1/2 (identical outcomes):
- Base 59.38% -> organ 65.63% (+6.25 pp, net +4, exact McNemar p = 0.21875)
- Base-right subset 97.4% (1/38 degraded)
- Base-wrong subset 0% -> 19.2% (5/26 fixed)
- All invariants and sealed receipts pass
- Strict pre-registered verdict: **HOLD** on all 3 seeds.

Across three fresh OOD panels Candidate A shows positive lift (+28.1 pp,
+14.1 pp, +6.25 pp) but never reaches strict alpha 0.01; conservative
abstention preserves base-right better on the seen panel but generalizes
weakly to truly new words. Candidate A is **not promoted**; a stronger residual
target or abstention signal is needed in a future campaign.

Artifacts: `artifacts/todo6/candidate_a_v5_*`.

## Follow-up v6 — two-pass margin-confidence selection diagnostic
Added `tools/explore_confidence_selection.py` to train residual sockets, measure
base and organ answer margins, and sweep selection rules (`fire iff
organ_margin >= base_margin + delta`, optionally with a base-margin threshold).

Dev (self-selected rule delta -0.5): 96.88% routed, base-right 100%, base-wrong
85.7% — no better than the margin gate. On the seen v2 OOD panel, delta 0.25
preserved base-right 100% while reaching 84.38% (+28.1 pp, base-wrong 64.3%),
same overall routed accuracy as the margin gate; organ-always reached 90.63%
but degraded 2/18 base-right items. On the fresh2 OOD panel, organ-always was
82.81% (+23.4 pp) but degraded 6/38 base-right; delta 0.25 gave only 62.5%
(+3.1 pp), and the best base-right-100 rule fired 1 item.

Confidence selection did not beat the simpler abstention gate consistently.
The organ itself learns the task across fresh words; the unsolved problem is an
abstention signal that identifies base-right items without touching OOD.

Artifacts: `artifacts/todo6/candidate_a_v6_*`.

## Follow-up v7 — learned base-error probe gate (PASS on fresh3 OOD)
Built infrastructure for learned abstention:
- `organforge/experiments/abstention.py`: last-token hidden feature extraction
  and deterministic L2 logistic base-error probe.
- `tools/explore_error_probe_gate.py`: dev-only probe/threshold sweep and
  probe export (`candidate_a_v7_probe_dev/best_probe.json`).
- Canonical runner support: `--error-probe-path` / `--error-probe-threshold`,
  with probe SHA-256 recorded in the manifest/receipt path.

Dev-selected probe (hidden states, l2=0.1, pos_weight=1.0, threshold 4.9149):
dev base 78.13% -> 96.88%, base-right 100%, base-wrong 85.7%, 14/32 fired.
Diagnostic on already-seen fresh2: +17.19 pp (p=0.000977), base-right 100%.

Pre-registered on fresh3 64-word OOD panel
(`artifacts/todo6/candidate_a_v7_preregistration.md`):

| Seed | Base | Organ | Lift | McNemar p | Base-right | Base-wrong | Verdict |
|---|---:|---:|---:|---:|---:|---:|---|
| 0 | 51.56% | 75.00% | +23.44 pp | 6.1e-05 | 100% | 48.4% | **PASS** |
| 1 | 51.56% | 75.00% | +23.44 pp | 0.000275 | 97.0% | 51.6% | **PASS** |
| 2 | 51.56% | 75.00% | +23.44 pp | 0.000275 | 97.0% | 51.6% | **PASS** |

All 3 seeds pass effect floor 0.10 and alpha 0.01; all invariants and sealed
receipts verify offline. Candidate A's learned error-probe gate is confirmed
on fresh OOD (still not promoted until sham/null/control review).

Artifacts: `artifacts/todo6/candidate_a_v7_*`.
