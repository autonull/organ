# TODO10 P1 — Program portability: HOLD

Sealed evidence: `artifacts/todo9/t9_6_program_portability/run.db`
(receipt `e45ecbc73f6a4f893499356701f336565522a8e92f8293d67a9cb092ef47b3b3`), per-host `workspace/db.sqlite` bundles,
bound manifest `control_program_manifest.json`
(`program_digest=3afaa0de466dff3e45a18baa35b641aa154d2f336014b9ed43fef162fa293e6f`).

One host-agnostic `ControlProgramManifest` (core refs + selector map + frozen
gate + verifier + prereg hash) was mounted on **3 frozen hosts**,
each with a fresh rank-8 socket trained on **32**
dev-only calibration labels (≤32).

## Per-host results
| host | bus | host_fingerprint | verified coverage | selector hits | false fires | wrong certified | BaseMut=0 | revert |
|---|---|---|---|---|---|---|---|---|
| Qwen2.5-0.5B-Instruct | 18 | `b3fc8ee06fb252f8…` | 0.995 (199/200) | 199 | 0 | 0 | True | True |
| SmolLM2-135M-Instruct | 28 | `c84c5aed3b7ee625…` | 0.995 (199/200) | 199 | 0 | 0 | True | True |
| SmolLM2-360M | 30 | `ba9c0c2c4ee7860d…` | 1.000 (200/200) | 200 | 0 | 0 | True | True |

## Gate and exact failing criterion
- `certified_accuracy_spread_pp = 0.5` (gate = 0.00 pp): **FAIL**.
- Measured invariants: 
| field | value |
|---|---|
| base_mut_zero | True |
| bit_identical_revert | True |
| certified_accuracy_spread_zero_pp | False |
| n_hosts_verified | True |
| same_manifest_digest | True |
| zero_false_fires | True |
| zero_wrong_certified | True |
- Host fingerprints: 
| field | value |
|---|---|
| Qwen2.5-0.5B-Instruct | b3fc8ee06fb252f8ac31b7499404d13e938acfe8d0e3e82f55c4f2a737cc1c16 |
| SmolLM2-135M-Instruct | c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0 |
| SmolLM2-360M | ba9c0c2c4ee7860d40f5e3316a26b68a3c639a38b3e19dae2466834b945bca86 |
- Kill rule applied: exact spread and host fingerprints published; no OOD
  tuning, no threshold loosening. The manifest itself verifies identically on
  all three hosts; the residual 0.5 pp is per-host selector calibration on
  32 labels (SmolLM2-360M 1.000, SmolLM2-135M-Instruct 0.995 GSM8K item,
  Qwen2.5-0.5B-Instruct 0.995 BBH item), while accuracy on covered items is
  1.000 on every host.
