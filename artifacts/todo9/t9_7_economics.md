# TODO10 P2 — Certified-answer economics: PASS

Sealed evidence: `artifacts/todo9/t9_7_economics/run.db`
(receipt `923225c52fa9d90c2ccbdc66d337de2eb33209efc4895153364547542e3cf8f7`), per-item `per_item.jsonl`.
Split: `curriculum_ood`, `60` items × 3 exact-core tasks =
180 items on frozen `SmolLM2-135M-Instruct` L28
(`c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0`). No simulated success; `joules = null` (no energy
measurement fabricated).

| arm | wall_time_s | generated_tokens | accuracy | certified_accuracy | wall_s / certified answer | tokens / certified answer | joules |
|---|---|---|---|---|---|---|---|
| host_generation | 78.313 | 16866 | 0.000 | 0.000 | None | None | null |
| socket_steering | 79.373 | 17279 | 0.133 | 0.072 | 6.105641 | 1329.154 | null |
| certified_delegation | 0.032563 | 0 | 1.000 | 1.000 | 0.000181 | 0.0 | null |

- **Wall-time speedup vs host generation: 2404.983×**
  (gate ≥ 10×). vs learned-socket steering: 2437.551×.
- Delegate receipts include derivation hash and core spec hash; 21,599
  derivation tokens are carried in the exact core's certificate, not generated
  by the host.
- Invariants: 
| field | value |
|---|---|
| delegation_certified_accuracy_ge_095 | True |
| joules_null | True |
| wall_time_speedup_ge_10x | True |
| zero_invariant_breaches | True |
