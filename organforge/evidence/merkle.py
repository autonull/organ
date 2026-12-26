"""Pure-stdlib Merkle transparency-log helpers (TODO10 W2 T2).

Leaves are domain-separated SHA-256 hashes of canonical values; internal nodes
are domain-separated SHA-256 hashes of their children. Odd nodes are promoted
unchanged to the next level. Inclusion proofs are compact (O(log n)) sibling
path descriptions and verify offline with no database or third-party crypto.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

LEAF_PREFIX = b"\x00"
NODE_PREFIX = b"\x01"
EMPTY_ROOT = hashlib.sha256(b"organforge-merkle-empty-v1").hexdigest()


def _sha256_hex(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _canonical_bytes(value: Any) -> bytes:
    if isinstance(value, bytes):
        return value
    if isinstance(value, str):
        return value.encode("utf-8")
    return json.dumps(
        value, sort_keys=True, separators=(",", ":"), ensure_ascii=False
    ).encode("utf-8")


def hash_leaf(value: Any) -> str:
    """Domain-separated leaf hash for a raw value (hex digest)."""
    return _sha256_hex(LEAF_PREFIX + _canonical_bytes(value))


def hash_node(left: str, right: str) -> str:
    """Domain-separated internal-node hash from child digests."""
    return _sha256_hex(NODE_PREFIX + left.encode("ascii") + right.encode("ascii"))


def _levels(leaf_hashes: list[str]) -> list[list[str]]:
    if not leaf_hashes:
        return [[]]
    levels = [list(leaf_hashes)]
    current = list(leaf_hashes)
    while len(current) > 1:
        nxt: list[str] = []
        i = 0
        while i < len(current):
            if i + 1 < len(current):
                nxt.append(hash_node(current[i], current[i + 1]))
            else:
                nxt.append(current[i])
            i += 2
        levels.append(nxt)
        current = nxt
    return levels


def _finalize_root(raw_root: str, tree_size: int) -> str:
    material = b"\x02" + str(tree_size).encode("ascii") + raw_root.encode("ascii")
    return _sha256_hex(material)


def compute_root_from_leaf_hashes(leaf_hashes: list[str]) -> str:
    if not leaf_hashes:
        return EMPTY_ROOT
    return _finalize_root(_levels(leaf_hashes)[-1][0], len(leaf_hashes))


def root_for_values(values: list[Any]) -> str:
    return compute_root_from_leaf_hashes([hash_leaf(v) for v in values])


def compute_proof_from_leaf_hashes(
    leaf_hashes: list[str], index: int
) -> dict[str, Any]:
    if not leaf_hashes:
        raise ValueError("cannot build proof for an empty Merkle tree")
    if index < 0 or index >= len(leaf_hashes):
        raise IndexError(f"leaf index {index} out of range for {len(leaf_hashes)} leaves")
    levels = _levels(leaf_hashes)
    proof: list[dict[str, str]] = []
    idx = index
    for level in levels[:-1]:
        if idx % 2 == 0:
            if idx + 1 < len(level):
                proof.append({"side": "right", "hash": level[idx + 1]})
        else:
            proof.append({"side": "left", "hash": level[idx - 1]})
        idx //= 2
    return {
        "leaf_hash": leaf_hashes[index],
        "leaf_index": index,
        "tree_size": len(leaf_hashes),
        "root": _finalize_root(levels[-1][0], len(leaf_hashes)),
        "proof": proof,
    }


def proof_for_values(values: list[Any], index: int) -> dict[str, Any]:
    leaf_hashes = [hash_leaf(v) for v in values]
    doc = compute_proof_from_leaf_hashes(leaf_hashes, index)
    doc["leaf_value"] = values[index]
    return doc


def verify_proof(
    leaf_hash: str,
    proof: list[dict[str, Any]],
    root: str,
    leaf_index: int,
    tree_size: int,
) -> bool:
    """Verify an inclusion proof for *leaf_hash* in a tree of *tree_size* leaves."""
    if not isinstance(leaf_hash, str) or len(leaf_hash) != 64:
        return False
    if not isinstance(root, str) or len(root) != 64:
        return False
    if not isinstance(leaf_index, int) or not isinstance(tree_size, int):
        return False
    if tree_size <= 0 or leaf_index < 0 or leaf_index >= tree_size:
        return False
    if not isinstance(proof, list):
        return False
    current = leaf_hash
    idx = leaf_index
    size = tree_size
    cursor = 0
    while size > 1:
        if idx % 2 == 0:
            if idx + 1 < size:
                if cursor >= len(proof):
                    return False
                item = proof[cursor]
                cursor += 1
                if not isinstance(item, dict) or item.get("side") != "right":
                    return False
                sibling = item.get("hash")
                if not isinstance(sibling, str) or len(sibling) != 64:
                    return False
                current = hash_node(current, sibling)
        else:
            if cursor >= len(proof):
                return False
            item = proof[cursor]
            cursor += 1
            if not isinstance(item, dict) or item.get("side") != "left":
                return False
            sibling = item.get("hash")
            if not isinstance(sibling, str) or len(sibling) != 64:
                return False
            current = hash_node(sibling, current)
        idx //= 2
        size = (size + 1) // 2
    return cursor == len(proof) and _finalize_root(current, tree_size) == root


def verify_proof_document(doc: dict[str, Any], expected_leaf_value: Any | None = None) -> dict[str, Any]:
    """Verify a proof document produced by `proof_for_values`."""
    checks: dict[str, bool] = {}
    if not isinstance(doc, dict):
        return {"verified": False, "reason": "malformed_proof_document", "checks": {}}
    leaf_value = doc.get("leaf_value")
    leaf_hash = doc.get("leaf_hash")
    checks["leaf_value"] = expected_leaf_value is None or leaf_value == expected_leaf_value
    checks["leaf_hash"] = bool(
        isinstance(leaf_hash, str) and leaf_hash == hash_leaf(leaf_value)
    )
    checks["inclusion"] = bool(
        isinstance(leaf_hash, str)
        and isinstance(doc.get("root"), str)
        and isinstance(doc.get("proof"), list)
        and verify_proof(
            leaf_hash,
            doc["proof"],
            doc["root"],
            int(doc.get("leaf_index", -1)),
            int(doc.get("tree_size", 0)),
        )
    )
    verified = all(checks.values())
    return {
        "verified": verified,
        "reason": "merkle_proof_verified" if verified else "merkle_proof_invalid",
        "checks": checks,
    }


__all__ = [
    "EMPTY_ROOT", "compute_proof_from_leaf_hashes", "compute_root_from_leaf_hashes",
    "hash_leaf", "hash_node", "proof_for_values", "root_for_values",
    "verify_proof", "verify_proof_document",
]
