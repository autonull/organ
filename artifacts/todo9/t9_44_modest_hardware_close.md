# t9_44_modest_hardware_close

- **Verdict:** `PASS`
- **Format:** `organforge-t11-modest-hardware-close-v1`
- **Receipt SHA-256:** `75e263072578ba4aaf1b28abf09eb45e9fdb2e942a68fec44bbbfa60b7f0681d`
- **Offline verify:** `True`

## Invariants

- `all_prior_probes_pass_offline`: `True`
- `cost_reported_or_null`: `True`
- `external_reasoner_improves_over_baseline`: `True`
- `hybrid_exact_panel_all_certified`: `True`
- `one_hybrid_surface_integration`: `True`
- `real_external_reasoner`: `True`
- `reproduce_bundle_written`: `True`
- `zero_wrong_certified_exact_claims`: `True`

## Evidence summary

```json
{
  "cost": {
    "cpu_gpu_split": {
      "exact_cores_adapters_cache": "cpu",
      "reasoner_generation": "cuda"
    },
    "device": "cuda",
    "gpu_name": "NVIDIA GeForce RTX 3080",
    "host_trainable_percent": 0.0,
    "input_tokens": 1497,
    "joules": null,
    "output_tokens": 458,
    "reasoner_model": "Qwen2.5-0.5B-Instruct",
    "reasoner_wall_time_s": 424.12073445197893,
    "total_hardware_wall_time_s": 424.1446805249434,
    "trainable_params": 0,
    "wall_time_s": 0.023946072964463383
  },
  "external_reasoner": {
    "baseline_success": 0.0,
    "baseline_success_items": 0,
    "bus_layer": 18,
    "certified_delegation_rate": 1.0,
    "hybrid_success": 1.0,
    "hybrid_success_items": 23,
    "model": "Qwen2.5-0.5B-Instruct",
    "panel_n": 23,
    "wrong_certified": 0
  },
  "final_scorecard": {
    "exact_certified": {
      "accuracy": 1.0,
      "wrong_certified": 0
    },
    "hybrid_downstream_success_with": 1.0,
    "hybrid_downstream_success_without": 0.0,
    "prior_probe_verdicts": {
      "t9_38_hybrid_program_scoreboard": "PASS",
      "t9_39_routed_serving_cache": "PASS",
      "t9_40_declarative_self_extension": "PASS",
      "t9_41_pipeline_dag_adapters": "PASS",
      "t9_42_external_anchor_keys": "PASS",
      "t9_43_certified_actions_memory": "PASS"
    },
    "statistical_skill": {
      "certification_scope": "statistical_only",
      "evidence_level": "statistical_skill",
      "never_counted_as_certified": true,
      "source": "T9_38 sealed AG News scoreboard"
    }
  }
}
```
