"""M1-1 integration test — requires a real GGUF + llama-cpp-python.

Skipped unless ORGANFORGE_INTEGRATION=1 and a GGUF path is provided via
ORGANFORGE_GGUF_PATH. Not part of the fast CI suite (no network/GPU).
"""

from __future__ import annotations

import os
import pytest

from organforge.adapters.llama_cpp import LlamaCppAdapter, LlamaCppUnavailable


@pytest.mark.integration
def test_load_small_gguf_and_fingerprint_stable():
    gguf = os.environ.get("ORGANFORGE_GGUF_PATH")
    if not gguf:
        pytest.skip("ORGANFORGE_GGUF_PATH not set (needs real GGUF)")
    if not os.path.exists(gguf):
        pytest.skip(f"GGUF not found: {gguf}")

    a = LlamaCppAdapter(id="int-gguf", gguf_path=gguf)
    b = LlamaCppAdapter(id="int-gguf", gguf_path=gguf)
    assert a.fingerprint() == b.fingerprint()
    assert a.capabilities.tier == "A"
    assert a.capabilities.hooks is False
    assert a.capabilities.train is False
    assert LlamaCppAdapter.degraded_perception is True
    assert a.register_hook(5, lambda h: h) is None
