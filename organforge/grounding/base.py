"""Grounding mode base class + deferred modes (README §4.2; TODO deferred after G7).

`exact_parser` (M4-2) is the deterministic, checkable default. `sensory_socket`
and `host_extract` are deferred grounding modes: they require model/training
integration (host-hidden→CoreInput map, or host-propose + core-verify) and are
shipped disabled behind the `experimental.grounding.*` flags.

All classes here are pure stdlib and import cleanly with no model, no training
deps, no network. A real sensory_socket map or host_extract verify callable is
injected at construction; without one, the mode is unusable (HOLD) until the
pre-registered grounding panel passes ≥ floor.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Any, Callable
from organforge.grounding.exact_parser import (
    CoreInput,
    GroundingPanelResult,
)


class Grounding:
    """Base class for a grounding mode.
    Subclasses set `mode` and implement `parse(text) -> CoreInput` and
    `run_panel() -> GroundingPanelResult`. exact_parser requires N/N (DET);
    sensory_socket / host_extract require held-out accuracy ≥ floor.
    """
    mode: str = "grounding"
    floor: float = 0.90
    def parse(self, text: str) -> CoreInput:
        raise NotImplementedError
    def run_panel(self) -> GroundingPanelResult:
        raise NotImplementedError
    def meets_floor(self, result: GroundingPanelResult) -> bool:
        return result.meets_floor


@dataclass
class SensorySocketGrounding(Grounding):
    """sensory_socket grounding: a trained map host-hidden-vector -> CoreInput.

    Admission requires held-out *wild* grounding accuracy ≥ floor vs
    core-verified answers (README §4.2). Structurally, `map_fn` converts a
    host hidden-state vector into a CoreInput; fixtures supply
    (hidden_vector, expected CoreInput) pairs used by the grounding panel.
    Without a trained map_fn the mode is unusable (HOLD).
    """
    mode: str = "sensory_socket"
    map_fn: Callable[[list[float]], CoreInput] | None = None
    fixtures: list[tuple[list[float], CoreInput]] = field(default_factory=list)

    def parse(self, text: str) -> CoreInput:
        """sensory_socket does not parse raw text; it consumes host hidden
        states. parse() is not applicable — use map_fn on hidden states."""
        raise NotImplementedError(
            "sensory_socket grounding consumes host hidden states via "
            "map_fn, not raw text"
        )

    def run_panel(self) -> GroundingPanelResult:
        """Run the sensory_socket grounding panel: map_fn(hidden) == expected
        CoreInput for every fixture. N/N (DET) required; accuracy ≥ floor."""
        total = len(self.fixtures)
        passed = 0
        if self.map_fn is None:
            return GroundingPanelResult(
                total=total, passed=0, floor=self.floor, mode=self.mode,
            )
        for hidden, expected in self.fixtures:
            try:
                actual = self.map_fn(list(hidden))
            except Exception:  # noqa: BLE001 — map failure counts as fail
                actual = None
            if actual == expected:
                passed += 1
        return GroundingPanelResult(
            total=total, passed=passed, floor=self.floor, mode=self.mode,
        )


@dataclass
class HostExtractGrounding(Grounding):
    """host_extract grounding: host proposes fields, core verifies.

    The host proposes field values from raw text; the core verifies them.
    Accuracy is measured against core-verified answers; must be ≥ floor for
    admission (README §4.2). `propose_fn` maps text -> proposed fields dict;
    `verify_fn` checks a proposed field set against the expected CoreInput.
    """
    mode: str = "host_extract"
    propose_fn: Callable[[str], dict[str, Any]] | None = None
    verify_fn: Callable[[dict[str, Any], CoreInput], bool] | None = None
    fixtures: list[tuple[str, CoreInput]] = field(default_factory=list)

    def parse(self, text: str) -> CoreInput:
        """Host-extract: host proposes fields; without verify_fn the result
        is unverified (degraded). Returns a CoreInput of the proposal."""
        if self.propose_fn is None:
            return CoreInput(fields={})
        return CoreInput(fields=self.propose_fn(text))

    def run_panel(self) -> GroundingPanelResult:
        """Run the host_extract grounding panel: for each fixture, host
        proposes fields and core verifies against expected. Accuracy =
        verified / total; must be ≥ floor."""
        total = len(self.fixtures)
        verified = 0
        if self.propose_fn is None or self.verify_fn is None:
            return GroundingPanelResult(
                total=total, passed=0, floor=self.floor, mode=self.mode,
            )
        for text, expected in self.fixtures:
            try:
                proposed = self.propose_fn(text)
                ok = self.verify_fn(proposed, expected)
            except Exception:  # noqa: BLE001 — propose/verify failure = fail
                ok = False
            if ok:
                verified += 1
        return GroundingPanelResult(
            total=total, passed=verified, floor=self.floor, mode=self.mode,
        )


__all__ = [
    "Grounding",
    "SensorySocketGrounding",
    "HostExtractGrounding",
]
