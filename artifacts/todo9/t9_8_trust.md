# TODO10 P3 — Semantic truth attacks + receipt-native serving: PASS

Sealed evidence: `artifacts/todo9/t9_8_trust/run.db`
(receipt from `tools/run_truth_attacks.py`).

## Semantic truth attacks (CPU + CPR socket)
`semantic_truth`: **373/373 detected**
(1.000), `0` invariant breaches.

| attack | attempts | detected |
|---|---|---|
| core_id_substitution | 10 | True |
| derivation_replay_swap | 10 | True |
| manifest_digest_mismatch | 3 | True |
| receipt_field_tamper | 50 | True |
| unauthorized_core_invocation | 300 | True |

Attacks: derivation replay swap, core-id substitution, receipt field tamper,
manifest digest mismatch, unauthorized core invocation via prompt injection
(300 prompts). The injection fooled the tiny selector
on `300` prompts, but the verifier rejected **100%**
(`0` certified unauthorized answers): the
trust boundary is the certificate, not the controller.

## Receipt-native serving
`organforge capability execute --derivation ... --receipt-out <db>` emits
`derivation_sha256`, `core_spec_sha256`, `host_fingerprint`, `manifest_sha256`,
`program_digest`, and `receipt_sha256`. Round-trip offline `organforge verify`:
fields_ok=True, hashes_ok=True,
offline_verify_ok=True, tamper_detected=True.

## Legacy truth suite
- receipt_tamper: 4/4 detected
- manifest_tamper: 3/3 detected
- slot_steering_and_evasion: passed=True
- distribution_shift_revert: passed=True
