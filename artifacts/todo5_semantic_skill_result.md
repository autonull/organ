# OrganForge milestone — verified frozen-host skill acquisition

## Claim demonstrated
A frozen `SmolLM2-135M-Instruct` can acquire a new, checkable output skill from
a tiny trained socket (rank 8, 50 steps, 64 training words) without mutating
base weights, with sealed receipts and controls.

**Skill:** arbitrary semantic labeling of words
(`hf_semantic_label_instruct`): prompt asks "Word: X. If it is an animal answer
A; if it is an object answer B. Answer with one letter." The base model must
apply the requested mapping; before training it mostly fails or emits the word.

## Pre-registered OOD confirmation (32 unseen words; 16 animals / 16 objects)
Frozen protocol: `artifacts/todo4/f6_semantic_preregistration.md`.
Seeds 0/1/2, all 64 train words, bus layer 28, prefill_only, scale 1000,
max_new=4, chat template, completion-only parsing. Conditions on identical items.

| Seed | Base | Organ | Sham | Null | Organ lift vs base | Net corrected | Exact McNemar p | Verdict |
|---|---|---|---|---|---|---|---|---|
| 0 | 21.9% | 62.5% | 15.6% | 21.9% | +40.6 pp | +13 | 0.00235 | PASS |
| 1 | 21.9% | 75.0% | 18.8% | 21.9% | +53.1 pp | +17 | 1.5e-5 | PASS |
| 2 | 21.9% | 68.8% | 37.5% | 21.9% | +46.9 pp | +15 | 6.1e-5 | PASS |

Mean organ accuracy = **68.75%** vs base **21.875%** (+46.9 pp).
All seeds: invariants pass (BaseMut=0, gradient isolation, zero-init no-op,
injection count), sealed receipt verified offline via `organforge verify`.
Null is bit-identical base (zero-init no-op); sham is far lower than organ.

## Dev split (held-out 32 unseen words, seed 0)
Base 15.6% -> organ 68.75% (+53.1 pp), 17 corrected / 0 broken, p = 1.5e-5.

## Why this matters for OrganForge
This is the product thesis working on the checkable fraction:
- Load an existing model; do not retrain its base weights.
- Train a tiny modular skill from exact data.
- Obtain a large, statistically significant, replicated OOD capability gain.
- Prove it with per-item sealed receipts, paired statistics, and controls.
- Everything is reversible/zero-init no-op; no host mutation.

## Honest limits / next steps
- Task is a synthetic checkable classification, not a public benchmark.
- Need replication on a second model family (e.g. Qwen2.5-0.5B-Instruct) and a
  real benchmark slice to claim broader impact.
- Need demonstrate mounted multi-organ composition and revert through the
  service path, not just runner-level hook attach/detach.

Artifacts: `artifacts/todo4/f6_semantic_ood_seed{0,1,2}/`,
`artifacts/todo4/f5/t13_semlabel_scale1000/`.
