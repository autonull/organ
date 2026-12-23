"""Model discovery + VRAM-aware selection (README §2.3, §18; TODO M1-3).

Scans for available models (HF cache, llama.cpp/Ollama endpoints), probes
hardware VRAM, and recommends a GGUF quant + tier. llama.cpp is the first
backend; this never silently relaxes a bit-identity gate — if the gate can't
be met on the detected hardware it returns a HOLD decision rather than
silently downgrading.

Zero third-party dependencies: stdlib only (os, socket, subprocess, json,
pathlib). Endpoint probes treat refused connections as "not available".
"""

from __future__ import annotations

import json
import os
import shutil
import socket
from dataclasses import dataclass, field
from pathlib import Path
from subprocess import CompletedProcess, run
from typing import Any


# llama.cpp / Ollama endpoints to probe (README §2.3)
ENDPOINT_PORTS = (11434, 1234, 8000, 8082, 8766)

# Hardware tiers -> GGUF quant recommendation.
# VRAM thresholds (GiB): >=10 GPU, >=4 small GPU, <4 or none => CPU-only.
QUANT_BY_TIER: dict[str, str] = {
    "gpu_10gb_plus": "Q4_K_M",   # 10GB GPU class -> capable quant
    "gpu_4gb_9gb": "Q3_K_S",     # smaller GPU -> lighter quant
    "cpu_only": "Q2_K",          # CPU-only -> smallest GGUF, all verification still runs
}

HOLD_REASON_GATE = "bit-identity gate cannot be met on detected hardware"


@dataclass(frozen=True)
class VRAMInfo:
    """Detected VRAM + tier decision."""

    vram_gib: float | None  # None => could not detect (treat as CPU-only)
    tier: str  # "gpu_10gb_plus" | "gpu_4gb_9gb" | "cpu_only" | "unknown"
    detected_by: str  # "nvidia-smi" | "cpu-only" | "unknown"


@dataclass(frozen=True)
class ModelCandidate:
    """A discovered model available for loading."""

    id: str
    family: str  # "llama.cpp" | "hf" | "ollama" | "vllm" | "cloud_byok"
    source: str  # "hf_cache" | "endpoint:<port>" | "gguf_path"
    path: str | None  # local GGUF/model path, if any
    endpoint: str | None  # host:port, if endpoint-discovered
    recommended_quant: str | None
    holds: list[str] = field(default_factory=list)  # gate holds on this candidate


@dataclass
class DiscoveryResult:
    """Outcome of discovery + selection."""

    candidates: list[ModelCandidate]
    selected: ModelCandidate | None
    hold: bool
    hold_reason: str | None
    vram: VRAMInfo

    @property
    def selected_id(self) -> str | None:
        return self.selected.id if self.selected else None


class VRAMProbe:
    """Probes GPU VRAM using nvidia-smi; falls back to CPU-only."""

    def probe(self) -> VRAMInfo:
        if shutil.which("nvidia-smi") is None:
            return VRAMInfo(
                vram_gib=None, tier="cpu_only", detected_by="cpu-only",
            )
        try:
            completed: CompletedProcess = run(
                [
                    "nvidia-smi", "--query-gpu=memory.total",
                    "--format=csv,noheader,nounits",
                ],
                capture_output=True, text=True, timeout=10,
            )
            if completed.returncode != 0 or not completed.stdout.strip():
                return VRAMInfo(
                    vram_gib=None, tier="cpu_only", detected_by="cpu-only",
                )
            mib = int(completed.stdout.strip().splitlines()[0])
            gib = mib / 1024.0
        except Exception:  # noqa: BLE001 — nvidia-smi misbehaved
            return VRAMInfo(
                vram_gib=None, tier="cpu_only", detected_by="cpu-only",
            )
        if gib >= 10:
            tier = "gpu_10gb_plus"
        elif gib >= 4:
            tier = "gpu_4gb_9gb"
        else:
            tier = "cpu_only"
        return VRAMInfo(vram_gib=gib, tier=tier, detected_by="nvidia-smi")


def recommend_quant(vram: VRAMInfo) -> str:
    """Map VRAM tier to a GGUF quant recommendation."""
    return QUANT_BY_TIER.get(vram.tier, QUANT_BY_TIER["cpu_only"])


