# TODO10 N4 — Standalone third-party receipt verification: PASS

Sealed evidence: `artifacts/todo9/t9_12_standalone_receipts/run.db`
(receipt `e63404981b34ea3dfe1abdea48e91bf693f7079f999ba3aa0d4155ed2fa31b37`), `receipts/*.json`, `per_receipt.jsonl`.

`organforge verify <receipt.json>` now verifies a single self-contained
receipt with pure stdlib and **no database**: it checks `receipt_sha256` over
the canonical payload, replays the exact-core derivation, and verifies
`derivation_sha256`, `core_spec_sha256`, `host_fingerprint`, `program_digest`,
and `answer`.

| metric | value |
|---|---|
| exported receipts | 20 across 10 cores |
| all certified | True |
| all offline-verified with no DB | True |
| tamper detection | 
| field | value |
|---|---|
| answer_change | True |
| core_spec_hash | True |
| derivation_hash | True |
| derivation_swap | True |
| host_fingerprint | True |
| prompt_swap | True | |
| program_digest | `3fb17420ba82c500c488e2ff72ebc6834d1781a7f24237d85eeadfa00db6e76a` |
| host_fingerprint | `c84c5aed3b7ee625f58b434b7a7a07083c1c8ae1d8a9a9c8adc9d068242562a0` |
