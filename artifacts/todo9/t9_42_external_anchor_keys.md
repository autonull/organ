# t9_42_external_anchor_keys

- **Verdict:** `PASS`
- **Format:** `organforge-t11-external-anchor-keys-v1`
- **Receipt SHA-256:** `014b2bc66e3cc554ad9a68075982cd159ef986911c71f9589899a729ab940f38`
- **Offline verify:** `True`

## Invariants

- `equivocation_rejected`: `True`
- `expired_rotated_key_rejected`: `True`
- `gossip_quorum_met`: `True`
- `new_key_verifies_current`: `True`
- `offline_anchor_proofs_verify`: `True`
- `revoked_key_rejected`: `True`
- `rollback_rejected`: `True`
- `rotated_key_verifies_old_receipt`: `True`
- `tampered_anchor_proof_rejected`: `True`
- `tampered_trust_root_rejected`: `True`
- `wrong_anchor_root_rejected`: `True`
- `wrong_key_rejected`: `True`

## Evidence summary

```json
{
  "anchors": {
    "alerts": [
      {
        "anchor": "anchor-a",
        "index": 0,
        "kind": "equivocation",
        "new_root": "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
        "old_root": "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe"
      },
      {
        "anchor": "anchor-a",
        "index": 0,
        "kind": "rollback",
        "max_index": 1
      }
    ],
    "equivocation": {
      "accepted": false,
      "anchor": "anchor-a",
      "index": 0,
      "kind": "equivocation",
      "new_root": "ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff",
      "old_root": "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe"
    },
    "n_anchors": 3,
    "observations": [
      {
        "accepted": true,
        "anchor": "anchor-a",
        "index": 0,
        "root": "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe"
      },
      {
        "accepted": true,
        "anchor": "anchor-b",
        "index": 0,
        "root": "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe"
      },
      {
        "accepted": true,
        "anchor": "witness-c",
        "index": 0,
        "root": "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe"
      }
    ],
    "proof_verification": [
      {
        "checks": {
          "format": true,
          "merkle_proof": true,
          "root_matches": true,
          "tree_size": true
        },
        "reason": "anchor_verified",
        "root": "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe",
        "verified": true
      },
      {
        "checks": {
          "format": true,
          "merkle_proof": true,
          "root_matches": true,
          "tree_size": true
        },
        "reason": "anchor_verified",
        "root": "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe",
        "verified": true
      },
      {
        "checks": {
          "format": true,
          "merkle_proof": true,
          "root_matches": true,
          "tree_size": true
        },
        "reason": "anchor_verified",
        "root": "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe",
        "verified": true
      }
    ],
    "quorum": {
      "count": 3,
      "quorum": true,
      "root": "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe",
      "witnesses": [
        "anchor-a",
        "anchor-b",
        "witness-c"
      ]
    },
    "rollback": {
      "accepted": false,
      "anchor": "anchor-a",
      "index": 0,
      "kind": "rollback",
      "max_index": 1
    },
    "roots": [
      "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe",
      "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe",
      "9d980c0657ab04ec19d683ffaa3890747803c98cafe3eab2e078bea8196a3ffe"
    ],
    "tampered_proof_rejected": true,
    "wrong_root_rejected": true
  },
  "cost": {
    "cpu_only": true,
    "joules": null,
    "wall_time_s": 0.01998868497321382
  }
}
```
