# Strategic portfolio — interim results

See `artifacts/todo8/strategy.md` for the possibility-space map.

## Bet A — Generative steering (T4-BOLD): named mechanism wall
`artifacts/todo8/t4_bold.md`. `answer_sequence` CE changes the multi-token
output format but degrades BBH certified derivations (65.62% → 43.75%,
p=0.0094 worse), gives no GSM8K dev signal (1.56% → 3.12%, p=0.6875), and
first-token steering at `max_new=8` shows no BBH lift (70.31% → 67.19%,
p=0.774). Pre-registered stop rule fired: no confirmation/OOD touch.

## Bet B — Zero-shot cross-task socket transfer: positive signal
`artifacts/todo8/bet_b_transfer/report.json` (AG News-trained rank-8 socket,
128-item confirmation splits, no target-task training):
- **TREC: 0.78% → 15.62% (+14.84 pp, p=2.1e-5, sham=null=base)** — zero-shot
  positive transfer to a distinct public dataset.
- DBpedia: 4.69% → 4.69% (no transfer).
- SST-2: 53.91% → 38.28% (−15.62 pp, negative transfer boundary).
Pre-registered confirmation (`artifacts/todo8/bet_b_preregistration.md`,
`artifacts/todo8/bet_b_confirm/`):
- **TREC `full_test` (113 disjoint official items): PASS** — base 0.00% →
  organ **21.24%** (+21.24 pp over max(base, sham), p=0.0, sham=null=base,
  invariants pass, offline-verified).
- SST-2 `full_validation` (872): base 50.00% → organ 35.89% (−14.11 pp,
  p=0.0) — negative transfer boundary published.
- Reverse TREC → AG News confirmation (128): 21.88% → 25.00% (p=0.4807) HOLD —
  transfer is asymmetric, consistent with an output-format/label-letter prior
  (A–D learned from AG News covers 4 of 6 TREC classes).

## Bet C — Multi-organ unified host: PASS on Qwen0.5B, HOLD on SmolLM2
- **PASS (pre-registered):** Qwen2.5-0.5B, AG News rank 8 + TREC rank 16
  (dev-selected 90.62% on TREC dev), confirmation 44.53% → 88.28% and
  17.19% → 89.84%; `InterferencePanel` accepted (own-task recall 0.90625,
  0 false fires on other-task dev and 100 neutral chats, 0 route steal),
  at-most-one-slot, bit-identical revert, offline-verified
  (`t3_multitask/multi_organ_qwen_confirm/workspace/db.sqlite`).
- **HOLD boundary:** SmolLM2 AG News + SST-2 (`multi_organ_v3`): 0 false fires
  and bit-identical revert, but panel rejected (own-task recall 0.594 < 0.90).

## Bets D/E/F (queued)
- D: capability-efficiency frontier (train items / rank / steps / bus layer).
- E: Qwen2.5-1.5B-Instruct and SmolLM2-135M base host scaling.
- F: matched-LoRA dev lr sweep and revert/tamper stress.
