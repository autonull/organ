"""Detached Ed25519 signatures for control-program manifests (TODO10 W2 T3).

Uses the audited `cryptography` package only (no hand-rolled primitives). A
detached signature JSON binds a manifest's host-agnostic `program_digest`; the
public key is pinned by the verifier. Serving can require a valid signature.
"""

from __future__ import annotations

import base64
import hashlib
import json
from pathlib import Path
from typing import Any

SIGNATURE_FORMAT = "organforge-manifest-signature-v1"
SIGNATURE_ALGORITHM = "Ed25519"
SIGNATURE_CONTEXT = b"organforge-control-program-manifest-v1\x00"


def _crypto():
    try:
        from cryptography.exceptions import InvalidSignature
        from cryptography.hazmat.primitives import serialization
        from cryptography.hazmat.primitives.asymmetric.ed25519 import (
            Ed25519PrivateKey, Ed25519PublicKey,
        )
    except ImportError as exc:  # pragma: no cover - dependency absent
        raise RuntimeError(
            "manifest signing requires the audited 'cryptography' dependency"
        ) from exc
    return {
        "InvalidSignature": InvalidSignature,
        "serialization": serialization,
        "Ed25519PrivateKey": Ed25519PrivateKey,
        "Ed25519PublicKey": Ed25519PublicKey,
    }


def _program_digest(program_or_digest: Any) -> str:
    if hasattr(program_or_digest, "program_digest"):
        return str(program_or_digest.program_digest())
    return str(program_or_digest)


def generate_keypair() -> tuple[Any, Any]:
    c = _crypto()
    private_key = c["Ed25519PrivateKey"].generate()
    return private_key, private_key.public_key()


def private_key_from_seed(seed: bytes) -> Any:
    if len(seed) != 32:
        raise ValueError("Ed25519 private seed must be 32 bytes")
    c = _crypto()
    return c["Ed25519PrivateKey"].from_private_bytes(seed)


def save_private_key(key: Any, path: str | Path) -> Path:
    c = _crypto()
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(key.private_bytes(
        encoding=c["serialization"].Encoding.PEM,
        format=c["serialization"].PrivateFormat.PKCS8,
        encryption_algorithm=c["serialization"].NoEncryption(),
    ))
    return out


def save_public_key(key: Any, path: str | Path) -> Path:
    c = _crypto()
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_bytes(key.public_bytes(
        encoding=c["serialization"].Encoding.PEM,
        format=c["serialization"].PublicFormat.SubjectPublicKeyInfo,
    ))
    return out


def load_private_key(path: str | Path) -> Any:
    c = _crypto()
    return c["serialization"].load_pem_private_key(
        Path(path).read_bytes(), password=None
    )


def load_public_key(path: str | Path) -> Any:
    c = _crypto()
    return c["serialization"].load_pem_public_key(Path(path).read_bytes())


def public_key_raw(public_key: Any) -> bytes:
    c = _crypto()
    return public_key.public_bytes(
        encoding=c["serialization"].Encoding.Raw,
        format=c["serialization"].PublicFormat.Raw,
    )


def public_key_id(public_key: Any) -> str:
    return hashlib.sha256(public_key_raw(public_key)).hexdigest()


def sign_manifest(program_or_digest: Any, private_key: Any) -> dict[str, Any]:
    c = _crypto()
    digest = _program_digest(program_or_digest)
    public_key = private_key.public_key()
    message = SIGNATURE_CONTEXT + digest.encode("ascii")
    signature = private_key.sign(message)
    return {
        "format": SIGNATURE_FORMAT,
        "algorithm": SIGNATURE_ALGORITHM,
        "program_id": getattr(program_or_digest, "program_id", None),
        "program_digest": digest,
        "key_id": public_key_id(public_key),
        "public_key": base64.b64encode(public_key_raw(public_key)).decode("ascii"),
        "signature": base64.b64encode(signature).decode("ascii"),
    }


