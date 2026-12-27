# t9_41_pipeline_dag_adapters

- **Verdict:** `PASS`
- **Format:** `organforge-t11-pipeline-dag-adapters-v1`
- **Receipt SHA-256:** `792556710ff14bf9fdebc4c6e51d7d194632391bb1becf7d501dc5432ef31b9b`
- **Offline verify:** `True`

## Invariants

- `adapter_describe_parity`: `True`
- `adapter_plan_parity`: `True`
- `adapter_replay_parity`: `True`
- `adapter_solve_parity`: `True`
- `adapter_verify_parity`: `True`
- `bounded_retry_enforced`: `True`
- `dag_all_steps_certified`: `True`
- `dag_receipt_offline_verified`: `True`
- `dag_valid_and_executes`: `True`
- `legacy_v1_v2_unchanged`: `True`
- `live_http_adapter_ok`: `True`
- `malformed_requests_deterministic`: `True`
- `manifest_integrity`: `True`
- `tampered_dag_receipt_rejected`: `True`
- `zero_wrong_certified`: `True`

## Evidence summary

```json
{
  "adapters": {
    "cli_exit_code": 0,
    "describe_cores": 13,
    "malformed": [
      [
        400,
        "error",
        "malformed_json"
      ],
      [
        400,
        "error",
        "malformed_json"
      ],
      [
        405,
        "error",
        "method_not_allowed"
      ],
      [
        404,
        "error",
        "unknown_path"
      ],
      [
        "error",
        "unknown_tool:unknown_tool"
      ],
      [
        "error",
        "unknown_core"
      ]
    ],
    "plan": {
      "at_most_one_active": true,
      "format": "organforge-capability-plan-v1",
      "goal": "solve exact unit conversion",
      "program_digest": "c7d24949cc581c78938bb11264c6728b4fff7bd533fe9a69839ee1b727f31cc4",
      "steps": [
        {
          "cores": [
            "z8_ledger",
            "z4_kv_arith",
            "ast_boolean",
            "bbh_boolean",
            "gsm8k_arith",
            "unit_convert",
            "date_arith",
            "json_query",
            "py_ast_eval",
            "regex_extract",
            "sql_query",
            "cidr_arith",
            "calendar_arith"
          ],
          "operation": "describe"
        },
        {
          "operation": "solve",
          "requires": "core_id + prompt"
        }
      ]
    },
    "replay": {
      "certificate": {
        "answer": "7.456454",
        "certified": true,
        "core_id": "unit_convert",
        "core_spec_sha256": "25f57ddba45d5cd88752215a7a0ba58282aa4cf44d0a408efd66202623b25d5c",
        "derivation_sha256": "cdb3992bd0507428aeb5dbe2e77090e64b87a7ff02c2f26700a3671b58e38528",
        "n_steps": 0,
        "reason": "exact_replay_certified",
        "verifier_ref": "organforge.grounding.exact_cores_extra.certify"
      },
      "checks": {
        "answer": true,
        "core_spec_hash": true,
        "derivation": true,
        "derivation_hash": true,
        "execution_path": true,
        "host_fingerprint": true,
        "program_digest": true,
        "selector": true
      },
      "reason": "receipt_verified",
      "status": "certified",
      "verified": true
    },
    "solve": {
      "cli": {
        "answer": "7.456454",
        "derivation": "from: km\nto: mi\nrule: 1000/1609.344\nvalue: 7.456454\nanswer: 7.456454",
        "receipt_sha256": "9403f61ebc66f40e4c47129eeec8df4182691ce794a06cda1feaacc16d555146",
        "status": "certified"
      },
      "http": {
        "answer": "7.456454",
        "derivation": "from: km\nto: mi\nrule: 1000/1609.344\nvalue: 7.456454\nanswer: 7.456454",
        "receipt_sha256": "9403f61ebc66f40e4c47129eeec8df4182691ce794a06cda1feaacc16d555146",
        "status": "certified"
      },
      "live_http": {
        "answer": "7.456454",
        "derivation": "from: km\nto: mi\nrule: 1000/1609.344\nvalue: 7.456454\nanswer: 7.456454",
        "receipt_sha256": "9403f61ebc66f40e4c47129eeec8df4182691ce794a06cda1feaacc16d555146",
        "status": "certified"
      },
      "sdk": {
        "answer": "7.456454",
        "derivation": "from: km\nto: mi\nrule: 1000/1609.344\nvalue: 7.456454\nanswer: 7.456454",
        "receipt_sha256": "9403f61ebc66f40e4c47129eeec8df4182691ce794a06cda1feaacc16d555146",
        "status": "certified"
      },
      "tool": {
        "answer": "7.456454",
        "derivation": "from: km\nto: mi\nrule: 1000/1609.344\nvalue: 7.456454\nanswer: 7.456454",
        "receipt_sha256": "9403f61ebc66f40e4c47129eeec8df4182691ce794a06cda1feaacc16d555146",
        "status": "certified"
      }
    },
    "tool_names": [
      "organforge_describe_capabilities",
      "organforge_replay_receipt",
      "organforge_solve",
      "organforge_verify"
    ],
    "verify_status": "certified"
  },
  "cost": {
    "cpu_only": true,
    "joules": null,
    "wall_time_s": 0.5417908409726806
  },
  "dag": {
    "answer": "{\"merge\":\"{\\\"add\\\":\\\"2026-12-27\\\",\\\"source\\\":\\\"2026-12-24\\\",\\\"sub\\\":\\\"2026-12-21\\\"}\",\"pick_range\":\"2026-12-27\",\"pick_regex\":\"2026-12-27\"}",
    "bounded_retry": {
      "failure_attempts": 3,
      "failure_bounded": true,
      "retries_over_bound_rejected": true
    },
    "branch_decisions": [
      {
        "chosen": "add",
        "matched_case": "add",
        "node": "pick_regex",
        "predicates": [
          {
            "case_output": "add",
            "input": "2026-12-27",
            "matched": true,
            "op": "regex",
            "predicate": {
              "op": "regex",
              "pattern": "^2026-12-",
              "transform": {
                "kind": "first_token"
              }
            },
            "transformed": "2026-12-27"
          }
        ],
        "source": "add",
        "value": "2026-12-27"
      },
      {
        "chosen": "add",
        "matched_case": "add",
        "node": "pick_range",
        "predicates": [
          {
            "case_output": "add",
            "input": "3",
            "matched": true,
            "op": "range",
            "predicate": {
              "op": "range",
              "range": [
                0,
                5
              ],
              "transform": {
                "kind": "strip"
              }
            },
            "transformed": "3"
          }
        ],
        "source": "days",
        "value": "3"
      }
    ],
    "outputs": {
      "merge": "{\"add\":\"2026-12-27\",\"source\":\"2026-12-24\",\"sub\":\"2026-12-21\"}",
      "pick_range": "2026-12-27",
      "pick_regex": "2026-12-27"
    },
    "receipt_sha256": "27879ae13f5c0e5b0f6550a2d631108d233757df21b578e9bb3946d303ba0237",
    "steps": 6,
    "validation": {
      "errors": [],
      "valid": true
    },
    "verify": {
      "checks": {
        "answer_matches": true,
        "decisions_match": true,
        "format": true,
        "receipt_sha256": true,
        "replay_solved": true,
        "spec_valid": true,
        "step_receipts_verified_offline": true,
        "steps_match": true
      },
      "reason": "dag_replay_verified",
      "verified": true
    }
  }
}
```
