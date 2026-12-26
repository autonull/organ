# TODO10 W2 T2 — Merkle transparency receipts: PASS
Sealed evidence: `artifacts/todo9/t9_19_merkle_receipts/run.db`
(receipt `56d92bd4fa04a685ffe6666411a1c65ddaedf922495da4e3744c804faf475b65`), `receipts/*.json`, `workspace/db.sqlite`,
`per_receipt.jsonl`. Source manifest: `artifacts/todo9/t9_16_ops_cores/control_program_manifest.json`
(`program_digest=e11e91a65361dc472e226bce9c735f5597690365127b37c119291f1417514474`).

`EventLog` now exposes Merkle roots and inclusion proofs over event hashes;
the receipt store persists Merkle root anchors and inclusion proofs over
receipt digests. `organforge verify <receipt.json>` checks the embedded
inclusion proof offline with no database. The standalone receipt binds its
content to the workspace event payload, recomputes the event hash, and proves
that hash is included in the sealed event-log Merkle root.
| metric | value |
|---|---|
| receipts exported / cores represented | 24 / 12 |
| max tree size / max proof length | 24 / 4 |
| event-log Merkle root | `0a43a6d6b2d2c70fe6dba698dbb8fc0aef5f7ec497703388b8bf0fdb2bcea9ea` |
| receipt-store Merkle root | `a5e54543f5d8a4bd2b725919d0020d2ad526ec8813d59ae0d846b05ada3c2f87` |
| all inclusion proofs verify | True |
| all receipts verify offline with no DB | True |
| event-log proofs verify | True |
| workspace DB offline verify | True |
| tamper rejection | 11 / 11 |
## Tamper suite

| field | value |
|---|---|
| leaf_hash_tamper | True |
| leaf_index_tamper | True |
| merkle_swap | True |
| payload_binding_tamper | True |
| payload_tamper | True |
| prev_hash_tamper | True |
| proof_hash_tamper | True |
| proof_side_tamper | True |
| proof_truncate | True |
| root_tamper | True |
| tree_size_tamper | True |
Invariants: 
| field | value |
|---|---|
| all_certified | True |
| all_exported | True |
| all_merkle_proofs_present_and_valid | True |
| all_offline_verified_no_db | True |
| event_log_merkle_proofs_verify | True |
| receipt_store_merkle_root_recorded | True |
| tamper_detection_100pct | True |
| workspace_db_offline_verify | True |
