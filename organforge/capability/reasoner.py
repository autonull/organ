"""Reasoner/verifier integration harness (TODO10 W14 T9_37).

Provides manifest-driven delegate/verify/describe operations plus offline
trace aggregation with domain-separated Merkle roots. All verification stays
pure stdlib; no reasoner output is accepted without an exact core certificate.
"""

from __future__ import annotations

from typing import Any

from organforge.capability.runtime import CoreRuntime, describe_capabilities
from organforge.evidence.merkle import (
    compute_root_from_leaf_hashes, hash_leaf, proof_for_values, verify_proof,
)
from organforge.grounding.cpr import sha256_canonical

TRACE_DOMAIN = "organforge-reasoner-trace-v1"
TRACE_PROOF_FORMAT = "organforge-reasoner-trace-proof-v1"


def _trace_value(entry: dict[str, Any]) -> dict[str, Any]:
    return {"domain": TRACE_DOMAIN, "entry": entry}


def aggregate_trace(
    entries: list[dict[str, Any]],
    *,
    final_answer_index: int | None = None,
) -> dict[str, Any]:
    """Aggregate trace entries into a domain-separated Merkle proof bundle."""
    if not isinstance(entries, list) or not entries:
        raise ValueError("trace requires at least one entry")
    clean = [dict(entry) for entry in entries]
    values = [_trace_value(entry) for entry in clean]
    leaf_hashes = [hash_leaf(value) for value in values]
    root = compute_root_from_leaf_hashes(leaf_hashes)
    proofs: list[dict[str, Any]] = []
    for index in range(len(clean)):
        doc = proof_for_values(values, index)
        proofs.append({
            "index": index,
            "leaf_hash": doc["leaf_hash"],
            "proof": doc["proof"],
        })
    bundle: dict[str, Any] = {
        "format": TRACE_PROOF_FORMAT,
        "domain": TRACE_DOMAIN,
        "tree_size": len(clean),
        "root": root,
        "entries": clean,
        "proofs": proofs,
        "final_answer_index": final_answer_index,
    }
    bundle["bundle_sha256"] = sha256_canonical(bundle)
    return bundle


def verify_trace_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    """Offline-verify a trace proof bundle and every inclusion proof."""
    checks: dict[str, bool] = {}
    if not isinstance(bundle, dict):
        return {"verified": False, "reason": "malformed_trace_bundle", "checks": checks}
    checks["format"] = bundle.get("format") == TRACE_PROOF_FORMAT
    checks["domain"] = bundle.get("domain") == TRACE_DOMAIN
    entries = bundle.get("entries")
    proofs = bundle.get("proofs")
    tree_size = bundle.get("tree_size")
    root = bundle.get("root")
    checks["entries"] = isinstance(entries, list) and len(entries) > 0
    checks["tree_size"] = (
        isinstance(tree_size, int) and not isinstance(tree_size, bool)
        and isinstance(entries, list) and tree_size == len(entries)
    )
    checks["proofs_count"] = (
        isinstance(proofs, list) and isinstance(entries, list)
        and len(proofs) == len(entries)
    )
    if not all(checks.values()):
        return {"verified": False, "reason": "trace_bundle_invalid", "checks": checks}
    values = [_trace_value(entry) for entry in entries]
    leaf_hashes = [hash_leaf(value) for value in values]
    checks["root"] = root == compute_root_from_leaf_hashes(leaf_hashes)
    for index, doc in enumerate(proofs):
        ok_shape = isinstance(doc, dict) and doc.get("index") == index
        leaf_hash = doc.get("leaf_hash") if isinstance(doc, dict) else None
        proof = doc.get("proof") if isinstance(doc, dict) else None
        checks[f"entry_{index}_shape"] = ok_shape
        checks[f"entry_{index}_leaf"] = leaf_hash == leaf_hashes[index]
        checks[f"entry_{index}_inclusion"] = bool(
            isinstance(leaf_hash, str) and isinstance(proof, list)
            and verify_proof(leaf_hash, proof, str(root), index, tree_size)
        )
    final_index = bundle.get("final_answer_index")
    checks["final_answer_index"] = bool(
        final_index is None
        or (isinstance(final_index, int) and not isinstance(final_index, bool)
            and 0 <= final_index < len(entries))
    )
    payload = {k: v for k, v in bundle.items() if k != "bundle_sha256"}
    checks["bundle_sha256"] = bundle.get("bundle_sha256") == sha256_canonical(payload)
    verified = all(checks.values())
    return {
        "verified": verified,
        "reason": "trace_bundle_verified" if verified else "trace_bundle_tampered",
        "checks": checks,
    }


class ReasonerLoop:
    """Reasoner-facing delegate/verify/describe/replay operations."""

    def __init__(self, program: Any):
        self.program = program
        self.runtime = CoreRuntime(program)

    def describe(self) -> dict[str, Any]:
        return describe_capabilities(self.program)

    def solve(self, prompt: str, *, core_id: str, **kwargs: Any) -> dict[str, Any]:
        return self.runtime.solve(prompt, core_id=core_id, **kwargs)

    def verify(self, candidate: Any, *, prompt: str, core_id: str,
               **kwargs: Any) -> dict[str, Any]:
        return self.runtime.verify_candidate(
            candidate, prompt=prompt, core_id=core_id, **kwargs
        )

    def replay_receipt(self, receipt: dict[str, Any], **kwargs: Any) -> dict[str, Any]:
        return self.runtime.replay_receipt(receipt, **kwargs)


__all__ = [
    "ReasonerLoop", "TRACE_DOMAIN", "TRACE_PROOF_FORMAT",
    "aggregate_trace", "verify_trace_bundle",
]
