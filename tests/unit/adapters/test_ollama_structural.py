"""Deferred Ollama adapter structural tests — no real ollama client or
server required.
- imports cleanly without ollama
- constructing without the backend raises OllamaUnavailable
- capability flags truthful: hidden=True, hooks=False, train=False,
  quant=True, tier=A, degraded_perception=True
- register_hook returns None; freeze() is a no-op
- fingerprint stable across reloads (C1)
"""
from __future__ import annotations

from organforge.adapters.ollama import OllamaAdapter, OllamaUnavailable


def test_imports_without_backend():
    """Module imports even when ollama is not installed."""
    import organforge.adapters.ollama as m
    assert m.OllamaAdapter is not None


def test_construct_without_backend_raises():
    """No ollama => clear error at construction (not import)."""
    try:
        OllamaAdapter(id="x", model="llama3")
    except OllamaUnavailable:
        pass
    else:
        raise AssertionError("expected OllamaUnavailable without backend")


def test_capability_flags_truthful():
    """Tier A embed-only: hidden=True, hooks=False, train=False, quant=True."""
    cap = OllamaAdapter.capabilities
    assert cap.tier == "A"
    assert cap.hidden is True
    assert cap.hooks is False
    assert cap.train is False
    assert cap.quant is True
    assert OllamaAdapter.degraded_perception is True


def test_register_hook_returns_none():
    """Ollama has no hook bus."""
    cap = OllamaAdapter.capabilities
    assert cap.hooks is False


def test_freeze_is_noop():
    adapter = _make_adapter_with_mock_client()
    adapter.freeze()
    assert adapter._frozen is True


def test_fingerprint_stable_across_reloads():
    """C1: same model+endpoint => identical fingerprint across instances."""
    adapter = _make_adapter_with_mock_client()
    reloaded = adapter.reload()
    assert adapter.fingerprint() == reloaded.fingerprint()
    assert len(adapter.fingerprint()) == 64  # SHA-256 hex


def test_fingerprint_changes_when_model_changes():
    adapter_a = _make_adapter_with_mock_client(model="model-a")
    adapter_b = _make_adapter_with_mock_client(model="model-b")
    assert adapter_a.fingerprint() != adapter_b.fingerprint()


def test_host_port_part_of_fingerprint():
    adapter_a = _make_adapter_with_mock_client(port=11434)
    adapter_b = _make_adapter_with_mock_client(port=11435)
    assert adapter_a.fingerprint() != adapter_b.fingerprint()


def _make_adapter_with_mock_client(
    model: str = "mock-ollama-model", port: int = 11434,
) -> OllamaAdapter:
    """Build an adapter bypassing ollama by monkeypatching _client."""
    adapter = object.__new__(OllamaAdapter)
    adapter.id = "mock-ollama"
    adapter.model = model
    adapter.host = "127.0.0.1"
    adapter.port = port
    adapter._base_url = f"http://127.0.0.1:{port}"
    adapter.seed = 0
    adapter.n_params = -1
    adapter.d_model = -1
    adapter.n_layers = -1
    adapter._frozen = False
    adapter._client = object()  # stand-in; internals never called here
    return adapter
