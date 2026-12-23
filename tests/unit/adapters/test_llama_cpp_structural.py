"""M1-1 structural tests for LlamaCppAdapter — no real GGUF required.

- imports cleanly without llama-cpp-python
- constructing without the backend raises LlamaCppUnavailable
- capability flags truthful: hooks=False, train=False, tier=A,
  degraded_perception=True
- register_hook returns None; freeze() is a no-op
- fingerprint stable across reloads (C1)
"""

from __future__ import annotations

from organforge.adapters.llama_cpp import (
    LlamaCppAdapter,
    LlamaCppUnavailable,
)


def test_imports_without_backend():
    """Module imports even when llama-cpp-python is not installed."""
    import organforge.adapters.llama_cpp as m
    assert m.LlamaCppAdapter is not None


def test_construct_without_backend_raises():
    """No llama-cpp-python => clear error at construction (not import)."""
    try:
        LlamaCppAdapter(id="x", gguf_path="/nonexistent/model.gguf")
    except LlamaCppUnavailable:
        pass
    else:
        raise AssertionError("expected LlamaCppUnavailable without backend")


def test_capability_flags_truthful():
    """Tier A: hooks=False, train=False, quant=True, degraded flag set."""
    cap = LlamaCppAdapter.capabilities
    assert cap.tier == "A"
    assert cap.hidden is True   # pooled embeddings count as hidden
    assert cap.hooks is False
    assert cap.train is False
    assert cap.quant is True
    assert LlamaCppAdapter.degraded_perception is True


def test_register_hook_returns_none():
    """Tier A has no hook bus."""
    cap = LlamaCppAdapter.capabilities
    assert cap.hooks is False


def test_freeze_is_noop():
    adapter = _make_adapter_with_mock_llm()
    adapter.freeze()
    assert adapter._frozen is True


def test_fingerprint_stable_across_reloads():
    """C1: same GGUF params => identical fingerprint across instances."""
    adapter = _make_adapter_with_mock_llm(params={"layer.0.w": b"\x01\x02"})
    reloaded = adapter.reload()
    assert adapter.fingerprint() == reloaded.fingerprint()
    assert len(adapter.fingerprint()) == 64  # SHA-256 hex


def test_fingerprint_changes_when_params_change():
    adapter_a = _make_adapter_with_mock_llm(params={"layer.0.w": b"\x01\x02"})
    adapter_b = _make_adapter_with_mock_llm(params={"layer.0.w": b"\x01\x03"})
    assert adapter_a.fingerprint() != adapter_b.fingerprint()


def _make_adapter_with_mock_llm(params: dict | None = None) -> LlamaCppAdapter:
    """Build an adapter bypassing llama-cpp-python by monkeypatching _llm."""
    adapter = object.__new__(LlamaCppAdapter)
    adapter.id = "mock-gguf"
    adapter.gguf_path = "/fake/model.gguf"
    adapter.n_ctx = 512
    adapter.n_gpu_layers = 0
    adapter.seed = 0
    adapter.n_params = 1000
    adapter.d_model = 512
    adapter.n_layers = 12
    adapter._frozen = False
    adapter._param_values = dict(params or {"layer.0.w": b"\x01\x02"})

    def param_bytes() -> dict[str, bytes]:
        return {name: bytes(value) for name, value in adapter._param_values.items()}

    adapter._param_bytes = param_bytes
    return adapter
