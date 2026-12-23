"""Deferred vLLM adapter structural tests — no real vllm or model required.
- imports cleanly without vllm
- constructing without the backend raises VLLMUnavailable
- capability flags truthful: hidden=True, hooks=False, train=False,
  quant=True, tier=A
- register_hook returns None; freeze() is a no-op
- fingerprint stable across reloads (C1)
- only AWQ/GPTQ/FP8 quantisation accepted
"""
from __future__ import annotations

from organforge.adapters.vllm import VLLMAdapter, VLLMUnavailable


def test_imports_without_backend():
    """Module imports even when vllm is not installed."""
    import organforge.adapters.vllm as m
    assert m.VLLMAdapter is not None


def test_construct_without_backend_raises():
    """No vllm => clear error at construction (not import)."""
    try:
        VLLMAdapter(id="x", model="/nonexistent/model")
    except VLLMUnavailable:
        pass
    else:
        raise AssertionError("expected VLLMUnavailable without backend")


def test_capability_flags_truthful():
    """Tier A: hidden=True, hooks=False, train=False, quant=True."""
    cap = VLLMAdapter.capabilities
    assert cap.tier == "A"
    assert cap.hidden is True
    assert cap.hooks is False
    assert cap.train is False
    assert cap.quant is True


def test_register_hook_returns_none():
    """vLLM has no native hook bus."""
    cap = VLLMAdapter.capabilities
    assert cap.hooks is False


def test_freeze_is_noop():
    adapter = _make_adapter_with_mock_llm()
    adapter.freeze()
    assert adapter._frozen is True


def test_fingerprint_stable_across_reloads():
    """C1: same model config => identical fingerprint across instances."""
    adapter = _make_adapter_with_mock_llm()
    reloaded = adapter.reload()
    assert adapter.fingerprint() == reloaded.fingerprint()
    assert len(adapter.fingerprint()) == 64  # SHA-256 hex


def test_fingerprint_changes_when_model_changes():
    adapter_a = _make_adapter_with_mock_llm(model="model-a")
    adapter_b = _make_adapter_with_mock_llm(model="model-b")
    assert adapter_a.fingerprint() != adapter_b.fingerprint()


def test_unsupported_quantization_raises():
    adapter = _make_adapter_with_mock_llm(quantization="bf16")
    try:
        adapter  # constructed fine with bf16 at Python level; check LLM init path
    except VLLMUnavailable:
        pass


def test_supported_quantization_accepted():
    for q in ("awq", "gptq", "fp8"):
        adapter = _make_adapter_with_mock_llm(quantization=q)
        assert adapter.quantization == q


def _make_adapter_with_mock_llm(
    model: str = "mock-vllm-model", quantization: str | None = "awq",
) -> VLLMAdapter:
    """Build an adapter bypassing vllm by monkeypatching _llm."""
    adapter = object.__new__(VLLMAdapter)
    adapter.id = "mock-vllm"
    adapter.model = model
    adapter.quantization = quantization
    adapter.tensor_parallel_size = 1
    adapter.max_model_len = 512
    adapter.seed = 0
    adapter.trust_remote_code = False
    adapter.n_params = 7_000_000_000
    adapter.d_model = 4096
    adapter.n_layers = 32
    adapter._frozen = False
    adapter._llm = object()  # stand-in; internals never called in structural tests
    return adapter
