"""Host-agnostic control-program manifest (TODO10 §0, §3 P1).

Unlike v9.1 `CapabilityManifest`, this manifest has no host_fingerprint field:
core refs, selector map, gate, verifier refs, and preregistration hash define a
portable program that can be mounted on any frozen host with a fresh rank-8
socket. Per-host receipts are appended under `evidence`.
"""

from __future__ import annotations

import hashlib
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any

from organforge.grounding.cpr import (
    ABSTAIN_CORE, ABSTAIN_TOKEN, CORE_SPECS, SELECTOR_TO_CORE,
    VALID_EXECUTION_MODES, core_specs_digest, sha256_canonical,
)
from organforge.grounding.declarative_core import (
    declarative_spec_digest, validate_declarative_spec,
)
from organforge.capability.pipeline import validate_pipeline_spec

SCHEMA_VERSION = "v10.1"
DEFAULT_GATE = {
    "own_task_recall_floor": 0.90,
    "verified_coverage_floor": 0.60,
    "false_fire_max": 0,
    "neutral_chat_n": 200,
    "mixed_prompts_n": 200,
    "route_steal_max": 0.0,
    "neutral_kl_max": 0.0,
    "at_most_one_core": True,
}


def _sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with Path(path).open("rb") as fh:
        for chunk in iter(lambda: fh.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


@dataclass
class ControlProgramManifest:
    program_id: str
    core_refs: list[str]
    selector_tokens: dict[str, str]
    gate: dict[str, Any]
    verifier: dict[str, Any]
    prereg_sha256: str
    receipt_sha256: str
    schema_version: str = SCHEMA_VERSION
    evidence: dict[str, str] = field(default_factory=dict)
    host_fingerprints: dict[str, str] = field(default_factory=dict)
    metadata: dict[str, Any] = field(default_factory=dict)
    authorized_pipelines: dict[str, dict[str, Any]] = field(default_factory=dict)
    declarative_cores: dict[str, dict[str, Any]] = field(default_factory=dict)
    execution_modes: dict[str, str] = field(default_factory=dict)
    neural_skills: dict[str, dict[str, Any]] = field(default_factory=dict)
    hybrid_routing: dict[str, Any] = field(default_factory=dict)

    def portable_core(self) -> dict[str, Any]:
        """Host-independent identity of the program."""
        core = {
            "core_refs": sorted(self.core_refs),
            "selector_tokens": self.selector_tokens,
            "gate": self.gate,
            "verifier": self.verifier,
            "prereg_sha256": self.prereg_sha256,
        }
        if self.authorized_pipelines:
            core["authorized_pipelines"] = self.authorized_pipelines
        if self.declarative_cores:
            core["declarative_cores"] = self.declarative_cores
        if self.execution_modes:
            core["execution_modes"] = self.execution_modes
        if self.neural_skills:
            core["neural_skills"] = self.neural_skills
        if self.hybrid_routing:
            core["hybrid_routing"] = self.hybrid_routing
        return core

    def program_digest(self) -> str:
        return sha256_canonical(self.portable_core())

    def digest(self) -> str:
        return sha256_canonical(self.to_dict())

    def to_dict(self) -> dict[str, Any]:
        raw = asdict(self)
        if not raw.get("execution_modes"):
            raw.pop("execution_modes", None)
        if not raw.get("neural_skills"):
            raw.pop("neural_skills", None)
        if not raw.get("hybrid_routing"):
            raw.pop("hybrid_routing", None)
        return raw

    def to_json(self, indent: int = 2) -> str:
        return json.dumps(self.to_dict(), sort_keys=True, indent=indent)

    def save(self, path: str | Path) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(self.to_json() + "\n", encoding="utf-8")
        return out

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "ControlProgramManifest":
        required = (
            "program_id", "core_refs", "selector_tokens", "gate", "verifier",
            "prereg_sha256", "receipt_sha256",
        )
        missing = [k for k in required if k not in raw]
        if missing:
            raise ValueError(f"ControlProgramManifest missing fields: {missing}")
        if raw.get("schema_version", SCHEMA_VERSION) != SCHEMA_VERSION:
            raise ValueError(f"Unsupported schema_version: {raw.get('schema_version')}")
        return cls(
            program_id=str(raw["program_id"]),
            core_refs=list(raw["core_refs"]),
            selector_tokens=dict(raw["selector_tokens"]),
            gate=dict(raw["gate"]),
            verifier=dict(raw["verifier"]),
            prereg_sha256=str(raw["prereg_sha256"]),
            receipt_sha256=str(raw["receipt_sha256"]),
            schema_version=str(raw.get("schema_version", SCHEMA_VERSION)),
            evidence=dict(raw.get("evidence") or {}),
            host_fingerprints=dict(raw.get("host_fingerprints") or {}),
            metadata=dict(raw.get("metadata") or {}),
            authorized_pipelines=dict(raw.get("authorized_pipelines") or {}),
            declarative_cores=dict(raw.get("declarative_cores") or {}),
            execution_modes=dict(raw.get("execution_modes") or {}),
            neural_skills=dict(raw.get("neural_skills") or {}),
            hybrid_routing=dict(raw.get("hybrid_routing") or {}),
        )

    @classmethod
    def from_file(cls, path: str | Path) -> "ControlProgramManifest":
        return cls.from_dict(json.loads(Path(path).read_text(encoding="utf-8")))

    def bind_receipt(self, path: str | Path, key: str = "receipt") -> None:
        digest = _sha256_file(path)
        if key == "receipt":
            self.receipt_sha256 = digest
        elif key == "prereg":
            self.prereg_sha256 = digest
        self.evidence[key] = str(path)

    def verify_integrity(self, base_dir: str | Path | None = None) -> dict[str, Any]:
        base = Path(base_dir) if base_dir else None
        checks: dict[str, bool] = {}
        details: dict[str, str] = {}
        for key, rel in self.evidence.items():
            candidate = Path(rel)
            if base and not candidate.is_absolute():
                candidate = base / candidate
            if not candidate.exists():
                checks[f"evidence:{key}"] = False
                details[f"evidence:{key}"] = f"missing:{candidate}"
                continue
            actual = _sha256_file(candidate)
            expected = (
                self.prereg_sha256 if key == "prereg"
                else self.receipt_sha256 if key == "receipt"
                else None
            )
            checks[f"evidence:{key}"] = (expected is None) or actual == expected
            details[f"evidence:{key}"] = actual
        expected_map = {s["selector"]: c for c, s in CORE_SPECS.items() if c in self.core_refs}
        expected_map[ABSTAIN_TOKEN] = ABSTAIN_CORE
        for chain_id, spec in self.authorized_pipelines.items():
            token = spec.get("token")
            if token:
                expected_map[str(token)] = f"pipeline:{chain_id}"
        checks["selector_map"] = (self.selector_tokens == expected_map)
        checks["authorized_pipelines"] = all(
            bool(spec.get("token"))
            and validate_pipeline_spec(spec, self.core_refs)["valid"]
            for spec in self.authorized_pipelines.values()
        )
        checks["core_specs"] = (self.verifier.get("core_specs_sha256") == core_specs_digest(self.core_refs))
        checks["core_refs_nonempty"] = len(self.core_refs) >= 4
        checks["gate_frozen"] = all(self.gate.get(k) == v for k, v in DEFAULT_GATE.items())
        declarative_ok = True
        for core_id, entry in self.declarative_cores.items():
            if core_id not in CORE_SPECS or core_id not in self.core_refs:
                declarative_ok = False
                continue
            if not isinstance(entry, dict) or set(entry) != {"spec", "spec_sha256"}:
                declarative_ok = False
                continue
            spec = entry["spec"]
            if not isinstance(spec, dict) or spec.get("core_id") != core_id:
                declarative_ok = False
                continue
            if not validate_declarative_spec(spec)["valid"]:
                declarative_ok = False
                continue
            if entry["spec_sha256"] != declarative_spec_digest(spec):
                declarative_ok = False
        checks["declarative_cores"] = declarative_ok
        execution_ok = isinstance(self.execution_modes, dict)
        if execution_ok:
            for core_id, mode in self.execution_modes.items():
                if core_id not in CORE_SPECS or core_id not in self.core_refs:
                    execution_ok = False
                if mode not in VALID_EXECUTION_MODES:
                    execution_ok = False
                if mode in ("declarative", "dual") and core_id not in self.declarative_cores:
                    execution_ok = False
        checks["execution_modes"] = execution_ok
        checks["neural_skills"] = _validate_neural_skills(self.neural_skills)
        checks["hybrid_routing"] = _validate_hybrid_routing(
            self.hybrid_routing, self.neural_skills, self.selector_tokens
        )
        checks["prereg_hash"] = len(self.prereg_sha256) == 64
        checks["schema"] = self.schema_version == SCHEMA_VERSION
        return {
            "ok": all(checks.values()),
            "checks": checks,
            "hashes": details,
            "program_digest": self.program_digest(),
            "manifest_sha256": self.digest(),
        }


def new_control_program(*, program_id: str, core_refs: list[str],
                        prereg_sha256: str,
                        authorized_pipelines: dict[str, dict[str, Any]] | None = None,
                        declarative_cores: dict[str, dict[str, Any]] | None = None,
                        execution_modes: dict[str, str] | None = None,
                        neural_skills: dict[str, dict[str, Any]] | None = None,
                        hybrid_routing: dict[str, Any] | None = None,
                        ) -> ControlProgramManifest:
    pipelines = dict(authorized_pipelines or {})
    selector_tokens = {
        CORE_SPECS[c]["selector"]: c for c in core_refs
    }
    for chain_id, spec in pipelines.items():
        selector_tokens[str(spec["token"])] = f"pipeline:{chain_id}"
    selector_tokens[ABSTAIN_TOKEN] = ABSTAIN_CORE
    verifier: dict[str, Any] = {
        "protocol": "one_token_delegation",
        "selector_tokens": selector_tokens,
        "certifier": "organforge.grounding.cpr.certify_core",
        "receipt_verifier": "organforge.grounding.cpr.verify_delegation_receipt",
        "core_specs_sha256": core_specs_digest(core_refs),
    }
    if pipelines:
        verifier["authorized_pipelines"] = {
            chain_id: spec["token"] for chain_id, spec in pipelines.items()
        }
    return ControlProgramManifest(
        program_id=program_id,
        core_refs=list(core_refs),
        selector_tokens=selector_tokens,
        gate=dict(DEFAULT_GATE),
        verifier=verifier,
        prereg_sha256=prereg_sha256,
        receipt_sha256="0" * 64,
        authorized_pipelines=pipelines,
        declarative_cores=dict(declarative_cores or {}),
        execution_modes=dict(execution_modes or {}),
        neural_skills=dict(neural_skills or {}),
        hybrid_routing=dict(hybrid_routing or {}),
    )


def _is_hex64(value: Any) -> bool:
    return (
        isinstance(value, str) and len(value) == 64
        and all(ch in "0123456789abcdef" for ch in value)
    )


def _validate_neural_skills(skills: dict[str, Any]) -> bool:
    if not isinstance(skills, dict):
        return False
    for skill_id, entry in skills.items():
        if not isinstance(skill_id, str) or not skill_id or not isinstance(entry, dict):
            return False
        required = {
            "skill_spec_sha256", "socket_sha256", "host_fingerprint_ref",
            "bus_layer", "trainer_recipe", "gate",
        }
        if not required.issubset(entry):
            return False
        if not _is_hex64(entry.get("skill_spec_sha256")):
            return False
        if not _is_hex64(entry.get("socket_sha256")):
            return False
        hfp = entry.get("host_fingerprint_ref")
        if not isinstance(hfp, str) or not hfp:
            return False
        bus = entry.get("bus_layer")
        if not isinstance(bus, int) or isinstance(bus, bool) or bus < 0:
            return False
        recipe = entry.get("trainer_recipe")
        if not isinstance(recipe, str) or not recipe:
            return False
        gate = entry.get("gate")
        if not isinstance(gate, dict) or not gate:
            return False
        if "selector_token" in entry:
            tok = entry["selector_token"]
            if not isinstance(tok, str) or not tok:
                return False
    return True


def _validate_hybrid_routing(
    routing: dict[str, Any], skills: dict[str, Any], selector_tokens: dict[str, str]
) -> bool:
    if not isinstance(routing, dict):
        return False
    if not routing:
        return not skills
    allowed = {
        "policy", "at_most_one_active", "fallback_order", "skill_prefix",
        "neural_skill_id", "error_probe_threshold", "abstain_threshold",
    }
    if set(routing) - allowed:
        return False
    if routing.get("policy") not in ("exact_core", "pipeline", "neural_skill", "deterministic"):
        return False
    if routing.get("at_most_one_active") is not True:
        return False
    order = routing.get("fallback_order")
    if not isinstance(order, list) or not order:
        return False
    if any(x not in ("exact_core", "pipeline", "neural_skill", "abstain") for x in order):
        return False
    sid = routing.get("neural_skill_id")
    if sid is not None and sid not in skills:
        return False
    for key in ("error_probe_threshold", "abstain_threshold"):
        if key in routing:
            val = routing[key]
            if not isinstance(val, (int, float)) or isinstance(val, bool) or not 0 <= val <= 1:
                return False
    prefix = routing.get("skill_prefix")
    if prefix is not None:
        if not isinstance(prefix, str) or not prefix:
            return False
        if any(prefix == tok for tok in selector_tokens):
            return False
    return True


__all__ = [
    "DEFAULT_GATE", "SCHEMA_VERSION", "ControlProgramManifest",
    "new_control_program",
]
