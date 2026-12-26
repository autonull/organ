#!/usr/bin/env python3
"""TODO10 W3 E1 — Measured energy for the P2 economics arms via NVML.

Reads GPU power from the real NVML sensor (`libnvidia-ml.so.1`) with ctypes
while re-running the P2 arms.  Energy is the trapezoidal integral of measured
power samples; if the sensor is absent or unreliable, all joules stay null and
no estimate is fabricated.  Soundness invariants are unchanged.
"""

from __future__ import annotations

import argparse
import ctypes
import json
import math
import sys
import threading
import time
from pathlib import Path
from typing import Any, Callable

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.grounding.cpr import certify_core
from organforge.grounding.t9_verifier import certify
from organforge.train.socket_train import TorchSocket, host_fingerprint

from tools.run_certified_economics import (
    ECONOMICS_TASKS, SEALED_SOCKETS, _arm_cost, _items,
)
from tools.run_t9_1_hybrid import _generate_batch
from tools.t10_common import BUS_LOCK, ROOT, load_host, seal_bundle


def integrate_power_samples(samples: list[tuple[float, float]],
                            interval_s: float) -> dict[str, Any]:
    """Trapezoidal integral over measured (timestamp, watts) samples."""
    clean = sorted(
        (float(t), float(w)) for t, w in samples
        if w is not None and math.isfinite(float(w)) and float(w) > 0
    )
    if len(clean) < 2:
        return {"reliable": False, "reason": "insufficient_samples",
                "samples_n": len(clean), "joules": None}
    times = [t for t, _ in clean]
    powers = [w for _, w in clean]
    gaps = [times[i + 1] - times[i] for i in range(len(times) - 1)]
    max_gap = max(gaps) if gaps else 0.0
    duration = times[-1] - times[0]
    energy = sum(
        (powers[i] + powers[i + 1]) / 2.0 * (times[i + 1] - times[i])
        for i in range(len(powers) - 1)
    )
    reliable = bool(
        duration > 0
        and max_gap <= max(1.0, interval_s * 5.0)
        and all(0.0 < w < 5000.0 for w in powers)
    )
    return {
        "samples_n": len(clean),
        "duration_s": round(duration, 6),
        "mean_power_w": round(sum(powers) / len(powers), 6),
        "min_power_w": round(min(powers), 6),
        "max_power_w": round(max(powers), 6),
        "max_gap_s": round(max_gap, 6),
        "energy_j": round(energy, 6),
        "joules": round(energy, 6) if reliable else None,
        "reliable": reliable,
        "reason": "measured_nvml_samples" if reliable else "sampling_gap_or_range_unreliable",
        "method": "trapezoidal_integral_of_measured_power_samples",
    }


