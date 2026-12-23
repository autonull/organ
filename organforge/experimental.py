"""Feature flags for gated tracks (README §2.1, §6.3, §9.1, §10.6; TODO M7-3).

All `experimental.*` flags ship **disabled** (default `False`). This module is
the single enforcement point for definition-of-done rule #3: no
`experimental.*` flag defaults to `true`. Default builds never exercise any
gated track; a flag must be explicitly enabled (and its pre-registered
acceptance gate must pass) before the track is exercised.

Tracks (README):
- `experimental.composition` — simultaneous multi-organ composition (§6.3).
  Requires a pairwise interference matrix, KL-under-composition and a
  pre-registered `S-comp` spec before enabling.
- `experimental.autonomy` — fully unattended induction (§9.1, §10.6).
  Enabled only after the S10-G1 gate (M7-1) passes.
- `experimental.genesis` — from-scratch transformer training (§7.6).
  Research/educational only; never a capability route on modest hardware.
- `experimental.adapter.vllm` — vLLM (AWQ/GPTQ/FP8) backend adapter (§2.1).
  Added after G7; disabled by default.
- `experimental.adapter.ollama` — Ollama / LM Studio embed-only adapter (§2.1).
  Added after G7; disabled by default.
- `experimental.adapter.cloud_byok` — Cloud BYOK degraded adapter (§2.1).
  Added after G7; disabled by default.
- `experimental.adapter.mamba` — Mamba/SSM native adapter (§2.1).
  Added after G7; disabled by default.
- `experimental.grounding.sensory_socket` — sensory_socket grounding mode (§4.2).
  Added after G7, once exact_parser is the proven default.
- `experimental.grounding.host_extract` — host_extract grounding mode (§4.2).
  Added after G7, once exact_parser is the proven default.
- `experimental.tune.profiler` — auto-tuner profiler (§11).
  Added after G7; cost metrics feed receipt `cost` column.
- `experimental.tune.pulseflow` — PulseFlow homeostasis monitor (§11).
  Added after G7; feeds the `agent_brief` dashboard endpoint.
- `experimental.tune.sweep` — pre-registered auto-tuner sweeps (§11).
  Added after G7; proposals require GUIDED approval / AUTONOMOUS gate.
- `experimental.eval.bfcl` — BFCL function-calling benchmark loader (§13).
  Optional loader; added after G7, disabled by default.
- `experimental.eval.tau_bench` — τ-bench benchmark loader (§13).
  Optional loader; added after G7, disabled by default.
- Standard loaders BBH, CRUXEval-O/I, HumanEval, GSM8K (§13) ship with the
  eval harness and are available once the `organforge.eval` package is used;
  they are part of the deferred §13 track and require no network (synthetic
  local fixtures only).
"""

from __future__ import annotations

# Default state of every experimental flag. Every entry must be False.
DEFAULTS: dict[str, bool] = {
    "experimental.composition": False,
    "experimental.autonomy": False,
    "experimental.genesis": False,
    # Deferred adapters (README §2.1) — added after G7, disabled by default.
    "experimental.adapter.vllm": False,
    "experimental.adapter.ollama": False,
    "experimental.adapter.cloud_byok": False,
    "experimental.adapter.mamba": False,
    # Deferred grounding modes (README §4.2) — added after G7.
    "experimental.grounding.sensory_socket": False,
    "experimental.grounding.host_extract": False,
    # Deferred auto-tuner suite (README §11) — added after G7.
    "experimental.tune.profiler": False,
    "experimental.tune.pulseflow": False,
    "experimental.tune.sweep": False,
    # Deferred eval-harness loaders (README §13) — added after G7.
    "experimental.eval.bfcl": False,
    "experimental.eval.tau_bench": False,
}

# Mutable runtime overrides (start from defaults). Consulted via is_enabled().
_STATE: dict[str, bool] = dict(DEFAULTS)


def defaults() -> dict[str, bool]:
    """Return the factory defaults (copy). All values are False."""
    return dict(DEFAULTS)


def all_defaults_disabled() -> bool:
    """True iff every experimental flag defaults to False (def. of done #3)."""
    return all(enabled is False for enabled in DEFAULTS.values())


def is_enabled(name: str) -> bool:
    """Return whether research track *name* is enabled at runtime."""
    if name not in DEFAULTS:
        raise KeyError(f"unknown experimental flag: {name!r}")
    return bool(_STATE[name])


def set_enabled(name: str, enabled: bool) -> None:
    """Enable/disable research track *name* (test/administrator use only)."""
    if name not in DEFAULTS:
        raise KeyError(f"unknown experimental flag: {name!r}")
    _STATE[name] = bool(enabled)


def reset_defaults() -> None:
    """Restore all experimental flags to their disabled defaults."""
    _STATE.clear()
    _STATE.update(DEFAULTS)


__all__ = [
    "DEFAULTS",
    "all_defaults_disabled",
    "defaults",
    "is_enabled",
    "reset_defaults",
    "set_enabled",
]
