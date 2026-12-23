"""Normative schemas (README §3.3, §8.4, §17; TODO M0-2).

Dataclasses + canonical (de)serialization for Manifest, Receipt, SkillSpec,
Grounding, DataSource, CoreAdmission, Budget and the nine-field replay
payload. Zero third-party dependencies.

Invalid documents are rejected by the `validate_*` constructors
(ValueError). `Receipt.sha256` is the SHA-256 of the canonical JSON of the
receipt with the `sha256` field excluded — deterministic and self-consistent.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from hashlib import sha256
import json
from typing import Any


def canonical(obj: Any) -> str:
    """Canonical JSON: sorted keys, compact separators, deterministic."""
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def _require(mapping: dict[str, Any], key: str, what: str) -> Any:
    if key not in mapping:
        raise ValueError(f"{what}: missing required field {key!r}")
    return mapping[key]


def _opt(mapping: dict[str, Any], key: str, default: Any = None) -> Any:
    return mapping.get(key, default)


# ---------------------------------------------------------------------------
# Nine-field replay payload (README §8.4)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ReplayPayload:
    organ_id: str
    version: str
    host_fingerprint: str
    router_decision: str
    state_hash: str
    alpha: float
    seed: int
    path_id: str
    output_ids_hash: str

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "ReplayPayload":
        return cls(
            organ_id=_require(d, "organ_id", "ReplayPayload"),
            version=_require(d, "version", "ReplayPayload"),
            host_fingerprint=_require(d, "host_fingerprint", "ReplayPayload"),
            router_decision=_require(d, "router_decision", "ReplayPayload"),
            state_hash=_require(d, "state_hash", "ReplayPayload"),
            alpha=float(_require(d, "alpha", "ReplayPayload")),
            seed=int(_require(d, "seed", "ReplayPayload")),
            path_id=_require(d, "path_id", "ReplayPayload"),
            output_ids_hash=_require(d, "output_ids_hash", "ReplayPayload"),
        )


# ---------------------------------------------------------------------------
# Grounding (README §4.2)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Grounding:
    mode: str
    parser_ref: str | None = None
    grounding_panel: dict[str, Any] | None = None
    floor: float | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Grounding":
        return cls(
            mode=_require(d, "mode", "Grounding"),
            parser_ref=_opt(d, "parser_ref"),
            grounding_panel=_opt(d, "grounding_panel"),
            floor=_opt(d, "floor"),
        )


# ---------------------------------------------------------------------------
# DataSource (README §4.3)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DataSource:
    kind: str
    ref: str
    leakage_audit: dict[str, Any] | None = None
    provenance: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "DataSource":
        return cls(
            kind=_require(d, "kind", "DataSource"),
            ref=_require(d, "ref", "DataSource"),
            leakage_audit=_opt(d, "leakage_audit"),
            provenance=_opt(d, "provenance"),
        )


# ---------------------------------------------------------------------------
# SkillSpec (README §4.1)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class SkillSpec:
    id: str
    domain: str
    core_impl: str
    grounding: Grounding
    curriculum: dict[str, Any]
    data_source: DataSource
    target: dict[str, Any]
    gates: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "domain": self.domain,
            "core_impl": self.core_impl,
            "grounding": self.grounding.to_dict(),
            "curriculum": self.curriculum,
            "data_source": self.data_source.to_dict(),
            "target": self.target,
            "gates": self.gates,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "SkillSpec":
        return cls(
            id=_require(d, "id", "SkillSpec"),
            domain=_require(d, "domain", "SkillSpec"),
            core_impl=_require(d, "core_impl", "SkillSpec"),
            grounding=Grounding.from_dict(_require(d, "grounding", "SkillSpec")),
            curriculum=_require(d, "curriculum", "SkillSpec"),
            data_source=DataSource.from_dict(_require(d, "data_source", "SkillSpec")),
            target=_require(d, "target", "SkillSpec"),
            gates=_require(d, "gates", "SkillSpec"),
        )


# ---------------------------------------------------------------------------
# CoreAdmission (README §5)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class CoreAdmission:
    oracle: str
    exactness_audit: dict[str, Any]
    derivation_verifier: str
    status: str  # "CERTIFIED" | "PROVISIONAL"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "CoreAdmission":
        return cls(
            oracle=_require(d, "oracle", "CoreAdmission"),
            exactness_audit=_require(d, "exactness_audit", "CoreAdmission"),
            derivation_verifier=_require(d, "derivation_verifier", "CoreAdmission"),
            status=_require(d, "status", "CoreAdmission"),
        )

    def is_certified(self) -> bool:
        return self.status == "CERTIFIED"


# ---------------------------------------------------------------------------
# Budget (README §3.1 I8, §9)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Budget:
    dimension: str
    limit: float
    consumed: float = 0.0
    refused_reason: str | None = None

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Budget":
        return cls(
            dimension=_require(d, "dimension", "Budget"),
            limit=float(_require(d, "limit", "Budget")),
            consumed=float(_opt(d, "consumed", 0.0)),
            refused_reason=_opt(d, "refused_reason"),
        )


# ---------------------------------------------------------------------------
# Manifest (README §3.3, §9)
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class Manifest:
    id: str
    name: str
    version: str
    core_impl: str
    grounding: Grounding
    data_source: DataSource
    target: dict[str, Any]
    gates: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "name": self.name,
            "version": self.version,
            "core_impl": self.core_impl,
            "grounding": self.grounding.to_dict(),
            "data_source": self.data_source.to_dict(),
            "target": self.target,
            "gates": self.gates,
        }

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Manifest":
        return cls(
            id=_require(d, "id", "Manifest"),
            name=_require(d, "name", "Manifest"),
            version=_require(d, "version", "Manifest"),
            core_impl=_require(d, "core_impl", "Manifest"),
            grounding=Grounding.from_dict(_require(d, "grounding", "Manifest")),
            data_source=DataSource.from_dict(_require(d, "data_source", "Manifest")),
            target=_require(d, "target", "Manifest"),
            gates=_require(d, "gates", "Manifest"),
        )


# ---------------------------------------------------------------------------
# Receipt (README §8.4; TODO plan receipt fields)
# ---------------------------------------------------------------------------

_VERDICTS = ("STRONG_PASS", "PASS", "PARTIAL", "HOLD", "FAIL")


@dataclass(frozen=True)
class Receipt:
    manifest_hash: str
    verdict: str
    holm_adjusted_p: float | None
    i0_report: dict[str, Any]
    void: bool
    metrics: dict[str, Any]
    cost: dict[str, Any]
    sha256: str = ""
    event_id: str | None = None

    def canonical(self) -> str:
        """Canonical JSON without the self-referential sha256 field."""
        d = asdict(self)
        d.pop("sha256", None)
        return canonical(d)

    def seal(self) -> "Receipt":
        """Return a copy with a deterministic sha256 over canonical JSON."""
        digest = sha256(self.canonical().encode("utf-8")).hexdigest()
        return Receipt(
            manifest_hash=self.manifest_hash,
            verdict=self.verdict,
            holm_adjusted_p=self.holm_adjusted_p,
            i0_report=self.i0_report,
            void=self.void,
            metrics=self.metrics,
            cost=self.cost,
            sha256=digest,
            event_id=self.event_id,
        )

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    @classmethod
    def from_dict(cls, d: dict[str, Any]) -> "Receipt":
        return cls(
            manifest_hash=_require(d, "manifest_hash", "Receipt"),
            verdict=_require(d, "verdict", "Receipt"),
            holm_adjusted_p=_opt(d, "holm_adjusted_p"),
            i0_report=_opt(d, "i0_report", {}),
            void=bool(_opt(d, "void", False)),
            metrics=_opt(d, "metrics", {}),
            cost=_opt(d, "cost", {}),
            sha256=_opt(d, "sha256", ""),
            event_id=_opt(d, "event_id"),
        )


def validate_verdict(verdict: str) -> None:
    if verdict not in _VERDICTS:
        raise ValueError(f"invalid verdict {verdict!r}; expected one of {_VERDICTS}")


def validate_receipt(receipt: Receipt) -> None:
    validate_verdict(receipt.verdict)
    if not isinstance(receipt.manifest_hash, str) or not receipt.manifest_hash:
        raise ValueError("Receipt.manifest_hash must be a non-empty str")
    if not isinstance(receipt.i0_report, dict):
        raise ValueError("Receipt.i0_report must be a dict")
    if not isinstance(receipt.metrics, dict):
        raise ValueError("Receipt.metrics must be a dict")
    if not isinstance(receipt.cost, dict):
        raise ValueError("Receipt.cost must be a dict")
    if receipt.sha256 and not isinstance(receipt.sha256, str):
        raise ValueError("Receipt.sha256 must be a str")
    if receipt.event_id is not None and not isinstance(receipt.event_id, str):
        raise ValueError("Receipt.event_id must be a str or None")
