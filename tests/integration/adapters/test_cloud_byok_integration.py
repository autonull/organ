"""Deferred Cloud BYOK adapter integration test — requires a live cloud
endpoint + API key.
Skipped unless ORGANFORCE_INTEGRATION=1, ORGANFORCE_CLOUD_BYOK_ENDPOINT and
ORGANFORCE_CLOUD_BYOK_API_KEY are set. Not part of the fast CI suite.
"""
from __future__ import annotations
import os
import pytest
from organforge.adapters.cloud_byok import (
    CloudBYOKAdapter,
    CloudBYOKUnavailable,
)


@pytest.mark.integration
def test_cloud_byok_fingerprint_stable():
    endpoint = os.environ.get("ORGANFORCE_CLOUD_BYOK_ENDPOINT")
    api_key = os.environ.get("ORGANFORCE_CLOUD_BYOK_API_KEY")
    model = os.environ.get("ORGANFORCE_CLOUD_BYOK_MODEL", "cloud-model")
    if not (endpoint and api_key):
        pytest.skip(
            "ORGANFORCE_CLOUD_BYOK_ENDPOINT / ORGANFORCE_CLOUD_BYOK_API_KEY "
            "not set (needs live cloud endpoint)"
        )
    try:
        a = CloudBYOKAdapter(
            id="int-cloud-byok", model=model, endpoint=endpoint,
            api_key=api_key,
        )
    except CloudBYOKUnavailable as exc:
        pytest.skip(f"Cloud BYOK unavailable: {exc}")
    b = CloudBYOKAdapter(
        id="int-cloud-byok", model=model, endpoint=endpoint, api_key=api_key,
    )
    assert a.fingerprint() == b.fingerprint()
    assert a.capabilities.tier == "A"
    assert a.capabilities.hidden is False
    assert a.capabilities.hooks is False
    assert a.capabilities.train is False
    assert a.capabilities.quant is False
    assert CloudBYOKAdapter.degraded_perception is True
    assert a.register_hook(5, lambda h: h) is None
    assert a.hidden_states("probe") is None
