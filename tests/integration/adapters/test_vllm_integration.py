"""Deferred vLLM adapter integration test — requires real vllm + model.
Skipped unless ORGANFORGE_INTEGRATION=1 and a model is provided via
ORGANFORGE_VLLM_MODEL. Not part of the fast CI suite (needs vllm + model
download/GPU).
"""
from __future__ import annotations
import os
import pytest
from organforge.adapters.vllm import VLLMAdapter, VLLMUnavailable


@pytest.mark.integration
def test_load_vllm_model_and_fingerprint_stable():
    model = os.environ.get("ORGANFORGE_VLLM_MODEL")
    if not model:
        pytest.skip("ORGANFORGE_VLLM_MODEL not set (needs real vLLM model)")
    try:
        a = VLLMAdapter(id="int-vllm", model=model)
    except VLLMUnavailable as exc:
        pytest.skip(f"vLLM unavailable: {exc}")
    b = VLLMAdapter(id="int-vllm", model=model)
    assert a.fingerprint() == b.fingerprint()
    assert a.capabilities.tier == "A"
    assert a.capabilities.hooks is False
    assert a.capabilities.train is False
    assert a.capabilities.quant is True
    assert a.register_hook(5, lambda h: h) is None