def save_signature(document: dict[str, Any], path: str | Path) -> Path:
    out = Path(path)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(document, indent=2, sort_keys=True) + "\n",
                   encoding="utf-8")
    return out


def load_signature(path: str | Path) -> dict[str, Any]:
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    if not isinstance(raw, dict):
        raise ValueError("manifest signature document must be a JSON object")
    return raw


def _coerce_public_key(public_key: Any) -> Any:
    c = _crypto()
    if public_key is None:
        return None
    if isinstance(public_key, (str, Path)):
        path = Path(public_key)
        if path.exists():
            return load_public_key(path)
        try:
            raw = base64.b64decode(str(public_key))
            return c["Ed25519PublicKey"].from_public_bytes(raw)
        except Exception as exc:  # noqa: BLE001
            raise ValueError(f"cannot parse public key: {public_key!r}") from exc
    return public_key


def verify_manifest_signature(
    program_or_digest: Any,
    signature_doc: dict[str, Any],
    public_key: Any | None = None,
) -> dict[str, Any]:
    """Verify a detached Ed25519 signature over a manifest's program_digest.

    If *public_key* is provided, it is pinned: a signature made by a different
    key is rejected. If omitted, the embedded public key is used.
    """
    c = _crypto()
    digest = _program_digest(program_or_digest)
    checks: dict[str, bool] = {}
    if not isinstance(signature_doc, dict):
        return {"verified": False, "reason": "malformed_signature_document",
                "checks": {}, "key_id": None, "program_digest": digest}
    checks["format"] = signature_doc.get("format") == SIGNATURE_FORMAT
    checks["algorithm"] = signature_doc.get("algorithm") == SIGNATURE_ALGORITHM
    checks["program_digest"] = signature_doc.get("program_digest") == digest
    if hasattr(program_or_digest, "program_id"):
        checks["program_id"] = (
            signature_doc.get("program_id") in (None, program_or_digest.program_id)
        )
    try:
        embedded_raw = base64.b64decode(str(signature_doc.get("public_key", "")))
        embedded = c["Ed25519PublicKey"].from_public_bytes(embedded_raw)
        checks["key_id"] = signature_doc.get("key_id") == public_key_id(embedded)
    except Exception:  # noqa: BLE001
        embedded = None
        embedded_raw = b""
        checks["key_id"] = False
    try:
        if public_key is None:
            pinned = embedded
            checks["pinned_key"] = embedded is not None
        else:
            pinned = _coerce_public_key(public_key)
            checks["pinned_key"] = bool(
                public_key_id(pinned) == signature_doc.get("key_id")
                and public_key_raw(pinned) == embedded_raw
            )
    except Exception:  # noqa: BLE001
        pinned = None
        checks["pinned_key"] = False
    try:
        signature = base64.b64decode(str(signature_doc.get("signature", "")), validate=True)
        message = SIGNATURE_CONTEXT + digest.encode("ascii")
        if pinned is None:
            raise ValueError("missing public key")
        pinned.verify(signature, message)
        checks["signature"] = True
    except Exception:  # noqa: BLE001 - InvalidSignature or malformed encoding
        checks["signature"] = False
    verified = all(checks.values())
    embedded_key_id = (
        public_key_id(embedded) if embedded is not None else None
    )
    return {
        "verified": verified,
        "reason": "signature_verified" if verified else "signature_invalid",
        "checks": checks,
        "key_id": embedded_key_id,
        "program_digest": digest,
        "key_pinned": public_key is not None,
    }


__all__ = [
    "SIGNATURE_ALGORITHM", "SIGNATURE_FORMAT", "generate_keypair",
    "load_private_key", "load_public_key", "load_signature", "private_key_from_seed",
    "public_key_id", "public_key_raw", "save_private_key", "save_public_key",
    "save_signature", "sign_manifest", "verify_manifest_signature",
]
