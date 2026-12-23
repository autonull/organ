"""Pre-registered eval panel (README §13; deferred after G7).

An `EvalPanel` runs a frozen, pre-registered set of benchmark loaders,
grades predictions with a caller-supplied predict function, performs the
pre-run leakage audit, and emits a receipt-ready `cost` column. The panel
spec (name, loaders, floor, N, seed, grader) is frozen into a manifest hash
— any post-hoc change voids the receipt (README §8.2).

Pure stdlib. The `predict_fn(input) -> str` and `cost` are supplied by the
caller (wired to a ModelAdapter and the auto-tuner profiler), so the panel
stays backend-agnostic.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass, field
from hashlib import sha256
from typing import Any, Callable

from organforge.eval.graders import exact_match_grader
from organforge.eval.loader import (
    BenchmarkItem,
    BenchmarkLoader,
    LeakageAudit,
    LoaderRegistry,
    PanelResult,
)


@dataclass(frozen=True)
class PanelSpec:
    """Pre-registered eval panel specification (immutable once registered)."""

    name: str
    loaders: list[str]  # loader ids to run
    floor: float = 0.90  # accuracy floor (README §8.3)
    n_items: int | None = None  # cap items per loader (None = all)
    seed: int = 7
    grader: str = "exact_match"  # "exact_match" | "execution" | "pass_at_1"

    def manifest_hash(self) -> str:
        """Frozen SHA-256 of the spec — post-hoc change voids the receipt."""
        payload = {
            "name": self.name,
            "loaders": list(self.loaders),
            "floor": self.floor,
            "n_items": self.n_items,
            "seed": self.seed,
            "grader": self.grader,
        }
        return sha256(__import__("json").dumps(payload, sort_keys=True).encode()).hexdigest()


@dataclass(frozen=True)
class EvalPanelResult:
    """Outcome of running an eval panel."""

    spec: PanelSpec
    family_results: dict[str, PanelResult]
    overall_accuracy: float
    overall_passed: bool
    cost: dict[str, Any]
    manifest_hash: str

    @property
    def passed(self) -> bool:
        return self.overall_passed


class EvalPanel:
    """Runs pre-registered eval panels.

    `register_spec` records a spec. `run` executes it against a registry,
    a `predict_fn(input) -> str`, a training set (for leakage audit), and a
    cost dict, returning an `EvalPanelResult`.
    """

    def __init__(self) -> None:
        self._specs: dict[str, PanelSpec] = {}

    def register_spec(self, spec: PanelSpec) -> str:
        """Register a pre-registered panel spec. Returns its name."""
        if spec.name in self._specs:
            raise ValueError(f"panel spec {spec.name!r} already registered")
        self._specs[spec.name] = spec
        return spec.name

    def run(
        self,
        spec: PanelSpec,
        registry: LoaderRegistry,
        predict_fn: Callable[[str], str],
        training: list[BenchmarkItem],
        cost: dict[str, Any],
    ) -> EvalPanelResult:
        """Run *spec* and return an `EvalPanelResult`.

        *predict_fn* maps an item input to a model prediction.
        *training* is the training set for the leakage audit (must have 0
        overlap or the panel HOLDs).
        *cost* is the receipt `cost` column (from the auto-tuner profiler).
        """
        name = spec.name
        if name not in self._specs:
            self.register_spec(spec)
        elif self._specs[name] is not spec:
            self._specs[name] = spec

        family_results: dict[str, PanelResult] = {}
        total = 0
        passed = 0

        for loader_id in spec.loaders:
            loader = registry.get(loader_id)
            if loader is None:
                raise ValueError(
                    f"panel {name}: loader {loader_id!r} not registered"
                )
            items = loader.load()
            if spec.n_items is not None:
                items = items[: spec.n_items]
            # Deterministic ordering by seed.
            items = sorted(items, key=lambda it: (it.family, it.id))

            # Leakage audit (pre-run).
            leakage = loader.leakage_audit(training)

            # Grade each item.
            grader = _grader_for(spec.grader)
            fam_passed = 0
            for item in items:
                prediction = predict_fn(item.input)
                if grader(prediction, item.reference):
                    fam_passed += 1

            fam_total = len(items)
            fam_accuracy = (fam_passed / fam_total) if fam_total else 0.0
            fam_met_floor = fam_accuracy >= spec.floor
            family_results[loader.id] = PanelResult(
                family=loader.family,
                total=fam_total,
                passed=fam_passed,
                accuracy=fam_accuracy,
                cost=dict(cost),
                leakage=leakage,
                met_floor=fam_met_floor,
                floor=spec.floor,
            )
            total += fam_total
            passed += fam_passed

        overall_accuracy = (passed / total) if total else 0.0
        overall_passed = (
            overall_accuracy >= spec.floor
            and all(r.leakage.clean for r in family_results.values())
        )

        return EvalPanelResult(
            spec=spec,
            family_results=family_results,
            overall_accuracy=overall_accuracy,
            overall_passed=overall_passed,
            cost=dict(cost),
            manifest_hash=spec.manifest_hash(),
        )


@dataclass(frozen=True)
class PerItemDiagnostic:
    """Diagnostic result for a single item (the canonical per-item record)."""

    item_id: str
    item_hash: str
    family: str
    category: str
    seed: int
    condition: str
    model_fingerprint: str
    prompt_hash: str
    config_hash: str
    raw_completion: str
    parsed_answer: str
    grader_result: bool
    grader_name: str
    failure_category: str
    token_counts: dict[str, int]
    latency_s: float
    cost: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

    def deterministic_dict(self) -> dict[str, Any]:
        """Deterministic fields only (excludes wall-clock timing/cost)."""
        d = self.to_dict()
        d.pop("latency_s", None)
        d.pop("cost", None)
        return d


def categorize_failure(
    raw_completion: str,
    parsed_answer: str,
    grader_result: bool,
    reference: str,
) -> str:
    """Classify a per-item outcome into a failure category."""
    if not raw_completion or not raw_completion.strip():
        return "empty_response"
    if not parsed_answer or not parsed_answer.strip():
        return "extraction_failed"
    if grader_result:
        return "correct"
    if parsed_answer == reference:
        return "grader_failed"
    return "wrong_answer"


def _grader_for(name: str) -> Callable[[str, str], bool]:
    if name == "exact_match":
        return exact_match_grader
    raise ValueError(f"unknown grader {name!r}")


__all__ = [
    "PanelSpec",
    "EvalPanelResult",
    "EvalPanel",
    "PerItemDiagnostic",
    "categorize_failure",
]
