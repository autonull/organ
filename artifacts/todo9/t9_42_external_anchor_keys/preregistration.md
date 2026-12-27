# T9_42 pre-registration — portable trust: external anchors + keys

- Signing-key rotation/revocation with trust-root snapshots;
  rotated keys verify old receipts, revoked/expired/wrong rejected.
- Anchor/gossip/witness adapters with inclusion proofs, equivocation
  and rollback rejection; offline self-contained verification remains
  authoritative (no DB/network).
