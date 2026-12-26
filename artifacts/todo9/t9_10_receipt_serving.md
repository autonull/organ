# TODO10 N2 — Receipt-native runtime serving: PASS

Sealed evidence: `artifacts/todo9/t9_10_receipt_serving/workspace/db.sqlite`
and `run.db` (receipt `3bed5aa09a52b97a1256d114f54dce30023526f6b52a6582d03980af0d252eb8`), `per_receipt.jsonl`.
Program: `organforge-cpr-v10-robust`, `program_digest=dfc11b6b5299edde255247adc7f5341304bd82ad838f1bada661d149f46b3d86`.

`WorkbenchService.serve_certified` and `organforge capability serve` now issue
certified answers through the runtime workspace event log, binding:
`derivation_sha256`, `core_spec_sha256`, `host_fingerprint`, `program_digest`,
`payload_sha256`, and sealed `receipt_sha256`.

## Sealed metrics

| field | value |
|---|---|
| served receipts | 40 |
| all_receipts_have_hashes | True |
| all_receipts_certified | True |
| all_receipts_offline_verified | True |
| workspace_db_offline_verify | True |
| tamper_detection | {'event_payload': True, 'receipt_sha256': True, 'receipt_verdict': True} |
| cli_serve_path_ok | True |
| negative_derivation_rejected | True |
| host_fingerprint | c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0 |

`verify_receipts_table` now also checks the `verdict` and `manifest_hash`
columns against the sealed payload, closing column-only tampering.
