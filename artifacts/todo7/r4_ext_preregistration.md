# R4 length-extrapolation pre-registration — fresh OOD L8/L16

Written before touching the fresh OOD panels. Method frozen on held-out dev
(`artifacts/todo7/r4_ext_dev/summary.json`) and inherited from the verified
Candidate B v2 parity configuration; no tuning on OOD.

## Frozen task and splits
- Skill: `hf_parity_length_extrapolate_instruct` (word-length parity, A=even,
  B=odd; deterministic syllable strings disjoint from all prior inventories).
- Train split L≤4 (64 items, lengths 3/4); SHA-256
  `610754e86a7f6d276c9ec16d6d4c3c92548408e0b3fd30c803f73f5b26743766`
- Held-out dev split L≤4 (32 items); SHA-256
  `a371c1bd0231471dcdbc2f0bd257f609c44dd538546d373b91022ac6987f8a39`
- Fresh OOD L8 (64 items, lengths 7/8/9); SHA-256
  `25057100849c0cd36c83d06d628ff1299730f79be64665276da65bab15c8b995`
- Fresh OOD L16 (64 items, lengths 15/16/17); SHA-256
  `41fe3efc8ef1ff8719459dcd4e16f837a076ffe72366bcc518b0e57f8b4ac89f`
- Leakage audit across all four splits: 0 word overlaps, 0 id overlaps.

## Frozen model and configuration
- Model: `SmolLM2-135M-Instruct`, bus layer 28, socket rank 8, lr 0.01,
  50 steps, trainer `batched`, target `prefill`, train delta scale 2.0.
- Training split: all 64 L≤4 train items (`--train-filter all`).
- Inference: chat template on, completion-only parse, max_new 2, prefill_only,
  inference delta scale 1000, seeds 0/1/2.
- Conditions: `base organ sham null`.
- Fresh OOD eval: `--eval-split ood --max-eval-items 128` (L8 + L16 combined;
  per-band accuracy read from `category` = `L8` / `L16` in `per_item.jsonl`).
- Confirmation rule: `--purpose confirmation --effect-floor 0.10 --mcnemar-alpha 0.01`.

## Dev evidence (diagnostic only)
Seed 0, 32 held-out dev items: base 18.75% → organ 53.13% (+34.38 pp),
sham 18.75%, null 18.75%, exact McNemar p = 0.000977, base-right 100%,
invariants pass. All conditions verified offline
(`artifacts/todo7/r4_ext_dev/run.db`).

## Gate rule
Primary gate per TODO7 Rule 3: per seed `organ - max(base, sham) >= 0.10`,
exact McNemar organ vs base `p < 0.01`, net corrected > 0; `null == base`;
sham collapses toward chance; invariants pass and receipts verify offline.
Extrapolation number reported separately for L8 and L16 bands.
