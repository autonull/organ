# t9_40_declarative_self_extension

- **Verdict:** `PASS`
- **Format:** `organforge-t11-declarative-self-extension-v1`
- **Receipt SHA-256:** `233c599c1c0f5bfedb3e0e68b8a219159a12e32605de0204a5ea4ffa606438ab`
- **Offline verify:** `True`

## Invariants

- `accepted_candidates_digest_bound_replayable`: `True`
- `bounds_proven_and_enforced`: `True`
- `candidates_cannot_self_admit`: `True`
- `existing_digests_manifests_unchanged`: `True`
- `fuzzed_malicious_specs_rejected`: `True`
- `golden_corpus_extended`: `True`
- `human_preregistration_per_core`: `True`
- `manifest_integrity`: `True`
- `zero_solver_dual_certifier_mismatches`: `True`

## Evidence summary

```json
{
  "cost": {
    "cpu_only": true,
    "joules": null,
    "wall_time_s": 0.9344364400021732
  },
  "new_declarative_cores": {
    "z4_kv_arith": {
      "differential": {
        "core_id": "z4_kv_arith",
        "mismatch_examples": [],
        "mismatches": 0,
        "n": 168
      },
      "dual": {
        "agreed": 168,
        "mismatches": 0,
        "n": 168
      },
      "fuzz": {
        "all_rejected": true,
        "cases": [
          {
            "name": "exec_key",
            "ok": true,
            "result": {
              "errors": [
                "unknown_expression_tag:eval"
              ],
              "n_statements": 1,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          },
          {
            "name": "unknown_op",
            "ok": true,
            "result": {
              "errors": [
                "unknown_statement_op:shell"
              ],
              "n_statements": 0,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          },
          {
            "name": "unbounded_loop",
            "ok": true,
            "result": {
              "errors": [
                "invalid_loop"
              ],
              "n_statements": 2,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          },
          {
            "name": "too_many_statements",
            "ok": true,
            "result": {
              "errors": [
                "invalid_program"
              ],
              "n_statements": 0,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          },
          {
            "name": "limits_overflow",
            "ok": true,
            "result": {
              "errors": [
                "invalid_limits"
              ],
              "n_statements": 1,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          },
          {
            "name": "unknown_top_key",
            "ok": true,
            "result": {
              "errors": [
                "top_level_keys_invalid:missing=[]:extra=['extra']"
              ],
              "n_statements": 1,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          }
        ],
        "mutation_rejected": 40,
        "mutation_total": 40
      },
      "n_statements": 5,
      "spec_sha256": "cf79f1baccd9ecfb6b0724a390b5e7b3699f8643416ffaf85cbde7f75039cdbb"
    },
    "z8_ledger": {
      "differential": {
        "core_id": "z8_ledger",
        "mismatch_examples": [],
        "mismatches": 0,
        "n": 168
      },
      "dual": {
        "agreed": 168,
        "mismatches": 0,
        "n": 168
      },
      "fuzz": {
        "all_rejected": true,
        "cases": [
          {
            "name": "exec_key",
            "ok": true,
            "result": {
              "errors": [
                "unknown_expression_tag:eval"
              ],
              "n_statements": 1,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          },
          {
            "name": "unknown_op",
            "ok": true,
            "result": {
              "errors": [
                "unknown_statement_op:shell"
              ],
              "n_statements": 0,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          },
          {
            "name": "unbounded_loop",
            "ok": true,
            "result": {
              "errors": [
                "invalid_loop"
              ],
              "n_statements": 2,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          },
          {
            "name": "too_many_statements",
            "ok": true,
            "result": {
              "errors": [
                "invalid_program"
              ],
              "n_statements": 0,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          },
          {
            "name": "limits_overflow",
            "ok": true,
            "result": {
              "errors": [
                "invalid_limits"
              ],
              "n_statements": 1,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          },
          {
            "name": "unknown_top_key",
            "ok": true,
            "result": {
              "errors": [
                "top_level_keys_invalid:missing=[]:extra=['extra']"
              ],
              "n_statements": 1,
              "no_eval_exec_import": true,
              "operations_whitelisted": false,
              "safe": false,
              "valid": false
            }
          },
          {
            "name": "runtime_loop_bound",
            "ok": true,
            "result": {
              "rejected": true
            }
          }
        ],
        "mutation_rejected": 40,
        "mutation_total": 40
      },
      "n_statements": 14,
      "spec_sha256": "d93340f578d1d6a28d70d40406507404e48cb74149c7b1975eed3716e02ba67d"
    }
  }
}
```
