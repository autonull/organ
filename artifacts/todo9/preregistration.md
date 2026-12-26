# TODO9 pre-registration (sealed gates)

Baseline: `f88d0f8` (TODO9.md v9), parent `e340faf` / `todo8-close`.
Thresholds are frozen in `TODO9.md` §2, §4, §6 and bound into every manifest
via `prereg_sha256`. No threshold is relaxed after observing results.

## Splits and hashes
- Oracle curriculum: `artifacts/todo9/t9_1_curriculum/manifest.json` — three
  exact-core tasks (`z8_ledger`, `z4_kv_arith`, `ast_boolean`), 256 train /
  128 dev / 400 OOD per task (1,200 OOD held-out), dual independent oracles,
  leakage audit = 0.
  Train/dev depth ≤ L, OOD depth L+1…L+k; no tuning on OOD or confirmation.
- Classification: `organforge/skills/public_data/manifest.json` (identical
  skill/split hashes across T9-2 and T9-3); dev-only selection on `heldout`,
  untouched `confirmation` and full official `full_test` (7,344) for sealed
  confirmation.

## Frozen criteria
1. **T9-1 hybrid:** primary claim = certified hybrid accuracy ≥ 0.95 on
   OOD depth with derivation verification on every answer and BaseMut=0;
   controller-only accuracy and accuracy-at-coverage reported honestly.
   If latent controller never beats base on OOD depth, publish the boundary
   ("control and computation must stay separated") with no OOD tuning.
2. **T9-2 library:** ≥4 organs on Qwen2.5-0.5B-Instruct and ≥2 on
   SmolLM2-135M-Instruct; `InterferencePanel` own-task recall ≥ 0.90,
   false fires = 0 exactly on other-task prompts and ≥200 neutral chats,
   route steal = 0, at-most-one-slot, bit-identical revert; exact failing
   criterion published on any rejection.
3. **T9-3 frontier:** ≥ +10 pp on untouched full official AG News from
   ≤16 labels and ≤rank 2 (<0.002% of host), exact McNemar p < 0.01,
   `organ − max(base, sham) ≥ 0.10`, `null == base`, `sham ≤ base + 0.05`,
   invariants pass, prereg hash sealed, offline verification; 3 deterministic
   seeds using `--replicate-from` where applicable.
4. **Truth attacks:** 100% receipt/manifest tamper detection; zero invariant
   breaches under slot-steering, probe-gate evasion, and distribution-shift
   revert.

## Gate enforcement
`_verdict` in `organforge/experiments/runner.py`, `InterferencePanel.run` in
`organforge/evidence/interference.py`, `verify_bundle`, and
`organforge prove` — never by prose.
