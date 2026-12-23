"""I0 pre-flight determinism harness (README §2.2 C2, §3.1 I0; TODO M0-5).

Before any adapter is registered, the harness proves host determinism on
certified paths. For each probe (prompt + cfg) it runs three bit-identity
checks:

- run-vs-run:        same (prompt, cfg) twice -> identical output
- cached-vs-uncached: same (prompt, cfg) twice (adapter has no cache for the
                      stub; a real adapter serves the second call from cache)
- bs1-vs-padded:     same prompt, batch_size 1 vs batch_size>1 -> identical output

Probes that pass all three are recorded in `certified_paths`. An adapter is
rejected (no silent fallback) if no path is stable.

Zero third-party dependencies.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class PathResult:
    path_id: str
    prompt: str
    cfg: dict[str, Any]
    run_vs_run: bool
    cached_vs_uncached: bool
    bs1_vs_padded: bool

    @property
    def stable(self) -> bool:
        return self.run_vs_run and self.cached_vs_uncached and self.bs1_vs_padded


@dataclass
class I0Report:
    adapter_id: str
    family: str
    certified_paths: list[str] = field(default_factory=list)
    results: list[PathResult] = field(default_factory=list)

    @property
    def stable(self) -> bool:
        return len(self.certified_paths) > 0


class I0DeterminismError(Exception):
    """Raised when an adapter has no certified (bit-identical) paths."""


class I0PreflightHarness:
    """Proves I0 determinism for a ModelAdapter before registration."""

    def __init__(self, adapter) -> None:
        self.adapter = adapter

    def _generate(self, prompt: str, cfg: dict[str, Any]) -> tuple[str, ...]:
        return tuple(self.adapter.generate(prompt, cfg))

    def _check_probe(self, path_id: str, prompt: str,
                     cfg: dict[str, Any]) -> PathResult:
        base = dict(cfg or {})

        # run-vs-run
        run_vs_run = self._generate(prompt, base) == self._generate(prompt, base)

        # cached-vs-uncached: same inputs again (second call may be cached)
        cached_vs_uncached = self._generate(prompt, base) == \
            self._generate(prompt, base)

        # bs1-vs-padded: same prompt, different batch size
        padded_cfg = dict(base, batch_size=4)
        bs1_vs_padded = self._generate(prompt, dict(base, batch_size=1)) == \
            self._generate(prompt, padded_cfg)

        return PathResult(
            path_id=path_id, prompt=prompt, cfg=base,
            run_vs_run=run_vs_run,
            cached_vs_uncached=cached_vs_uncached,
            bs1_vs_padded=bs1_vs_padded,
        )

    def certify(self, probes: list[dict[str, Any]]) -> I0Report:
        """Run every probe; return report with certified (stable) paths."""
        report = I0Report(
            adapter_id=getattr(self.adapter, "id", "unknown"),
            family=getattr(self.adapter, "family", "unknown"),
        )
        for probe in probes:
            path_id = probe.get("path_id", probe.get("prompt", str(len(report.results))))
            result = self._check_probe(
                path_id, probe["prompt"], probe.get("cfg", {})
            )
            report.results.append(result)
            if result.stable:
                report.certified_paths.append(result.path_id)
        return report

    def assert_stable(self, report: I0Report) -> None:
        """Reject the adapter (no silent fallback) if no path is certified."""
        if not report.stable:
            raise I0DeterminismError(
                f"adapter {report.adapter_id!r} ({report.family}) failed I0 "
                f"pre-flight: no bit-identical certified paths "
                f"({len(report.results)} probes run, 0 stable)"
            )


def certified_paths(report: I0Report) -> list[str]:
    """Convenience: list of stable path_ids from an I0Report."""
    return list(report.certified_paths)


__all__ = ["I0PreflightHarness", "I0Report", "PathResult",
           "I0DeterminismError", "certified_paths"]
