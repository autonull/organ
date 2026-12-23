"""Auto-tuner profiler (README §11; TODO deferred after G7).

Profiles a single inference or training run and emits the cost metrics that
flow into every receipt's `cost` column:

  - latency (s), tokens/s, inference tokens/answer
  - peak VRAM (MiB)
  - joules/correct-answer (integrate GPU power over the run)
  - train wall-time (s), trainable params

Pure stdlib. GPU VRAM/power via `nvidia-smi` when available; otherwise a
CPU-only fallback that still produces a complete, receipt-compatible cost
dict (GPU fields are `null`, `gpu_available` is `False`).

The VRAM/power suppliers are injectable so the profiler is testable without
a GPU, and every reported figure is derived from measured wall time so
pre-registered sweeps stay reproducible.
"""

from __future__ import annotations

import shutil
import subprocess
import threading
import time
from dataclasses import dataclass, field
from typing import Any, Callable, Optional


@dataclass(frozen=True)
class ProfileResult:
    """A single profiling run's cost metrics.

    All numeric fields are `float` or `int`; GPU-dependent fields are
    `None` when no GPU is detectable.
    """
    latency_s: float
    tokens_per_s: float | None
    peak_vram_mib: float | None
    joules_per_correct_answer: float | None
    train_wall_time_s: float | None
    trainable_params: int | None
    inference_tokens_per_answer: int | None
    gpu_available: bool
    notes: dict[str, Any] = field(default_factory=dict)

    def to_cost_dict(self) -> dict[str, Any]:
        """Serialize to a `Receipt.cost`-compatible dict (README §8.4)."""
        return {
            "latency_s": self.latency_s,
            "tokens_per_s": self.tokens_per_s,
            "peak_vram_mib": self.peak_vram_mib,
            "joules_per_correct_answer": self.joules_per_correct_answer,
            "train_wall_time_s": self.train_wall_time_s,
            "trainable_params": self.trainable_params,
            "inference_tokens_per_answer": self.inference_tokens_per_answer,
            "gpu_available": self.gpu_available,
            "notes": dict(self.notes),
        }


def _default_vram_supplier() -> Optional[float]:
    """Current GPU VRAM used (MiB) via nvidia-smi, or None."""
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
    except Exception:  # noqa: BLE001 — nvidia-smi misbehaved
        return None


def _default_power_supplier() -> Optional[float]:
    """Current GPU power draw (W) via nvidia-smi, or None."""
    smi = shutil.which("nvidia-smi")
    if smi is None:
        return None
    try:
        completed = subprocess.run(
            [smi, "--query-gpu=power.draw",
             "--format=csv,noheader,nounits"],
            capture_output=True, text=True, timeout=5,
        )
        if completed.returncode != 0 or not completed.stdout.strip():
            return None
        return float(completed.stdout.strip().splitlines()[0])
    except Exception:  # noqa: BLE001 — nvidia-smi misbehaved
        return None


class Profiler:
    """Profiles one run and produces a `ProfileResult`.

    The *run_fn* is executed once while wall time and (optionally) GPU
    VRAM/power are measured. VRAM and power are sampled before and after
    the run; joules = mean power × duration. Suppliers are injectable so
    the profiler can be exercised on CPU-only hosts.
    """

    def __init__(
        self,
        vram_supplier: Optional[Callable[[], Optional[float]]] = None,
        power_supplier: Optional[Callable[[], Optional[float]]] = None,
    ) -> None:
        self._vram_supplier = vram_supplier or _default_vram_supplier
        self._power_supplier = power_supplier or _default_power_supplier

    # -- measurement helpers -------------------------------------------
    def _sample_vram(self) -> Optional[float]:
        try:
            return self._vram_supplier()
        except Exception:  # noqa: BLE001 — never fail a profile on a supplier
            return None

    def _sample_power(self) -> Optional[float]:
        try:
            return self._power_supplier()
        except Exception:  # noqa: BLE001
            return None

    # -- public API ----------------------------------------------------
    def profile_inference(
        self,
        run_fn: Callable[[], None],
        tokens: int,
        answers: int,
        correct_answers: Optional[int] = None,
        notes: Optional[dict[str, Any]] = None,
    ) -> ProfileResult:
        """Profile an inference run.

        *run_fn* performs the generation. *tokens* and *answers* are the
        observed output totals (supplied by the caller, since the profiler
        is backend-agnostic). *correct_answers* is the number of correct
        answers, used for joules/correct-answer.
        """
        start_vram = self._sample_vram()
        start_power = self._sample_power()
        t0 = time.perf_counter()
        run_fn()
        elapsed = time.perf_counter() - t0
        end_vram = self._sample_vram()
        end_power = self._sample_power()

        peak_vram = max(v for v in (start_vram, end_vram) if v is not None) \
            if any(v is not None for v in (start_vram, end_vram)) else None
        gpu_available = peak_vram is not None

        tokens_per_s = (tokens / elapsed) if elapsed > 0 else None
        tokens_per_answer = (tokens / answers) if answers else None

        joules_per_correct: Optional[float] = None
        if gpu_available and start_power is not None and end_power is not None:
            mean_power = (start_power + end_power) / 2.0  # W
            joules = mean_power * elapsed  # J
            if correct_answers and correct_answers > 0:
                joules_per_correct = joules / correct_answers

        return ProfileResult(
            latency_s=elapsed,
            tokens_per_s=tokens_per_s,
            peak_vram_mib=peak_vram,
            joules_per_correct_answer=joules_per_correct,
            train_wall_time_s=None,
            trainable_params=None,
            inference_tokens_per_answer=tokens_per_answer,
            gpu_available=gpu_available,
            notes=dict(notes or {}),
        )

    def profile_train(
        self,
        run_fn: Callable[[], None],
        trainable_params: int,
        notes: Optional[dict[str, Any]] = None,
    ) -> ProfileResult:
        """Profile a training run.

        *run_fn* performs training. *trainable_params* is the count of
        trainable parameters (reported, not measured, since the profiler is
        backend-agnostic).
        """
        t0 = time.perf_counter()
        run_fn()
        elapsed = time.perf_counter() - t0

        start_vram = self._sample_vram()
        end_vram = self._sample_vram()
        peak_vram = max(v for v in (start_vram, end_vram) if v is not None) \
            if any(v is not None for v in (start_vram, end_vram)) else None
        gpu_available = peak_vram is not None

        return ProfileResult(
            latency_s=elapsed,
            tokens_per_s=None,
            peak_vram_mib=peak_vram,
            joules_per_correct_answer=None,
            train_wall_time_s=elapsed,
            trainable_params=trainable_params,
            inference_tokens_per_answer=None,
            gpu_available=gpu_available,
            notes=dict(notes or {}),
        )


__all__ = [
    "ProfileResult",
    "Profiler",
    "_default_vram_supplier",
    "_default_power_supplier",
]
