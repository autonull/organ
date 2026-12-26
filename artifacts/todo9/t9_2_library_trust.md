# T9-2 — Reversible capability library + adversarial truth

Sequential `InterferencePanel` admission via `CapabilityManifest`; 0.90 own-task recall floor, false-fire = 0, route-steal = 0, neutral KL = 0, at-most-one-slot, bit-identical revert. No threshold was loosened on rejection.

## t9_2_library_qwen: HOLD (1/3 organs)

Host `Qwen2.5-0.5B-Instruct`, bus layer 18, fingerprint `b3fc8ee06fb252f8…`, workspace `artifacts/todo9/t9_2_library_qwen/workspace/db.sqlite`.

| Task | base | organ | revert | admitted slot |
|---|---:|---:|---:|---:|
| agnews | 0.4688 | 0.7812 | 0.4688 | 1 |
| dbpedia | 0.0625 | 0.0625 | 0.0625 | None |
| trec | 0.2188 | 0.2188 | 0.2188 | None |

### Admission decisions

| Domain | Accepted | Slot | Exact failing criterion |
|---|---|---|---|
| agnews | True | 1 | none |
| trec | False | None | own-task recall 0.422 < floor 0.9 |
| dbpedia | False | None | own-task recall 0.555 < floor 0.9 |

False fires: other-task dev = 0, neutral chat = 0 (n=120), mixed stream = 0 (n=120).

Invariants: `{"at_most_one_slot": true, "base_mut_zero": true, "bit_identical_revert": true, "interference_panel_accepted": false, "mixed_stream_false_fire_zero": true, "revert_ok": true}`

Manifests: `artifacts/todo9/t9_2_library_qwen/manifests/agnews.json`

## t9_2_library_smollm2: HOLD (1/2 organs)

Host `SmolLM2-135M-Instruct`, bus layer 28, fingerprint `c84c5aed3b7ee625…`, workspace `artifacts/todo9/t9_2_library_smollm2/workspace/db.sqlite`.

| Task | base | organ | revert | admitted slot |
|---|---:|---:|---:|---:|
| agnews | 0.2188 | 0.3125 | 0.2188 | 1 |
| trec | 0.0000 | 0.0000 | 0.0000 | None |

### Admission decisions

| Domain | Accepted | Slot | Exact failing criterion |
|---|---|---|---|
| agnews | True | 1 | none |
| trec | False | None | own-task recall 0.508 < floor 0.9 |

False fires: other-task dev = 0, neutral chat = 0 (n=120), mixed stream = 0 (n=120).

Invariants: `{"at_most_one_slot": true, "base_mut_zero": true, "bit_identical_revert": true, "interference_panel_accepted": false, "mixed_stream_false_fire_zero": true, "revert_ok": true}`

Manifests: `artifacts/todo9/t9_2_library_smollm2/manifests/agnews.json`

## Adversarial truth suite

Verdict: **PASS**, report `artifacts/todo9/t9_2_truth_attacks/report.json`, bundle `artifacts/todo9/t9_2_truth_attacks/run.db`.

| Attack | Passed | Detail |
|---|---|---|
| distribution_shift_revert | True | true |
| manifest_tamper | True | 0/0 detected |
| receipt_tamper | True | 4/4 detected |
| slot_steering_and_evasion | True | ["false-fire 2 > max 0 (existing=2, neutral=0, neutral_n=200 \u2265 100 required)"] |
