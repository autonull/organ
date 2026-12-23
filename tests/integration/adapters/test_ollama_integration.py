"""Deferred Ollama adapter integration test — requires a live Ollama server.
Skipped unless ORGANFORCE_INTEGRATION=1 and ORGANFORCE_OLLAMA_MODEL is set.
Not part of the fast CI suite (needs ollama + running server).
"""
from __future__ import annotations
import os
import pytest
from organforge.adapters.ollama import OllamaAdapter, OllamaUnavailable


@pytest.mark.integration
def test_ollama_embedding_and_fingerprint_stable():
    model = os.environ.get("ORGANFORCE_OLLAMA_MODEL")
    if not model:
        pytest.skip("ORGANFORCE_OLLAMA_MODEL not set (needs live Ollama server)")
    try:
        a = OllamaAdapter(id="int-ollama", model=model)
    except OllamaUnavailable as exc:
        pytest.skip(f"Ollama unavailable: {exc}")
    b = OllamaAdapter(id="int-ollama", model=model)
    assert a.fingerprint() == b.fingerprint()
    assert a.capabilities.tier == "A"
    assert a.capabilities.hooks is False
    assert a.capabilities.train is False
    assert a.capabilities.quant is True
    assert OllamaAdapter.degraded_perception is True
    assert a.register_hook(5, lambda h: h) is None
    emb = a.hidden_states("probe")
    assert emb is None or isinstance(emb, list)
