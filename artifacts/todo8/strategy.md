# TODO8 strategic expansion — covering the possibility space

Mandate: invest effort where the upside is highest, follow signal, pre-register
before any confirmation/OOD/full-split touch, and publish HOLDs honestly.

## Central hypothesis under test
A rank-8 zero-init socket injecting one prefill-only delta at a frozen host's
bus layer can acquire a reusable capability with bit-identical revert, BaseMut=0,
and no host gradient. T1 proved this for **single-token classification** on two
host families (7,344 full-test items, 6/6 PASS). The possibility space is whether
this extends to:

| Axis | Question | High-value outcome |
|---|---|---|
| Output structure | Does one delta steer an autoregressive trajectory? | Generative reasoning/derivation steering (not just first token) |
| Task transfer | Does a trained socket transfer zero-shot to unseen tasks? | General hidden-state adaptation, not per-task lookup |
| Composition | Can multiple organs coexist on one host without interference? | Reusable certified capability library |
| Resource floor | How few labels/params/steps suffice? | "32 labels, rank 2, 0.03% params" headline |
| Host scaling | Does the mechanism hold on 1.5B–2B hosts? | Scale/family invariance |
| Comparison | Does the socket survive a fair LoRA sweep? | Unassailable matched-comparison claim |

## Portfolio (ordered by information per GPU-hour)

- **Bet A — Generative steering (T4-BOLD, in flight).** `answer_sequence` CE
  over every teacher-forced answer token, certified multi-token BBH boolean
  derivations (122 untouched official items, max_new=32, full controls).
  *If PASS on SmolLM2*: immediately pre-register GSM8K full official test
  (1,319 items, multi-token rationale) — highest upside in the campaign.
  *If HOLD*: publish the named mechanism wall and move compute to B/C/D.
- **Bet B — Zero-shot cross-task socket transfer.** Train on AG News (512 items)
  and evaluate without target-task training on TREC / DBpedia / SST-2 (128 each),
  plus reverse pairs; controls base/sham/null. ~2 min per host-task.
- **Bet C — Multi-organ unified host (T3).** Mount 4 `ce_e2e` organs (AG News,
  SST-2, TREC, DBpedia) on one frozen host with Law18Gate + InterferencePanel,
  0 false fires, per-task full-split accuracy, bit-identical revert. ~15 min.
- **Bet D — Capability-efficiency frontier.** Dev-only sweeps over train items
  {16, 32, 64, 128, 512}, rank {1, 2, 4, 8, 16}, steps {50, 100, 300}, bus
  layer; confirm minimum viable recipe on an untouched split. ~45 min.
- **Bet E — Host scaling.** Qwen2.5-1.5B-Instruct (bus 21 from config),
  Gemma-2-2B-it, SmolLM2-135M base; same skill/split hashes. ~1 h.
- **Bet F — Adversarial falsification.** Matched-LoRA dev lr sweep
  {2e-4, 1e-3, 2e-3, 1e-2}, tamper/revert stress over 1,000 random prompts,
  probe-gate robustness. ~30 min.

## Discipline
1. Pre-registration written before any confirmation/OOD/full-split touch; SHA-256
   sealed in the manifest (`--prereg-path`).
2. Primary gate enforced in `_verdict`: organ − max(base, sham) ≥ 0.10, exact
   McNemar p < 0.01, net corrected > 0, null == base, sham ≤ base + 0.05,
   invariants pass.
3. Every claim carries a `run.db` (or workspace `db.sqlite`) that verifies
   offline via `tools/verify_artifacts.py`.
4. Follow strong dev/full signals with decisive full-split runs; never tune on
   confirmation, OOD, or full_test; no history reinit; no simulated success.
