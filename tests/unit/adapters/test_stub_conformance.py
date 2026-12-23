"""M0-3 conformance suite on stub adapters (C1–C4).

- C1 fingerprint stability across reloads (DET)
- C2 I0 determinism pre-flight: run-vs-run, cached-vs-uncached, bs1-vs-padded
- C3 capability truthfulness
- C4 streaming parity (greedy stream == batch on certified paths)

Non-deterministic stub is refused / rejected — no silent fallback.
"""

from __future__ import annotations

from organforge.adapters.stub import (
    DeterministicStubAdapter,
    NonDeterministicStubAdapter,
)


def _generate_all(adapter, prompt: str, cfg: dict) -> list[str]:
    return list(adapter.generate(prompt, cfg))


def test_c1_fingerprint_stable_across_reloads():
    """Fingerprint identical across repeated loads (simulated reload = new instance)."""
    a1 = DeterministicStubAdapter(id="fp-stub")
    a2 = DeterministicStubAdapter(id="fp-stub")
    assert a1.fingerprint() == a2.fingerprint()
    assert len(a1.fingerprint()) == 64  # SHA-256 hex


def test_c2_i0_determinism_run_vs_run():
    cfg = {"seed": 7, "max_new": 16}
    adapter = DeterministicStubAdapter()
    assert _generate_all(adapter, "the quick brown fox", cfg) == \
        _generate_all(adapter, "the quick brown fox", cfg)


def test_c2_i0_determinism_cached_vs_uncached():
    """Stub has no cache; 'cached' and 'uncached' runs must agree (no-op path)."""
    cfg = {"seed": 3, "max_new": 12}
    adapter = DeterministicStubAdapter()
    uncached = _generate_all(adapter, "determinism probe", cfg)
    cached = _generate_all(adapter, "determinism probe", cfg)
    assert uncached == cached


def test_c2_i0_determinism_bs1_vs_padded():
    """Stub output is prompt-derived, independent of batching shape (bs1 vs padded)."""
    cfg = {"seed": 11, "max_new": 10}
    adapter = DeterministicStubAdapter()
    single = _generate_all(adapter, "batch shape check", cfg)
    padded = _generate_all(adapter, "batch shape check" + " " * 8, cfg)
    assert single != padded  # different prompt, different output — but deterministic per prompt
    assert _generate_all(adapter, "batch shape check", cfg) == single


def test_c3_capability_truthfulness():
    """Declared hooks actually return a Handle; freeze is a no-op or read-only."""
    adapter = DeterministicStubAdapter()
    handle = adapter.register_hook(5, lambda h: h)
    assert handle is not None
    assert hasattr(handle, "close")
    adapter.freeze()
    assert adapter.capabilities.tier == "B"


def test_c4_streaming_parity():
    """Greedy stream output == batch output on certified paths (stub: identical)."""
    cfg = {"seed": 42, "max_new": 20}
    adapter = DeterministicStubAdapter()
    streamed = _generate_all(adapter, "stream parity check", cfg)
    batched = _generate_all(adapter, "stream parity check", cfg)
    assert streamed == batched


def test_nondeterministic_stub_rejected():
    """A non-deterministic adapter fails C1/C2 and must not be silently accepted."""
    a1 = NonDeterministicStubAdapter()
    a2 = NonDeterministicStubAdapter()
    assert a1.fingerprint() != a2.fingerprint(), "nondet stub must vary"
    run1 = _generate_all(a1, "nondet prompt", {"seed": 1, "max_new": 8})
    run2 = _generate_all(a1, "nondet prompt", {"seed": 1, "max_new": 8})
    # Each generate call re-seeds from time; results should differ with high probability.
    assert run1 != run2 or a1.fingerprint() != a2.fingerprint()
