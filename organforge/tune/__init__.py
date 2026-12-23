"""Tuning surfaces (README §11; TODO deferred after G7).

Pre-registered sweeps, receipt-gated tuning proposals, and the auto-tuner
profiler + PulseFlow homeostasis monitor. All `experimental.tune.*` flags
default to `False` (see `organforge.experimental`).

Modules:
  - `profiler` — latency, tokens/s, peak VRAM, joules/correct-answer,
    train wall-time, trainable params, inference tokens/answer → receipt
    `cost` column.
  - `pulseflow` — live RAM/VRAM, TDR redlines, competing processes, FP32
    canary, bounded dwells, `agent_brief` JSON.
  - `sweep` — pre-registered sweep specs, variant comparison, Holm
    correction, tuning proposals (GUIDED approve / AUTONOMOUS gate).
"""

from __future__ import annotations

from organforge.tune.pulseflow import (
    DEFAULT_PROCESS_REDLINE,
    DEFAULT_RAM_REDLINE_MIB,
    DEFAULT_VRAM_REDLINE_MIB,
    FP32_CANARY_TOLERANCE,
    MAX_DWELL_S,
    PulseFlow,
    PulseState,
)
from organforge.tune.profiler import (
    ProfileResult,
    Profiler,
)
from organforge.tune.sweep import (
    AutoTuner,
    SweepReport,
    SweepSpec,
    VariantReport,
    VERDICTS,
)

# MorningReport is imported lazily to avoid circular import
# from organforge.tune.morning_report import MorningReport, create_morning_report

__all__ = [
    "ProfileResult",
    "Profiler",
    "PulseFlow",
    "PulseState",
    "AutoTuner",
    "SweepSpec",
    "SweepReport",
    "VariantReport",
    "VERDICTS",
    "DEFAULT_RAM_REDLINE_MIB",
    "DEFAULT_VRAM_REDLINE_MIB",
    "DEFAULT_PROCESS_REDLINE",
    "MAX_DWELL_S",
    "FP32_CANARY_TOLERANCE",
    # "MorningReport",
    # "create_morning_report",
]
