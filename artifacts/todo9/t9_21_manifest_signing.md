# TODO10 W2 T3 — Manifest signing provenance: PASS
Sealed evidence: `artifacts/todo9/t9_21_manifest_signing/run.db`
(receipt `876e84c95472c7eea008682619e5a32f21dc59952e4e7bf12148ad3aeb3a0a70`), `workspace/db.sqlite`,
`manifest_signature.json`, `public_key.pem`.
Source manifest: `artifacts/todo9/t9_16_ops_cores/control_program_manifest.json` (`program_digest=e11e91a65361dc472e226bce9c735f5597690365127b37c119291f1417514474`).
Detached signatures use the audited `cryptography` dependency
(Ed25519); the verifier pins the public key. Serving verifies the
signature over `program_digest` before certifying and refuses unsigned or
invalid manifests when policy requires a signature.
| metric | value |
|---|---|
| algorithm / key id | Ed25519 / `17d004c0766810b93843b727f43f08e18d36314dc579cb8acabda64b7b2e637f` |
| pinned public key | True |
| signed serve receipts across 12 cores | 12 |
| valid signature verified | True |
| wrong key rejected | True |
| tampered digest rejected | True |
| tampered manifest rejected | True |
| tampered signature rejected | True |
| tampered public key rejected | True |
| serving refuses unsigned/invalid when required | True |
| CLI sign/verify/serve checks | True / True / True |
| workspace DB offline verify | True |
| wall time (CPU) | 12.594 s |
## Refusal policy checks

| field | value |
|---|---|
| no_receipt_written_on_refusal | True |
| tampered_signature | True |
| unsigned | True |
| wrong_key | True |
Invariants: 
| field | value |
|---|---|
| cli_serve_accepts_signed | True |
| cli_serve_refuses_unsigned_when_required | True |
| cli_sign_matches | True |
| cli_verify_accepts_valid_signature | True |
| cli_verify_refuses_missing_when_required | True |
| crypto_dependency_available | True |
| serving_refuses_unsigned_or_invalid_when_required | True |
| signed_serve_all_12_cores | True |
| tampered_digest_rejected | True |
| tampered_manifest_rejected | True |
| tampered_public_key_rejected | True |
| tampered_signature_rejected | True |
| valid_signature_verified | True |
| workspace_db_offline_verify | True |
| wrong_key_rejected | True |
