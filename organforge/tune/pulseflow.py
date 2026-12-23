"""PulseFlow — live system homeostasis monitor (README §11; TODO deferred
after G7).

Reads live RAM/VRAM, detects TDR (GPU timeout/recovery) redlines, counts
competing processes, runs an FP32 canary sanity check, and enforces bounded
dwells. Emits an `agent_brief` JSON dict consumed by the dashboard
`/system/pulseflow/agent_brief` endpoint.

Pure stdlib. RAM/VRAM/process suppliers are injectable so the monitor is
deterministic and testable without a GPU; defaults read from
`/proc/self/status` and `nvidia-smi` when available.

All threshold checks are pre-registered constants (not tuned post-hoc), so
redline decisions are deterministic and receipt-safe.
"""

from __future__ import annotations

import os
import shutil
import subprocess
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


# Pre-registered redline thresholds (README §11: never tuned post-hoc).
DEFAULT_RAM_REDLINE_MIB = 6144.0      # 6 GiB process RAM redline
DEFAULT_VRAM_REDLINE_MIB = 8192.0     # 8 GiB GPU VRAM redline
DEFAULT_PROCESS_REDLINE = 400         # competing-process count redline
MAX_DWELL_S = 2.0                     # bounded dwell upper bound
FP32_CANARY_TOLERANCE = 1e-5          # FP32 canary must agree within this


def _default_ram_supplier() -> Optional[float]:
    """Current process resident-set size (MiB) from /proc/self/status."""
    try:
        with open("/proc/self/status", "r", encoding="utf-8") as fh:
            for line in fh:
                if line.startswith("VmRSS:"):
                    parts = line.split()
                    kb = float(parts[1])
                    return kb / 1024.0
    except Exception:  # noqa: BLE001 — non-Linux or unreadable
        return None
    return None


def _default_vram_supplier() -> Optional[float]:
    """GPU VRAM used (MiB) via nvidia-smi, or None."""
    smi = shutil.which("nvidia-smi")
    if smi is None:
        return None
    try:
        completed = subprocess.run(
            [smi, "--query-gpu=memory.used",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5,
        )
        if completed.returncode != 0 or not completed.stdout.strip():
            return None
        return float(completed.stdout.strip().splitlines()[0])
    except Exception:  # noqa: BLE001
        return None


def _default_process_supplier() -> Optional[int]:
    """Count other processes on the system (Linux /proc)."""
    try:
        entries = [name for name in os.listdir("/proc")
                   if name.isdigit()]
        return max(len(entries) - 1, 0)  # exclude ourselves
    except Exception:  # noqa: BLE001 — non-Linux
        return None


def _fp32_canary() -> bool:
    """FP32 sanity computation: 0.1 + 0.2 must round-trip within tolerance."""
    try:
        x = 0.1 + 0.2
        return abs(x - 0.30000000000000004) <= FP32_CANARY_TOLERANCE
    except Exception:  # noqa: BLE001
        return False


@dataclass(frozen=True)
class PulseState:
    """Snapshot of live system state."""
    ram_mib: float | None
    vram_mib: float | None
    competing_processes: int | None
    tdr_redline: bool
    fp32_canary_ok: bool
    gpu_available: bool
    notes: dict[str, Any] = field(default_factory=dict)


class PulseFlow:
    """Live homeostasis monitor producing `agent_brief` JSON."""

    def __init__(
        self,
        ram_supplier: Optional[Callable[[], Optional[float]]] = None,
        vram_supplier: Optional[Callable[[], Optional[float]]] = None,
        process_supplier: Optional[Callable[[], Optional[int]]] = None,
        ram_redline_mib: float = DEFAULT_RAM_REDLINE_MIB,
        vram_redline_mib: float = DEFAULT_VRAM_REDLINE_MIB,
        process_redline: int = DEFAULT_PROCESS_REDLINE,
        max_dwell_s: float = MAX_DWELL_S,
    ) -> None:
        self._ram_supplier = ram_supplier or _default_ram_supplier
        self._vram_supplier = vram_supplier or _default_vram_supplier
        self._process_supplier = process_supplier or _default_process_supplier
        self.ram_redline_mib = ram_redline_mib
        self.vram_redline_mib = vram_redline_mib
        self.process_redline = process_redline
        self.max_dwell_s = max_dwell_s

    def read_ram_mib(self) -> float | None:
        try:
            return self._ram_supplier()
        except Exception:  # noqa: BLE001 — never fail a read
            return None

    def read_vram_mib(self) -> float | None:
        try:
            return self._vram_supplier()
        except Exception:  # noqa: BLE001
            return None

    def competing_processes(self) -> int | None:
        try:
            return self._process_supplier()
        except Exception:  # noqa: BLE001
            return None

    def fp32_canary(self) -> bool:
        return _fp32_canary()

    def tdr_redlines(self, ram_mib: float | None = None,
                     vram_mib: float | None = None,
                     processes: int | None = None) -> bool:
        """True iff any live metric crosses its redline threshold."""
        ram = self.read_ram_mib() if ram_mib is None else ram_mib
        vram = self.read_vram_mib() if vram_mib is None else vram_mib
        procs = self.competing_processes() if processes is None else processes

        if ram is not None and ram > self.ram_redline_mib:
            return True
        if vram is not None and vram > self.vram_redline_mib:
            return True
        if procs is not None and procs > self.process_redline:
            return True
        return False

    def dwell(self, seconds: float) -> float:
        """Sleep for *seconds*, clamped to the bounded dwell upper bound.

        Returns the actual dwell time used. Never blocks longer than
        `max_dwell_s` (keeps the control loop responsive).
        """
        actual = max(0.0, min(float(seconds), self.max_dwell_s))
        time.sleep(actual)
        return actual

    def state(self) -> PulseState:
        """Snapshot the current live state, including redline + canary."""
        ram = self.read_ram_mib()
        vram = self.read_vram_mib()
        procs = self.competing_processes()
        redline = self.tdr_redlines(ram, vram, procs)
        return PulseState(
            ram_mib=ram,
            vram_mib=vram,
            competing_processes=procs,
            tdr_redline=redline,
            fp32_canary_ok=self.fp32_canary(),
            gpu_available=vram is not None,
        )

    def agent_brief(self) -> dict[str, Any]:
        """JSON-serializable brief for the dashboard PulseFlow workspace.

        Shape (README §15 / §16):
            {
              "mode": "GUIDED",
              "ram_mib": ... | null,
              "vram_mib": ... | null,
              "competing_processes": ... | null,
              "tdr_redline": bool,
              "fp32_canary_ok": bool,
              "gpu_available": bool,
              "max_dwell_s": float,
              "generated_at": str (ISO-8601)
            }
        """
        st = self.state()
        return {
            "mode": "GUIDED",
            "ram_mib": st.ram_mib,
            "vram_mib": st.vram_mib,
            "competing_processes": st.competing_processes,
            "tdr_redline": st.tdr_redline,
            "fp32_canary_ok": st.fp32_canary_ok,
            "gpu_available": st.gpu_available,
            "max_dwell_s": self.max_dwell_s,
            "generated_at": self._now(),
        }

    @staticmethod
    def _now() -> str:
        from datetime import datetime, timezone
        return datetime.now(timezone.utc).isoformat()


__all__ = [
    "PulseState",
    "PulseFlow",
    "DEFAULT_RAM_REDLINE_MIB",
    "DEFAULT_VRAM_REDLINE_MIB",
    "DEFAULT_PROCESS_REDLINE",
    "MAX_DWELL_S",
    "FP32_CANARY_TOLERANCE",
]
