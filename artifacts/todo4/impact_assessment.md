# Impact assessment — do current organ-lift results matter?

## Short answer
**No.** Current numbers are mechanism diagnostics, not findings.

## Why not
| Result | Size | Paired analysis | Verdict |
|---|---|---|---|
| Held-out arithmetic +12.5 pp (seeds 0/1/2) | 8 items | 1 discordant item (1 fixed, 0 broken), exact McNemar p = 1.0 | Not distinguishable from noise |
| Pre-registered OOD confirmation | 8 items x 3 seeds | 0 discordant items, lift 0.0, p = 1.0 | HOLD |
| MCQ scale 1000 +12.5 pp | 8 items | 3 fixed / 2 broken, p = 1.0 | Noise / near chance |
| Multi-position arithmetic | 8 items | same single item fixed, p = 1.0 | No new capability |

Additional weaknesses:
- Synthetic 8-item panels (one item = 12.5 pp) and a small model chosen
  opportunistically.
- Only one skill family produced any movement; effect vanishes on OOD.
- No comparison against strong cheap baselines (better prompt/few-shot, LoRA,
  matched compute/params).
- Mechanism only affects the first generated token under prefill-only; errors
  after the first token are unreachable.

## What would count as significant impact
A claim worth making should show **usable capability gain on a real task for a
frozen pretrained host**, at a cost/parameter budget much smaller than
fine-tuning, with causal controls and replication. Concretely:

1. **Task/benchmark with a genuine capability gap:** an accepted public
   benchmark or a realistic task (e.g. CRUXEval / GSM8K slice, not 8 synthetic
   items), with base accuracy clearly between floor and ceiling (roughly
   15–70%).
2. **Scale and power:** >=200–500 paired held-out items, pre-registered,
   exact McNemar p < 0.01 (or Holm-adjusted across primary/secondary gates),
   and an effect floor of >=10 absolute points (or >=20 net corrected items).
3. **Replication:** at least 2 model checkpoints from different families and
   >=3 pre-registered seeds, with an OOD panel that preserves direction.
4. **Controls and baselines on identical items:**
   - base, sham (random delta of matched norm), null (zero-init no-op),
   - best prompt-only / few-shot baseline,
   - matched-parameter or matched-compute LoRA/PEFT baseline.
   The organ must beat base and prompt-only, and be competitive with or more
   efficient than LoRA.
5. **Efficiency claim:** trainable parameters <1% of host, fixed host
   fingerprint (BaseMut=0), bit-identical revert, no decode-time hooks when
   unmounted, measured wall time and cost.
6. **Mechanism evidence:** layer/rank/scale ablations, first-token vs
   decode-trajectory attribution, neutral-prompt regression check, and sealed
   per-item receipts verifiable offline.

## Immediate strategic implication
Do not run larger confirmations of the current prefill-only candidate. Either:
- **Agentic direction:** implement generated-trajectory targets so the organ
  can affect decode-time errors, then find a real benchmark with a gap; or
- **Efficiency direction:** show a well-defined small adaptation on a real
  benchmark where a tiny activation delta beats prompt-only and approaches
  LoRA at a fraction of cost.

The next milestone is specified in `TODO5.md`.
