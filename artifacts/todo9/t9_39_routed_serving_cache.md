# t9_39_routed_serving_cache

- **Verdict:** `PASS`
- **Format:** `organforge-t11-routed-serving-cache-v1`
- **Receipt SHA-256:** `159b285d7540c66060e2f1de47dc8ba030f4960c5f249b1d895c904ec6fb61af`
- **Offline verify:** `True`

## Invariants

- `base_mut_zero`: `True`
- `cache_free_offline_verify`: `True`
- `cache_hits_byte_equivalent`: `True`
- `cache_latency_improvement`: `True`
- `calendar_arith_routed_and_served`: `True`
- `heldout_exact_all_certified`: `True`
- `invalidation_proven`: `True`
- `legacy_12core_manifest_unchanged`: `True`
- `robustness_no_wrong`: `True`
- `signing_order_verified`: `True`
- `stale_cache_rejected`: `True`
- `tampered_cache_rejected`: `True`
- `wrong_key_rejected`: `True`
- `zero_selector_false_fires`: `True`
- `zero_wrong_certified`: `True`
- `zero_wrong_reuse`: `True`

## Evidence summary

```json
{
  "cache": {
    "cached_mean_s": 0.000665399282782649,
    "cached_time_s": 0.03992395696695894,
    "checks": {
      "byte_equivalent": 60,
      "hits": 60,
      "invalidated": 1,
      "stale_rejected": 1,
      "tampered_rejected": 1,
      "wrong_key_rejected": 1,
      "wrong_reuse": 0
    },
    "entries_exercised": 60,
    "latency_improvement": true,
    "telemetry": {
      "hit_rate": 0.9836065573770492,
      "hits": 60,
      "invalidations": 1,
      "lookup_time_s": 0.04162194317905232,
      "misses": 1,
      "rejected": 2,
      "stale": 1,
      "store_time_s": 0.04061793419532478,
      "stores": 60
    },
    "uncached_mean_s": 0.0011730338312470568,
    "uncached_time_s": 0.0762471990310587
  },
  "cost": {
    "cache_cpu_only": true,
    "device": "cuda",
    "joules": null,
    "wall_time_s": 24.405336217023432
  },
  "heldout": {
    "by_core": {
      "ast_boolean": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "bbh_boolean": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "calendar_arith": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "cidr_arith": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "date_arith": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "gsm8k_arith": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "json_query": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "py_ast_eval": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "regex_extract": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "sql_query": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "unit_convert": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "z4_kv_arith": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      },
      "z8_ledger": {
        "certified": 20,
        "n": 20,
        "selector_hits": 20
      }
    },
    "calendar_n": 20,
    "calendar_selector": "S",
    "calendar_served": 20,
    "certified": 260,
    "coverage": 1.0,
    "n": 260,
    "selector_hits": 260,
    "wrong_certified": 0
  },
  "robustness": {
    "noise": {
      "certified": 50,
      "n": 52,
      "selector_hits": 50,
      "wrong_certified": 0
    },
    "paraphrase": {
      "certified": 50,
      "n": 52,
      "selector_hits": 50,
      "wrong_certified": 0
    }
  }
}
```
