"""Portable trust anchors, key rotation/revocation, and external anchors (T9_42)."""
from __future__ import annotations

import base64
import copy
import json
from typing import Any

from organforge.capability.signing import (
    public_key_id, public_key_raw, sign_manifest, verify_manifest_signature,
)
from organforge.evidence import merkle
from organforge.grounding.cpr import sha256_canonical

TRUST_ROOT_FORMAT = "organforge-trust-root-v1"
ANCHOR_PROOF_FORMAT = "organforge-anchor-proof-v1"


def _key_doc(private_key: Any, *, status: str = "active", valid_from: int = 0,
             valid_until: int | None = None, rotation_epoch: int | None = None
             ) -> dict[str, Any]:
    pub = private_key.public_key()
    return {
        "key_id": public_key_id(pub),
        "public_key": base64.b64encode(public_key_raw(pub)).decode("ascii"),
        "status": status,
        "valid_from": valid_from,
        "valid_until": valid_until,
        "rotation_epoch": rotation_epoch,
    }


def build_trust_root(*, epoch: int, keys: list[dict[str, Any]],
                     revoked: list[str] | None = None,
                     retired: dict[str, int] | None = None) -> dict[str, Any]:
    revoked_set = set(revoked or [])
    retired_map = dict(retired or {})
    entries = []
    for key in copy.deepcopy(keys):
        kid = key["key_id"]
        if kid in revoked_set:
            key["status"] = "revoked"
        elif kid in retired_map and key.get("status") != "revoked":
            key["status"] = "rotated"
            key["rotation_epoch"] = retired_map[kid]
        entries.append(key)
    root: dict[str, Any] = {
        "format": TRUST_ROOT_FORMAT,
        "epoch": int(epoch),
        "keys": entries,
    }
    root["snapshot_sha256"] = sha256_canonical(root)
    return root


def verify_with_trust_root(program: Any, signature_doc: dict[str, Any],
                           trust_root: dict[str, Any], *,
                           at_epoch: int | None = None) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    checks["root_format"] = trust_root.get("format") == TRUST_ROOT_FORMAT
    root_payload = {k: v for k, v in trust_root.items() if k != "snapshot_sha256"}
    checks["root_digest"] = (
        trust_root.get("snapshot_sha256") == sha256_canonical(root_payload)
    )
    kid = signature_doc.get("key_id")
    entry = next(
        (k for k in trust_root.get("keys", []) if k.get("key_id") == kid), None
    )
    checks["key_present"] = entry is not None
    checks["key_not_revoked"] = entry is not None and entry.get("status") != "revoked"
    epoch = trust_root.get("epoch", 0) if at_epoch is None else int(at_epoch)
    if entry is not None:
        checks["epoch_in_range"] = (
            int(entry.get("valid_from", 0)) <= epoch
            and (entry.get("valid_until") is None
                 or epoch <= int(entry["valid_until"]))
        )
        if entry.get("status") == "rotated":
            rot = entry.get("rotation_epoch")
            checks["rotated_key_historical"] = rot is None or epoch < int(rot)
        else:
            checks["rotated_key_historical"] = True
        try:
            pub = entry["public_key"]
            res = verify_manifest_signature(program, signature_doc, pub)
            checks["signature_valid"] = bool(res["verified"])
        except Exception:
            checks["signature_valid"] = False
    else:
        checks["epoch_in_range"] = False
        checks["rotated_key_historical"] = False
        checks["signature_valid"] = False
    return {
        "verified": all(checks.values()),
        "checks": checks,
        "key_id": kid,
        "epoch": epoch,
        "reason": "trust_verified" if all(checks.values()) else "trust_rejected",
    }


class AnchorLog:
    """Simulated external transparency-log adapter (offline verifiable)."""

    def __init__(self, name: str):
        self.name = name
        self.values: list[Any] = []
        self.roots: list[str] = []

    def append(self, value: Any) -> dict[str, Any]:
        self.values.append(value)
        root = merkle.root_for_values(self.values)
        self.roots.append(root)
        return self.proof(len(self.values) - 1)

    def proof(self, index: int) -> dict[str, Any]:
        if not (0 <= index < len(self.values)):
            raise IndexError("anchor_index_out_of_range")
        doc = merkle.proof_for_values(self.values, index)
        return {
            "format": ANCHOR_PROOF_FORMAT,
            "anchor_name": self.name,
            "log_index": index,
            "tree_size": len(self.values),
            "root": doc.get("root"),
            "proof": doc,
        }


def verify_anchor_proof(proof_doc: dict[str, Any], *,
                        expected_root: str | None = None) -> dict[str, Any]:
    checks: dict[str, bool] = {}
    checks["format"] = proof_doc.get("format") == ANCHOR_PROOF_FORMAT
    inner = proof_doc.get("proof") if isinstance(proof_doc, dict) else None
    if not isinstance(inner, dict):
        return {"verified": False, "checks": {"format": checks["format"]},
                "reason": "malformed_proof"}
    checks["root_matches"] = (
        expected_root is None or proof_doc.get("root") == expected_root
    )
    res = merkle.verify_proof_document(inner)
    checks["merkle_proof"] = bool(res.get("verified"))
    checks["tree_size"] = int(proof_doc.get("tree_size", 0)) >= 1
    return {
        "verified": all(checks.values()),
        "checks": checks,
        "root": proof_doc.get("root"),
        "reason": "anchor_verified" if all(checks.values()) else "anchor_invalid",
    }


class WitnessNetwork:
    """Simulated gossip/witness layer with equivocation + rollback checks."""

    def __init__(self, anchors: list[AnchorLog]):
        self.anchors = {a.name: a for a in anchors}
        self.seen: dict[str, dict[int, str]] = {a.name: {} for a in anchors}
        self.max_index: dict[str, int] = {a.name: -1 for a in anchors}
        self.alerts: list[dict[str, Any]] = []

    def observe(self, anchor_name: str, index: int, root: str) -> dict[str, Any]:
        seen = self.seen.setdefault(anchor_name, {})
        if anchor_name in self.max_index and index < self.max_index[anchor_name]:
            alert = {"kind": "rollback", "anchor": anchor_name,
                     "index": index, "max_index": self.max_index[anchor_name]}
            self.alerts.append(alert)
            return {"accepted": False, **alert}
        if index in seen and seen[index] != root:
            alert = {"kind": "equivocation", "anchor": anchor_name,
                     "index": index, "old_root": seen[index], "new_root": root}
            self.alerts.append(alert)
            return {"accepted": False, **alert}
        seen[index] = root
        self.max_index[anchor_name] = max(self.max_index.get(anchor_name, -1), index)
        return {"accepted": True, "anchor": anchor_name, "index": index,
                "root": root}

    def quorum(self, root: str, *, min_witnesses: int = 2) -> dict[str, Any]:
        matches = [
            name for name, logs in self.seen.items()
            if any(v == root for v in logs.values())
        ]
        return {
            "root": root, "witnesses": sorted(matches),
            "count": len(matches), "quorum": len(matches) >= min_witnesses,
        }


__all__ = [
    "ANCHOR_PROOF_FORMAT", "AnchorLog", "TRUST_ROOT_FORMAT", "WitnessNetwork",
    "build_trust_root", "verify_anchor_proof", "verify_with_trust_root",
]
