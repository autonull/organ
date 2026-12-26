# TODO10 W3 E1 — Measured energy for P2 arms: PASS
Sealed evidence: `artifacts/todo9/t9_24_measured_energy/run.db`
(receipt `4053c175db7bd85bb318759f539e8a3309aee30a0f3966ced0a15f6ac02db681`), `per_item.jsonl`.
Sensor: real NVML via `libnvidia-ml.so.1`, device
`NVIDIA GeForce RTX 3080` (index 0, limit
320.0 W), sampling interval 0.05 s.
Measurement mode: `measured_nvml`; energy is the trapezoidal integral
of measured power samples (no estimates or TDP assumptions). The CPU-only
delegation arm is not assigned GPU energy (`joules = null`).
| arm | n | wall s | generated tokens | accuracy | certified accuracy | joules | mean W | samples |
|---|---|---|---|---|---|---|---|---|
| certified_delegation | 180 | 0.059151 | 0 | 1.000 | 1.000 | None | 317.617 | 3 |
| host_generation | 180 | 77.890726 | 16866 | 0.000 | 0.000 | 24396.29202 | 313.149062 | 1554 |
| socket_steering | 180 | 75.692444 | 17279 | 0.133 | 0.072 | 24029.812135 | 317.467546 | 1510 |
- Total measured GPU energy across the two GPU arms:
  `48426.104155 J`.
- Speedup of certified delegation vs host generation:
  1316.814× (vs socket steering
  1279.65×).
- Soundness unchanged: delegation certified accuracy
  1.000, all
  180 derivations certified,
  `BaseMut=0` (`host_generation` accuracy remains 0.000 as sealed in P2).
- Invariants: 
| field | value |
|---|---|
| base_mut_zero | True |
| delegation_certified_accuracy_1 | True |
| gpu_arms_measured_reliable | True |
| measured_values_only | True |
| no_fabricated_estimates | True |
| null_result_when_sensor_unavailable | True |
| sensor_nvml_detected | True |
| soundness_unchanged | True |
