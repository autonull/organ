"""M0-5 acceptance: I0 pre-flight determinism harness.

- deterministic stub -> non-empty certified_paths, stable=True, all
  run-vs-run / cached-vs-uncached / bs1-vs-padded pass
- non-deterministic stub -> rejected (I0DeterminismError), no paths
- identical certified_paths across repeated harness runs on the
  deterministic stub (deterministic)
- flipping a cached bit (simulated) -> failure reported
"""

from __future__ import annotations

from organforge.adapters.stub import (
    DeterministicStubAdapter,
    NonDeterministicStubAdapter,
)
from organforge.bus.i0 import I0PreflightHarness, I0DeterminismError


def _probes() -> list[dict]:
    return [
        {"path_id": "p1", "prompt": "the quick brown fox",
         "cfg": {"seed": 7, "max_new": 16}},
        {"path_id": "p2", "prompt": "determinism probe",
         "cfg": {"seed": 3, "max_new": 12}},
        {"path_id": "p3", "prompt": "batch shape check",
         "cfg": {"seed": 11, "max_new": 10, "batch_size": 1}},
    ]


def test_deterministic_stub_fully_certified():
    adapter = DeterministicStubAdapter(id="det-stub")
    harness = I0PreflightHarness(adapter)
    report = harness.certify(_probes())
    assert report.stable is True
    assert report.certified_paths == ["p1", "p2", "p3"]
    for result in report.results:
        assert result.run_vs_run
        assert result.cached_vs_uncached
        assert result.bs1_vs_padded


def test_certified_paths_deterministic_across_runs():
    """Identical certified_paths across repeated harness runs."""
    results = []
    for _ in range(3):
        adapter = DeterministicStubAdapter(id="det-stub")
        harness = I0PreflightHarness(adapter)
        report = harness.certify(_probes())
        results.append(sorted(report.certified_paths))
    assert results[0] == results[1] == results[2] == ["p1", "p2", "p3"]


def test_nondeterministic_stub_rejected():
    """No bit-identical paths -> I0DeterminismError (no silent fallback)."""
    adapter = NonDeterministicStubAdapter()
    harness = I0PreflightHarness(adapter)
    report = harness.certify(_probes())
    assert report.stable is False
    assert report.certified_paths == []
    try:
        harness.assert_stable(report)
    except I0DeterminismError:
        pass
    else:
        raise AssertionError("non-deterministic adapter must be rejected")


def test_cached_bit_flip_reports_failure():
    """Simulating an unstable cache: a probe whose cached run differs is not
    certified."""

    class UnstableCacheAdapter(DeterministicStubAdapter):
        def __init__(self) -> None:
            super().__init__(id="unstable-cache")
            self._calls = 0

        def generate(self, prompt, cfg):
            self._calls += 1
            # First call differs from the second (unstable cache).
            if self._calls % 2 == 1:
                return iter(["tok_9"] * 8)
            return super().generate(prompt, cfg)

    adapter = UnstableCacheAdapter()
    harness = I0PreflightHarness(adapter)
    report = harness.certify(_probes())
    assert report.stable is False
    assert report.certified_paths == []