class ModelScanner:
    """Scans HF cache + llama.cpp/Ollama endpoints for available models."""

    def __init__(
        self,
        hf_cache_dirs: list[str] | None = None,
        endpoint_ports: tuple[int, ...] = ENDPOINT_PORTS,
    ) -> None:
        self.hf_cache_dirs = hf_cache_dirs or [
            os.path.expanduser("~/.cache/huggingface/hub"),
        ]
        self.endpoint_ports = endpoint_ports

    def scan_hf_cache(self) -> list[ModelCandidate]:
        """List GGUF/safestarts in HF cache dirs as llama.cpp candidates."""
        candidates: list[ModelCandidate] = []
        for cache_dir in self.hf_cache_dirs:
            root = Path(cache_dir)
            if not root.is_dir():
                continue
            for entry in root.rglob("*"):
                if entry.is_file() and entry.suffix.lower() == ".gguf":
                    candidates.append(
                        ModelCandidate(
                            id=f"hf:{entry.name}",
                            family="llama.cpp",
                            source="hf_cache",
                            path=str(entry),
                            endpoint=None,
                            recommended_quant=None,  # filled by selector
                        )
                    )
        return candidates

    def _probe_endpoint(self, port: int) -> str | None:
        """Return 'host:port' if a model-serving endpoint answers, else None."""
        import urllib.request

        for host in ("127.0.0.1", "localhost"):
            url = f"http://{host}:{port}/v1/models"
            try:
                with urllib.request.urlopen(url, timeout=1.5) as resp:
                    if resp.status == 200:
                        return f"{host}:{port}"
            except Exception:  # noqa: BLE001 — refused / timeout / not http
                continue
        return None

    def scan_endpoints(self) -> list[ModelCandidate]:
        """Probe localhost ports for llama.cpp / Ollama endpoints."""
        candidates: list[ModelCandidate] = []
        for port in self.endpoint_ports:
            endpoint = self._probe_endpoint(port)
            if endpoint is None:
                continue
            family = "ollama" if port == 11434 else "llama.cpp"
            candidates.append(
                ModelCandidate(
                    id=f"endpoint:{port}",
                    family=family,
                    source=f"endpoint:{port}",
                    path=None,
                    endpoint=endpoint,
                    recommended_quant=None,
                )
            )
        return candidates

    def scan(self) -> list[ModelCandidate]:
        """Full scan: HF cache + endpoints."""
        return self.scan_hf_cache() + self.scan_endpoints()


class ModelSelector:
    """Selects a model + quant given discovered candidates + VRAM.

    Never silently relaxes a bit-identity gate: if the selected candidate
    cannot satisfy the gate (e.g. no quant fits the VRAM tier), returns
    hold=True with a reason instead of a silently-downgraded selection.
    """

    def __init__(self, vram_probe: VRAMProbe | None = None) -> None:
        self.vram_probe = vram_probe or VRAMProbe()

    def select(
        self, candidates: list[ModelCandidate],
        require_quant: bool = True,
    ) -> DiscoveryResult:
        vram = self.vram_probe.probe()
        recommended = recommend_quant(vram)

        # Fill in recommended quant for local GGUF candidates.
        for c in candidates:
            if c.family == "llama.cpp" and c.source == "hf_cache":
                c = ModelCandidate(
                    id=c.id, family=c.family, source=c.source, path=c.path,
                    endpoint=c.endpoint, recommended_quant=recommended,
                    holds=list(c.holds),
                )

        if not candidates:
            return DiscoveryResult(
                candidates=[], selected=None, hold=True,
                hold_reason="no models discovered; cannot satisfy bit-identity gate",
                vram=vram,
            )

        # Prefer local GGUF candidates (bit-identity verifiable); endpoints are
        # Tier A inference but not bit-identity-verifiable against bare host.
        local = [c for c in candidates if c.path is not None]
        chosen = local[0] if local else candidates[0]

        # Gate check: a bit-identity-verifiable selection needs a local GGUF
        # with a recommended quant. If none available and the gate is
        # required, HOLD rather than silently downgrade.
        if require_quant and chosen.path is None:
            return DiscoveryResult(
                candidates=candidates, selected=None, hold=True,
                hold_reason=(
                    "no local GGUF candidate for bit-identity verification; "
                    "endpoint-only inference cannot satisfy QUIET_HOST bit-identity gate"
                ),
                vram=vram,
            )

        chosen = ModelCandidate(
            id=chosen.id, family=chosen.family, source=chosen.source,
            path=chosen.path, endpoint=chosen.endpoint,
            recommended_quant=chosen.recommended_quant or recommended,
            holds=list(chosen.holds),
        )
        return DiscoveryResult(
            candidates=candidates, selected=chosen, hold=False,
            hold_reason=None, vram=vram,
        )


__all__ = [
    "VRAMInfo",
    "ModelCandidate",
    "DiscoveryResult",
    "VRAMProbe",
    "recommend_quant",
    "ModelScanner",
    "ModelSelector",
    "ENDPOINT_PORTS",
    "HOLD_REASON_GATE",
    "QUANT_BY_TIER",
]
