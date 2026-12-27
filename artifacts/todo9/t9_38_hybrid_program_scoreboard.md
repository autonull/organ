# t9_38_hybrid_program_scoreboard

- **Verdict:** `PASS`
- **Format:** `organforge-t11-hybrid-program-scoreboard-v1`
- **Receipt SHA-256:** `b7a3bd61dc4067fdc0d175b27c0903e6a750092cfbe286a17547f7df925d4ea4`
- **Offline verify:** `True`

## Invariants

- `at_most_one_route_enforced`: `True`
- `base_mut_zero_and_revert`: `True`
- `controls_pass_or_hold_published`: `True`
- `exact_manifest_and_receipt_verify`: `True`
- `exact_outputs_per_answer_scope`: `True`
- `exact_panel_all_certified_correct`: `True`
- `legacy_v10_unchanged`: `True`
- `neural_all_statistical_only`: `True`
- `neural_never_certified`: `True`
- `neural_receipt_verifies`: `True`
- `offline_verify`: `False`
- `one_manifest_verifies`: `True`
- `statistical_public_gate`: `True`
- `zero_selector_false_fires`: `True`
- `zero_wrong_certified_answers`: `True`

## Evidence summary

```json
{
  "cost": {
    "device": "cuda",
    "joules": null,
    "runner_wall_time_s": 1.7900556679815054,
    "trainable_params": null,
    "wall_time_s": 168.24737215501955
  },
  "evidence_levels": {
    "adapter_contract": {
      "multiple_route_rejected": true,
      "routing_false_fires_200_neutral": 0,
      "skill_route_misses_20": 0
    },
    "exact_certified": {
      "accuracy": 1.0,
      "certification_scope": "per_answer",
      "correct": 23,
      "panel_n": 23,
      "results": [
        {
          "answer": "132",
          "certification_scope": "per_answer",
          "core_id": "z8_ledger",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_00_z8_ledger.json",
          "status": "certified"
        },
        {
          "answer": "137",
          "certification_scope": "per_answer",
          "core_id": "z8_ledger",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_01_z8_ledger.json",
          "status": "certified"
        },
        {
          "answer": "765.854400000",
          "certification_scope": "per_answer",
          "core_id": "z4_kv_arith",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_02_z4_kv_arith.json",
          "status": "certified"
        },
        {
          "answer": "102.488740000",
          "certification_scope": "per_answer",
          "core_id": "z4_kv_arith",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_03_z4_kv_arith.json",
          "status": "certified"
        },
        {
          "answer": "True",
          "certification_scope": "per_answer",
          "core_id": "ast_boolean",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_04_ast_boolean.json",
          "status": "certified"
        },
        {
          "answer": "False",
          "certification_scope": "per_answer",
          "core_id": "ast_boolean",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_05_ast_boolean.json",
          "status": "certified"
        },
        {
          "answer": "True",
          "certification_scope": "per_answer",
          "core_id": "bbh_boolean",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_06_bbh_boolean.json",
          "status": "certified"
        },
        {
          "answer": "True",
          "certification_scope": "per_answer",
          "core_id": "bbh_boolean",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_07_bbh_boolean.json",
          "status": "certified"
        },
        {
          "answer": "18",
          "certification_scope": "per_answer",
          "core_id": "gsm8k_arith",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_08_gsm8k_arith.json",
          "status": "certified"
        },
        {
          "answer": "3",
          "certification_scope": "per_answer",
          "core_id": "gsm8k_arith",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_09_gsm8k_arith.json",
          "status": "certified"
        },
        {
          "answer": "22920",
          "certification_scope": "per_answer",
          "core_id": "unit_convert",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_10_unit_convert.json",
          "status": "certified"
        },
        {
          "answer": "-272.15",
          "certification_scope": "per_answer",
          "core_id": "unit_convert",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_11_unit_convert.json",
          "status": "certified"
        },
        {
          "answer": "39",
          "certification_scope": "per_answer",
          "core_id": "date_arith",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_12_date_arith.json",
          "status": "certified"
        },
        {
          "answer": "2024-03-13",
          "certification_scope": "per_answer",
          "core_id": "date_arith",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_13_date_arith.json",
          "status": "certified"
        },
        {
          "answer": "486",
          "certification_scope": "per_answer",
          "core_id": "json_query",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_14_json_query.json",
          "status": "certified"
        },
        {
          "answer": "\"red\"",
          "certification_scope": "per_answer",
          "core_id": "json_query",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_15_json_query.json",
          "status": "certified"
        },
        {
          "answer": "5.5",
          "certification_scope": "per_answer",
          "core_id": "py_ast_eval",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_16_py_ast_eval.json",
          "status": "certified"
        },
        {
          "answer": "7",
          "certification_scope": "per_answer",
          "core_id": "py_ast_eval",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_17_py_ast_eval.json",
          "status": "certified"
        },
        {
          "answer": "-25,60,561,61,20000",
          "certification_scope": "per_answer",
          "core_id": "regex_extract",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_18_regex_extract.json",
          "status": "certified"
        },
        {
          "answer": "alpha,gamma,item",
          "certification_scope": "per_answer",
          "core_id": "regex_extract",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "receipt_19_regex_extract.json",
          "status": "certified"
        },
        {
          "answer": "[[7]]",
          "certification_scope": "per_answer",
          "core_id": "sql_query",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "fixed_extra",
          "status": "certified"
        },
        {
          "answer": "True",
          "certification_scope": "per_answer",
          "core_id": "cidr_arith",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "fixed_extra",
          "status": "certified"
        },
        {
          "answer": "2026-02-28",
          "certification_scope": "per_answer",
          "core_id": "calendar_arith",
          "evidence_level": "exact_certified",
          "ok": true,
          "source": "fixed_extra",
          "status": "certified"
        }
      ],
      "wrong_certified": 0
    },
    "statistical_skill": {
      "accuracy": {
        "base": 0.21875,
        "matched_lora": 0.3828125,
        "null": 0.21875,
        "organ": 0.625,
        "prompt_only": 0.203125,
        "sham": 0.171875
      },
      "certification_scope": "statistical_only",
      "controls": {
        "base": {
          "accuracy": 0.21875,
          "status": "MEASURED"
        },
        "matched_lora": {
          "accuracy": 0.3828125,
          "status": "MEASURED"
        },
        "null": {
          "accuracy": 0.21875,
          "status": "MEASURED"
        },
        "organ": {
          "accuracy": 0.625,
          "status": "MEASURED"
        },
        "prompt_only": {
          "accuracy": 0.203125,
          "status": "MEASURED"
        },
        "sham": {
          "accuracy": 0.171875,
          "status": "MEASURED"
        }
      },
      "mcnemar_exact_p": 0.0,
      "mislabeled": 0,
      "net_corrected": 52,
      "organ_minus_max_control": 0.2421875,
      "panel_n": 128,
      "proposal_envelopes_ok": 128,
      "receipt_failures": 0,
      "skill_id": "hf_public_agnews_instruct",
      "statistical_gate": true
    },
    "verify_repair": {
      "accuracy": 1.0,
      "candidates_rejected": 20,
      "n": 20,
      "repaired_correctly": 20
    }
  },
  "hybrid_downstream": {
    "note": "without_hybrid counts only base classification; statistical predictions are never counted as certified",
    "panel_n": 171,
    "with_hybrid_items": 123,
    "with_hybrid_success": 0.7192982456140351,
    "without_hybrid_items": 28,
    "without_hybrid_success": 0.16374269005847952
  }
}
```