class NvmlPowerSampler:
    """Minimal ctypes wrapper around NVML power readings (no extra packages)."""

    def __init__(self, device_index: int = 0, interval_s: float = 0.05):
        self.device_index = device_index
        self.interval_s = interval_s
        self.lib = None
        self.handle = None
        self.available = False
        self.info: dict[str, Any] = {
            "source": "unavailable", "library": "libnvidia-ml.so.1",
            "device_index": device_index, "device_name": None,
            "power_limit_w": None, "error": None,
        }
        try:
            self.lib = ctypes.CDLL("libnvidia-ml.so.1")
            if self.lib.nvmlInit_v2() != 0:
                raise RuntimeError("nvmlInit_v2 failed")
            count = ctypes.c_uint()
            if self.lib.nvmlDeviceGetCount_v2(ctypes.byref(count)) != 0:
                raise RuntimeError("nvmlDeviceGetCount_v2 failed")
            if device_index >= int(count.value):
                raise RuntimeError(f"device index {device_index} >= count {count.value}")
            handle = ctypes.c_void_p()
            if self.lib.nvmlDeviceGetHandleByIndex_v2(
                ctypes.c_uint(device_index), ctypes.byref(handle)
            ) != 0:
                raise RuntimeError("nvmlDeviceGetHandleByIndex_v2 failed")
            self.handle = handle
            name = ctypes.create_string_buffer(128)
            if self.lib.nvmlDeviceGetName(handle, name, 128) == 0:
                dev_name = name.value.decode("utf-8", errors="replace")
            else:
                dev_name = None
            limit = ctypes.c_uint()
            if self.lib.nvmlDeviceGetPowerManagementLimit(
                handle, ctypes.byref(limit)
            ) == 0:
                limit_w = round(limit.value / 1000.0, 3)
            else:
                limit_w = None
            probe = ctypes.c_uint()
            if self.lib.nvmlDeviceGetPowerUsage(
                handle, ctypes.byref(probe)
            ) != 0:
                raise RuntimeError("nvmlDeviceGetPowerUsage failed")
            self.available = True
            self.info = {
                "source": "nvml", "library": "libnvidia-ml.so.1",
                "device_index": device_index, "device_name": dev_name,
                "power_limit_w": limit_w, "error": None,
            }
        except Exception as exc:  # noqa: BLE001 - report sensor unavailability
            self.info["error"] = f"{type(exc).__name__}:{exc}"
            self.available = False
            self.shutdown()

    def shutdown(self) -> None:
        if self.lib is not None:
            try:
                self.lib.nvmlShutdown()
            except Exception:  # noqa: BLE001
                pass
            self.lib = None
        self.handle = None

    def read_power_w(self) -> float | None:
        if not self.available or self.lib is None or self.handle is None:
            return None
        value = ctypes.c_uint()
        try:
            rc = self.lib.nvmlDeviceGetPowerUsage(
                self.handle, ctypes.byref(value)
            )
        except Exception:  # noqa: BLE001
            return None
        if rc != 0:
            return None
        return value.value / 1000.0

    def sample_during(self, fn: Callable[[], Any]) -> tuple[Any, float, dict[str, Any]]:
        if not self.available:
            start = time.perf_counter()
            result = fn()
            wall = time.perf_counter() - start
            return result, wall, {
                "reliable": False, "reason": "sensor_unavailable",
                "samples_n": 0, "joules": None, "energy_j": None,
                "method": "not_measured",
            }
        samples: list[tuple[float, float]] = []
        ready = threading.Event()
        stop = threading.Event()

        def _loop() -> None:
            while True:
                t = time.perf_counter()
                w = self.read_power_w()
                if w is not None:
                    samples.append((t, w))
                ready.set()
                if stop.wait(self.interval_s):
                    break

        thread = threading.Thread(target=_loop, daemon=True)
        thread.start()
        ready.wait(timeout=2.0)
        start = time.perf_counter()
        result = fn()
        wall = time.perf_counter() - start
        stop.set()
        thread.join(timeout=2.0)
        final = self.read_power_w()
        if final is not None:
            samples.append((time.perf_counter(), final))
        energy = integrate_power_samples(samples, self.interval_s)
        energy["observed_wall_s"] = round(wall, 6)
        return result, wall, energy


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int)
    p.add_argument("--n-per-task", type=int, default=60)
    p.add_argument("--max-new", type=int, default=96)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--batch-size", type=int, default=24)
    p.add_argument("--device-index", type=int, default=0)
    p.add_argument("--sample-interval-ms", type=float, default=50.0)
    p.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    p.add_argument("--output", default="artifacts/todo9/t9_24_measured_energy")
    a = p.parse_args(argv)
    device = ("cuda" if a.device == "auto" and __import__("torch").cuda.is_available()
              else "cpu" if a.device == "auto" else a.device)
    bus_layer = a.bus_layer or BUS_LOCK[a.host]
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    sampler = NvmlPowerSampler(
        device_index=a.device_index,
        interval_s=max(0.005, a.sample_interval_ms / 1000.0),
    )
    sensor = {
        **sampler.info,
        "sample_interval_s": round(sampler.interval_s, 6),
        "integration_method": "trapezoidal_integral_of_measured_power_samples",
    }
    rows = _items(a.n_per_task)
    import torch

    adapter = load_host(a.host, bus_layer, 0, device)
    adapter.set_chat_template(False)
    fp_before = host_fingerprint(adapter.model)

    # Arm 1: frozen host generation (no socket).
    host_texts, host_wall, host_energy = sampler.sample_during(
        lambda: _generate_batch(
            adapter.model, adapter, OrganHook(None, scale=a.scale),
            [r["prompt"] for r in rows], max_new=a.max_new, temperature=0.0,
            seed=0, active=False, batch_size=a.batch_size,
        )
    )
    host_correct = host_certified = host_tokens = 0
    for r, text in zip(rows, host_texts):
        res = certify(r["task"], r["prompt"], text, r["expected"])
        host_correct += int(res["answer_ok"])
        host_certified += int(res["certified"])
        host_tokens += len(adapter._encode_ids(text, use_chat_template=False))
    host_arm = _arm_cost(rows, generated_tokens=host_tokens, wall_s=host_wall,
                         correct=host_correct, certified=host_certified)

    # Arm 2: learned-socket steering (TODO9 sealed sockets, rule=per_step).
    def _run_socket_arm() -> list[dict[str, Any]]:
        socket_rows: list[dict[str, Any]] = []
        for task in ECONOMICS_TASKS:
            ckpt = torch.load(SEALED_SOCKETS[task], map_location="cpu",
                              weights_only=False)
            socket = TorchSocket(
                adapter.d_model, rank=8, b_init="fixed", b_seed=0
            ).to(device=device, dtype=torch.float32)
            socket.load_state_dict(ckpt)
            hook = OrganHook(socket, scale=a.scale, rule="per_step", active=True)
            handle = register_organ_hook(adapter, bus_layer, hook)
            try:
                task_rows = [r for r in rows if r["task"] == task]
                texts = _generate_batch(
                    adapter.model, adapter, hook,
                    [r["prompt"] for r in task_rows],
                    max_new=a.max_new, temperature=0.0, seed=0, active=True,
                    batch_size=a.batch_size,
                )
                for r, text in zip(task_rows, texts):
                    res = certify(task, r["prompt"], text, r["expected"])
                    socket_rows.append({
                        "task": task, "prompt": r["prompt"], "text": text, **res,
                    })
            finally:
                handle.remove()
        return socket_rows

    socket_rows, socket_wall, socket_energy = sampler.sample_during(_run_socket_arm)
    socket_correct = sum(int(r["answer_ok"]) for r in socket_rows)
    socket_certified = sum(int(r["certified"]) for r in socket_rows)
    socket_tokens = sum(
        len(adapter._encode_ids(r["text"], use_chat_template=False))
        for r in socket_rows
    )
    socket_arm = _arm_cost(rows, generated_tokens=socket_tokens, wall_s=socket_wall,
                           correct=socket_correct, certified=socket_certified)

    # Arm 3: exact-core certified delegation (CPU-only; no host generation).
    def _run_delegation_arm() -> list[dict[str, Any]]:
        delegation_rows = []
        for r in rows:
            cert = certify_core(r["task"], r["prompt"], r["derivation"],
                                r["expected"])
            delegation_rows.append({
                "task": r["task"], "prompt": r["prompt"],
                "expected": r["expected"], "certified": cert["certified"],
                "reason": cert["reason"],
                "derivation_sha256": cert["derivation_sha256"],
                "core_spec_sha256": cert["core_spec_sha256"],
            })
        return delegation_rows

    delegation_rows, delegation_wall, delegation_energy = sampler.sample_during(
        _run_delegation_arm
    )
    delegation_certified = sum(int(r["certified"]) for r in delegation_rows)
    delegation_arm = _arm_cost(
        rows, generated_tokens=0, wall_s=delegation_wall,
        correct=delegation_certified, certified=delegation_certified,
    )
    delegation_arm["host_fingerprint"] = fp_before
    delegation_arm["derivation_tokens"] = sum(
        len(adapter._encode_ids(r["derivation"], use_chat_template=False))
        for r in rows
    )

    fp_after = host_fingerprint(adapter.model)
    grads_all_none = all(p.grad is None for p in adapter.model.parameters())
    sampler.shutdown()

    # Attach measured energy; null when sensor absent/unreliable (no estimates).
    gpu_energies = {"host_generation": host_energy,
                    "socket_steering": socket_energy}
    sensor_ok = sensor["source"] == "nvml"
    gpu_reliable = all(e.get("reliable") for e in gpu_energies.values())
    measured_mode = sensor_ok and gpu_reliable
    for name, arm, energy in (
        ("host_generation", host_arm, host_energy),
        ("socket_steering", socket_arm, socket_energy),
        ("certified_delegation", delegation_arm, delegation_energy),
    ):
        cpu_only = name == "certified_delegation"
        enough_window = (energy.get("duration_s") or 0.0) >= 0.5
        if (measured_mode and energy.get("reliable")
                and energy.get("joules") is not None
                and (not cpu_only or enough_window)):
            arm["joules"] = energy["joules"]
        else:
            arm["joules"] = None
        arm["energy"] = {
            k: energy.get(k) for k in (
                "samples_n", "duration_s", "mean_power_w", "min_power_w",
                "max_power_w", "max_gap_s", "energy_j", "joules", "reliable",
                "reason", "method", "observed_wall_s",
            )
        }
        if cpu_only and arm["joules"] is None:
            arm["energy"]["reason"] = (
                "cpu_only_arm_or_below_energy_window; measured GPU energy not assigned"
            )
        arm["gpu_work"] = not cpu_only

    speedup = (host_wall / delegation_wall) if delegation_wall > 0 else float("inf")
    speedup_vs_socket = (
        (socket_wall / delegation_wall) if delegation_wall > 0 else float("inf")
    )

    soundness_unchanged = bool(
        delegation_certified == len(rows)
        and delegation_arm["certified_accuracy"] == 1.0
        and all(r["certified"] for r in delegation_rows)
    )
    invariants = {
        "soundness_unchanged": soundness_unchanged,
        "base_mut_zero": fp_before == fp_after and grads_all_none,
        "sensor_nvml_detected": bool(sensor_ok),
        "measured_values_only": (
            measured_mode
            or all(arm["joules"] is None for arm in (
                host_arm, socket_arm, delegation_arm
            ))
        ),
        "no_fabricated_estimates": all(
            arm["joules"] is None
            or arm["energy"]["method"] == "trapezoidal_integral_of_measured_power_samples"
            for arm in (host_arm, socket_arm, delegation_arm)
        ),
        "gpu_arms_measured_reliable": bool(
            measured_mode
            and host_arm["joules"] is not None
            and socket_arm["joules"] is not None
        ) if sensor_ok else True,
        "null_result_when_sensor_unavailable": bool(
            sensor_ok or all(arm["joules"] is None for arm in (
                host_arm, socket_arm, delegation_arm
            ))
        ),
        "delegation_certified_accuracy_1": (
            delegation_arm["certified_accuracy"] == 1.0
        ),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-measured-energy-v1",
        "verdict": verdict,
        "host": a.host,
        "host_fingerprint": fp_before,
        "bus_layer": bus_layer,
        "split": "curriculum_ood",
        "n_per_task": a.n_per_task,
        "max_new": a.max_new,
        "sensor": sensor,
        "measurement_mode": (
            "measured_nvml" if measured_mode
            else "null_result_sensor_absent_or_unreliable"
        ),
        "arms": {
            "host_generation": host_arm,
            "socket_steering": socket_arm,
            "certified_delegation": delegation_arm,
        },
        "total_measured_gpu_joules": (
            round(host_arm["joules"] + socket_arm["joules"], 6)
            if measured_mode else None
        ),
        "speedup_vs_host_generation": round(speedup, 3),
        "speedup_vs_socket_steering": round(speedup_vs_socket, 3),
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    db = out / "run.db"
    metrics: dict[str, float] = {
        "delegation_certified_accuracy": delegation_arm["certified_accuracy"],
    }
    if host_arm["joules"] is not None:
        metrics["host_generation_joules"] = float(host_arm["joules"])
    if socket_arm["joules"] is not None:
        metrics["socket_steering_joules"] = float(socket_arm["joules"])
    sealed = seal_bundle(db, "measured_energy", report, verdict, metrics)
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    with (out / "per_item.jsonl").open("w", encoding="utf-8") as fh:
        for r, text in zip(rows, host_texts):
            fh.write(json.dumps({
                "arm": "host_generation", "task": r["task"],
                "expected": r["expected"], "text": text,
            }, sort_keys=True) + "\n")
        for r in socket_rows:
            fh.write(json.dumps({"arm": "socket_steering", **r},
                                sort_keys=True) + "\n")
        for r in delegation_rows:
            fh.write(json.dumps({"arm": "certified_delegation", **r},
                                sort_keys=True) + "\n")
    print(json.dumps({
        "verdict": verdict,
        "measurement_mode": report["measurement_mode"],
        "sensor": sensor,
        "arm_joules": {
            k: v["joules"] for k, v in report["arms"].items()
        },
        "total_measured_gpu_joules": report["total_measured_gpu_joules"],
        "invariants": invariants,
        "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
