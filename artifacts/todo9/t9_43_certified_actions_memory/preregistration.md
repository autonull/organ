# T9_43 pre-registration — certified actions + memory provenance

- Proof-carrying policy-bound action gateway wrapping a bounded
  sandbox write surface; no side effect without verified bound receipt.
- Policy scope, expiry, revocation, idempotency/exactly-once retry,
  replay/action-swap rejection.
- Memory entries with proposed/certified/revoked provenance and trace
  roots; T5-2-style malicious input fuzz integrated.
