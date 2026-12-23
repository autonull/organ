"""Eval harness loaders (README §13; TODO deferred after G7).

Benchmark loaders for OrganForge capability evaluation. Loaders produce
`BenchmarkItem` records (input + reference answer) and support a leakage
audit (item-hash + entity-name overlap vs training = 0, programmatic,
pre-run).

All loaders here work with deterministic, synthetic local fixtures — no
model download, no network, no GPU. Real benchmark downloads are the
integration path and are skipped without the appropriate fixture/env.

Optional loaders (README marks them "optional") are gated behind
`experimental.eval.*` flags:
  - `experimental.eval.bfcl`   — BFCL function-calling benchmark
  - `experimental.eval.tau_bench` — τ-bench benchmark

Standard loaders (BBH, CRUXEval-O/I, HumanEval, GSM8K) are available
through `LoaderRegistry` once the `organforge.eval` package is imported.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from hashlib import sha256
from typing import Any, Callable, Protocol, runtime_checkable


@dataclass(frozen=True)
class BenchmarkItem:
    """A single benchmark record.

    *input* is the prompt presented to the model; *reference* is the gold
    answer used by graders. *metadata* carries subtask, difficulty, source
    file, etc.
    """
    id: str
    family: str
    input: str
    reference: str
    metadata: dict[str, Any] = field(default_factory=dict)

    def item_hash(self) -> str:
        """Stable hash of the input for leakage detection."""
        return sha256(
            f"{self.family}|{self.id}|{self.input}".encode("utf-8")
        ).hexdigest()


@dataclass(frozen=True)
class LeakageAudit:
    """Programmatic leakage audit vs a training set (README §13).

    item_overlap: number of benchmark items whose input hash matches a
    training item. name_overlap: number of entity names shared. Both must be
    0 pre-run; otherwise the panel HOLDs.
    """
    item_overlap: int
    name_overlap: int
    clean: bool

    @classmethod
    def compute(
        cls,
        benchmark: list[BenchmarkItem],
        training: list[BenchmarkItem],
    ) -> "LeakageAudit":
        bench_hashes = {it.item_hash() for it in benchmark}
        train_hashes = {it.item_hash() for it in training}
        item_overlap = len(bench_hashes & train_hashes)

        bench_names = _entity_names(benchmark)
        train_names = _entity_names(training)
        name_overlap = len(bench_names & train_names)

        return cls(
            item_overlap=item_overlap,
            name_overlap=name_overlap,
            clean=(item_overlap == 0 and name_overlap == 0),
        )


def _entity_names(items: list[BenchmarkItem]) -> set[str]:
    """Crude entity-name extraction: capitalized word tokens."""
    names: set[str] = set()
    for it in items:
        for token in it.input.split() + it.reference.split():
            if token and token[0].isupper() and token.isalpha():
                names.add(token)
    return names


@dataclass(frozen=True)
class PanelResult:
    """Result of running one benchmark family through an eval panel.

    accuracy: fraction graded correct. cost: receipt `cost`-compatible dict
    (latency, tokens, etc.) emitted for the run. leakage: pre-run audit.
    """
    family: str
    total: int
    passed: int
    accuracy: float
    cost: dict[str, Any]
    leakage: LeakageAudit
    met_floor: bool
    floor: float

    @property
    def passes(self) -> bool:
        return self.met_floor and self.leakage.clean


@runtime_checkable
class BenchmarkLoader(Protocol):
    """Loads a benchmark family into BenchmarkItem records.

    Implementations must be deterministic and must not require network or a
    real model at load time. `leakage_audit` compares against a training set
    and returns a `LeakageAudit`.
    """
    id: str
    family: str

    def load(self) -> list[BenchmarkItem]:
        ...

    def leakage_audit(self, training: list[BenchmarkItem]) -> LeakageAudit:
        ...


class LoaderRegistry:
    """Registers BenchmarkLoader implementations and runs panels."""

    def __init__(self) -> None:
        self._loaders: dict[str, BenchmarkLoader] = {}

    def register(self, loader: BenchmarkLoader) -> None:
        self._loaders[loader.id] = loader

    def get(self, loader_id: str) -> BenchmarkLoader | None:
        return self._loaders.get(loader_id)

    def list(self) -> list[str]:
        return sorted(self._loaders.keys())


def default_loader_registry() -> LoaderRegistry:
    """Registry with all standard loaders registered."""
    from organforge.eval.bbh import BBHLoader
    from organforge.eval.crux_eval import CRUXEvalLoader
    from organforge.eval.gsm8k import GSM8KLoader
    from organforge.eval.human_eval import HumanEvalLoader

    registry = LoaderRegistry()
    for loader in (
        BBHLoader(),
        CRUXEvalLoader(),
        GSM8KLoader(),
        HumanEvalLoader(),
    ):
        registry.register(loader)
    return registry


__all__ = [
    "BenchmarkItem",
    "LeakageAudit",
    "PanelResult",
    "BenchmarkLoader",
    "LoaderRegistry",
    "default_loader_registry",
]
