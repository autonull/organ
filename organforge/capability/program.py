"""Capability Program: unified reversible control program (TODO9 §3).

A CapabilityProgram binds a frozen host, a small injected controller, an
admission gate, an exact computation core, and sealed evidence into one
certified, revertible object. No host parameters are ever modified.

Pure stdlib: model loading and training are delegated by the CLI to the
existing sealed runners in `tools/`.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

SCHEMA_VERSION = "v9.1"

REQUIRED_FIELDS = (
    "capability_id",
    "host_fingerprint",
    "bus_layer",
    "controller",
    "gate",
    "core",
    "data_hashes",
    "prereg_sha256",
    "receipt_sha256",
)


def _sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json(obj: Any) -> str:
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


@dataclass
class CapabilityManifest:
    """Schema-bound manifest for one reversible capability."""

    capability_id: str
    host_fingerprint: dict[str, Any]
    bus_layer: int
    controller: dict[str, Any]
    gate: dict[str, Any]
    core: dict[str, Any]
    data_hashes: dict[str, str]
    prereg_sha256: str
    receipt_sha256: str
    schema_version: str = SCHEMA_VERSION
    evidence: dict[str, str] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, indent=indent)

    def digest(self) -> str:
        return hashlib.sha256(canonical_json(self.to_dict()).encode()).hexdigest()

    def save(self, path: str | Path) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(self.to_json() + "\n", encoding="utf-8")
        return out

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "CapabilityManifest":
        missing = [k for k in REQUIRED_FIELDS if k not in raw]
        if missing:
            raise ValueError(f"CapabilityManifest missing fields: {missing}")
        allowed = set(REQUIRED_FIELDS) | {"schema_version", "evidence", "metadata"}
        unknown = sorted(set(raw) - allowed)
        if unknown:
            raise ValueError(f"CapabilityManifest unknown fields: {unknown}")
        if raw.get("schema_version", SCHEMA_VERSION) != SCHEMA_VERSION:
            raise ValueError(f"Unsupported schema_version: {raw.get('schema_version')}")
        return cls(
            **{k: raw.get(k, SCHEMA_VERSION if k == "schema_version" else None)
               for k in (
                   "capability_id", "host_fingerprint", "bus_layer", "controller",
                   "gate", "core", "data_hashes", "prereg_sha256", "receipt_sha256",
                   "schema_version", "evidence", "metadata",
               )}
        )

    @classmethod
    def from_file(cls, path: str | Path) -> "CapabilityManifest":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    def bind_receipt(self, path: str | Path, key: str = "receipt") -> None:
        """Seal the sha256 of a receipt or sealed DB into the manifest."""
        digest = _sha256_file(path)
        if key == "receipt":
            self.receipt_sha256 = digest
        elif key == "prereg":
            self.prereg_sha256 = digest
        self.evidence[key] = str(path)

    def verify_integrity(self, base_dir: str | Path | None = None) -> dict[str, Any]:
        """Check declared hashes against files when evidence paths are present."""
        base = Path(base_dir) if base_dir else None
        checks: dict[str, bool] = {}
        details: dict[str, str] = {}
        for key, rel in self.evidence.items():
            candidate = Path(rel)
            if base and not candidate.is_absolute():
                candidate = base / candidate
            if not candidate.exists():
                checks[key] = False
                details[key] = f"missing:{candidate}"
                continue
            actual = _sha256_file(candidate)
            expected = (
                self.prereg_sha256 if key == "prereg"
                else self.receipt_sha256 if key == "receipt"
                else None
            )
            checks[key] = (expected is None) or (actual == expected)
            details[key] = actual
        fp = self.host_fingerprint or {}
        if "bus_layer" in fp:
            checks["bus_layer_matches_host_fingerprint"] = (
                self.bus_layer == fp["bus_layer"]
            )
        checks["schema"] = True
        return {
            "ok": all(checks.values()),
            "checks": checks,
            "hashes": details,
            "manifest_sha256": self.digest(),
        }


@dataclass
class ProgramState:
    """Snapshot of controller tensors for bit-identical revert."""

    tensors: dict[str, bytes] = field(default_factory=dict)
    active: bool = True


class CapabilityProgram:
    """Lifecycle wrapper: train | mount | route | execute | revert | verify.

    Methods delegate to bound runtime components supplied at construction so
    that no training/evaluation loop is duplicated in this module.
    """

    def __init__(
        self,
        manifest: CapabilityManifest,
        *,
        trainer: Any = None,
        router: Any = None,
        core: Any = None,
        verifier: Any = None,
        controller: Any = None,
    ) -> None:
        self.manifest = manifest
        self.trainer = trainer
        self.router = router
        self.core = core
        self.verifier = verifier
        self.controller = controller
        self._snapshot: ProgramState | None = None
        self.mounted = False

    def train(self, *args: Any, **kwargs: Any) -> Any:
        if self.trainer is None:
            raise RuntimeError("CapabilityProgram has no bound trainer")
        return self.trainer(*args, **kwargs)

    def mount(self, controller: Any = None, *, snapshot: bool = True) -> None:
        """Mount a controller and snapshot host state for exact revert."""
        if controller is not None:
            self.controller = controller
        if self.controller is None:
            raise RuntimeError("Cannot mount without a controller")
        if snapshot:
            params = getattr(self.controller, "parameters", None)
            tensors = {}
            if params is not None:
                for i, p in enumerate(params()):
                    tensors[str(i)] = bytes(p.detach().cpu().contiguous().numpy().tobytes())
            self._snapshot = ProgramState(tensors=tensors, active=True)
        self.mounted = True

    def route(self, prompt: str, **kwargs: Any) -> str | None:
        """Return the routed capability id, or None for no route."""
        if self.router is None:
            return self.manifest.capability_id if self.mounted else None
        result = self.router(prompt, **kwargs)
        if isinstance(result, dict):
            return result.get("capability_id")
        return result

    def execute(self, prompt: str, **kwargs: Any) -> dict[str, Any]:
        """Route, run controller, execute/verify exact core, return receipt."""
        route = self.route(prompt, **kwargs)
        if route != self.manifest.capability_id:
            return {"routed": False, "capability_id": route}
        core_out = self.core(prompt) if self.core is not None else None
        receipt: dict[str, Any] = {
            "capability_id": self.manifest.capability_id,
            "manifest_sha256": self.manifest.digest(),
            "routed": True,
            "core": core_out,
        }
        if self.verifier is not None:
            receipt["verified"] = bool(self.verifier(prompt, core_out))
        return receipt

    def revert(self) -> bool:
        """Restore snapshotted controller state; no host weights ever change."""
        if self._snapshot is None:
            self.mounted = False
            return True
        params = getattr(self.controller, "parameters", None)
        if params is not None:
            restored = list(params())
            if len(restored) != len(self._snapshot.tensors):
                raise RuntimeError("Controller parameter count changed since mount")
            import torch

            for p, raw in zip(restored, self._snapshot.tensors.values()):
                tensor = torch.frombuffer(bytearray(raw), dtype=p.dtype).reshape(p.shape)
                p.data.copy_(tensor.to(p.device))
        self.mounted = False
        self._snapshot = None
        return True

    def verify(self, base_dir: str | Path | None = None) -> dict[str, Any]:
        integrity = self.manifest.verify_integrity(base_dir)
        return {
            "capability_id": self.manifest.capability_id,
            "mounted": self.mounted,
            "integrity": integrity,
            "ok": bool(integrity["ok"]),
        }


__all__ = [
    "SCHEMA_VERSION",
    "CapabilityManifest",
    "CapabilityProgram",
    "ProgramState",
    "canonical_json",
]
