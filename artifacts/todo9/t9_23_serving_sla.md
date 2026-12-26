# TODO10 W3 E4+E5 — Measured serving latency and batch efficiency: PASS
Sealed evidence: `artifacts/todo9/t9_23_serving_sla/run.db`
(receipt `4a0afd7c33578a266c144aef5f64be56230942d8b05d1ad41f9a96c400a239bd`), `serve_workspace/db.sqlite`,
`per_item.jsonl`, `cli_receipts/`, `cli_pipeline_receipts/`.
Source manifest: `artifacts/todo9/t9_17_pipeline_planner/control_program_manifest.json` (`program_digest=c205e778de59943c914f9d7fc51845b9cd8516f860f3c20ac62a19c5c68c93f9`).
The serving path is host-free (exact cores only); host fingerprints in the
manifest and receipts are unchanged (`host_loaded = False`).
| path | n | p50 ms | p95 ms | p99 ms |
|---|---|---|---|---|
| cli_pipeline_plan | 6 | 2173.052112 | 2897.214227 | 2897.214227 |
| cli_serve | 12 | 1961.281604 | 2024.754177 | 2024.754177 |
| offline_verify_pipeline_receipt | 30 | 0.239171 | 0.366011 | 0.396192 |
| offline_verify_served_receipt | 120 | 0.1572 | 0.492712 | 0.681032 |
| runtime_pipeline_batch_amortized | 30 | 0.385885 | 0.385885 | 0.385885 |
| runtime_pipeline_sequential | 30 | 0.346351 | 0.887313 | 2.337887 |
| runtime_serve | 120 | 6.894721 | 10.295681 | 13.13591 |
- Batched pipeline call: 30 authorized pipelines in
  `0.011577 s` total; outcomes equal sequential =
  **True**, exact receipts equal sequential =
  True, batched amortized p50 vs CLI
  pipeline plan p50 speedup = 5631.346×.
- Soundness unchanged: all 120 runtime-served and
  12 CLI-served receipts certify the correct
  answer with 0 wrong certified; all 30 pipeline
  receipts and 6 CLI pipeline receipts verify
  offline. The runtime workspace DB verifies offline.
- Invariants: 
| field | value |
|---|---|
| base_mut_zero_where_host_used | True |
| batch_outcomes_equal_sequential | True |
| cli_pipeline_all_certified_verified | True |
| cli_serve_all_certified_zero_wrong | True |
| cli_serve_standalone_verified | True |
| pipeline_batch_all_certified_verified | True |
| pipeline_sequential_all_certified_verified | True |
| serve_all_certified_zero_wrong | True |
| serve_receipts_offline_verified | True |
| sla_measured_all_paths | True |
| source_manifest_integrity | True |
| workspace_db_offline_verify | True |
