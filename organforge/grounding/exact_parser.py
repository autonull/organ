"""exact_parser grounding (README §4.2; TODO M4-2).

Deterministic grounding: `parser_ref(text) -> CoreInput` converts raw input
into a structured CoreInput. Must pass the grounding panel N/N (DET) — below
floor => HOLD, no admission.

Used for structured/synthetic tasks. No training, no model, no network:
stdlib only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable


@dataclass(frozen=True)
class CoreInput:
    """Structured input to a Core: fields + values produced by grounding."""
    fields: dict[str, Any]

    def __eq__(self, other: object) -> bool:
        if not isinstance(other, CoreInput):
            return NotImplemented
        return self.fields == other.fields

    def __hash__(self) -> int:
        return hash(tuple(sorted(self.fields.items())))


@dataclass
class GroundingPanelResult:
    """Result of running the grounding panel."""

    total: int
    passed: int
    floor: float
    mode: str

    @property
    def accuracy(self) -> float:
        return self.passed / self.total if self.total else 0.0

    @property
    def passes_nn(self) -> bool:
        """N/N (DET): every item must pass."""
        return self.total > 0 and self.passed == self.total

    @property
    def meets_floor(self) -> bool:
        return self.accuracy >= self.floor


@dataclass
class ExactParserGrounding:
    """exact_parser grounding: deterministic parser_ref + panel fixtures.

    `parser_ref` maps raw text to a CoreInput. `fixtures` is a list of
    (text, expected CoreInput) pairs used by the grounding panel.
    """

    mode: str = "exact_parser"
    parser_ref: Callable[[str], CoreInput] = field(
        default_factory=lambda: _default_parser_ref
    )
    fixtures: list[tuple[str, CoreInput]] = field(default_factory=list)
    floor: float = 0.90

    def parse(self, text: str) -> CoreInput:
        return self.parser_ref(text)

    def run_panel(self) -> GroundingPanelResult:
        """Run the grounding panel: parser_ref(text) == expected for all fixtures.

        N/N (DET) required: every fixture must match exactly.
        """
        total = len(self.fixtures)
        passed = 0
        for text, expected in self.fixtures:
            try:
                actual = self.parser_ref(text)
            except Exception:  # noqa: BLE001 — parse failure counts as fail
                actual = None
            if actual == expected:
                passed += 1
        return GroundingPanelResult(
            total=total,
            passed=passed,
            floor=self.floor,
            mode=self.mode,
        )


def _default_parser_ref(text: str) -> CoreInput:
    """Default deterministic parser: 'key=value; key=value' -> CoreInput fields.

    Stable: same text => same CoreInput every run.
    """
    fields: dict[str, Any] = {}
    for chunk in text.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "=" in chunk:
            k, v = chunk.split("=", 1)
            fields[k.strip()] = v.strip()
        else:
            fields[chunk.strip()] = True
    return CoreInput(fields=fields)


def run_grounding_panel(
    parser_ref: Callable[[str], CoreInput],
    fixtures: list[tuple[str, CoreInput]],
    floor: float = 0.90,
) -> GroundingPanelResult:
    """Convenience: run the grounding panel with a parser_ref + fixtures."""
    grounding = ExactParserGrounding(
        mode="exact_parser", parser_ref=parser_ref, fixtures=list(fixtures), floor=floor,
    )
    return grounding.run_panel()


__all__ = [
    "CoreInput",
    "ExactParserGrounding",
    "GroundingPanelResult",
    "run_grounding_panel",
    "_default_parser_ref",
]
