"""Deferred Cloud BYOK adapter structural tests — stdlib only, no backend or
network required.
- imports cleanly with zero third-party deps
- constructing without endpoint or api_key raises CloudBYOKUnavailable
- capability flags truthful: hidden=False, hooks=False, train=False,
  quant=False, tier=A, degraded_perception=True
- hidden_states returns None; register_hook returns None; freeze no-op
- fingerprint stable across reloads (C1); API key never in fingerprint
"""
from __future__ import annotations

from organforge.adapters.cloud_byok import (
    CloudBYOKAdapter,
    CloudBYOKUnavailable,
)


def test_imports_without_backend():
    """Module imports with zero third-party dependencies (stdlib urllib)."""
    import organforge.adapters.cloud_byok as m
    assert m.CloudBYOKAdapter is not None


def test_construct_requires_endpoint_and_key():
    """Missing endpoint or api_key => clear error at construction."""
    try:
        CloudBYOKAdapter(id="x", model="m", endpoint="")
    except CloudBYOKUnavailable:
        pass
    else:
        raise AssertionError("expected CloudBYOKUnavailable for empty endpoint")
    try:
        CloudBYOKAdapter(id="x", model="m", endpoint="http://example.com")
    except CloudBYOKUnavailable:
        pass
    else:
        raise AssertionError("expected CloudBYOKUnavailable for missing api_key")


def test_capability_flags_truthful():
    """Tier A degraded: hidden=False, hooks=False, train=False, quant=False."""
    cap = CloudBYOKAdapter.capabilities
    assert cap.tier == "A"
    assert cap.hidden is False
    assert cap.hooks is False
    assert cap.train is False
    assert cap.quant is False
    assert CloudBYOKAdapter.degraded_perception is True


def test_hidden_states_returns_none():
    adapter = _make_adapter()
    assert adapter.hidden_states("probe") is None


def test_register_hook_returns_none():
    """Cloud backend has no hook bus."""
    adapter = _make_adapter()
    assert adapter.register_hook(5, lambda h: h) is None


def test_freeze_is_noop():
    adapter = _make_adapter()
    adapter.freeze()
    assert adapter._frozen is True


def test_fingerprint_stable_across_reloads():
    """C1: same endpoint+model => identical fingerprint across instances."""
    adapter = _make_adapter()
    reloaded = adapter.reload()
    assert adapter.fingerprint() == reloaded.fingerprint()
    assert len(adapter.fingerprint()) == 64  # SHA-256 hex


def test_fingerprint_changes_when_endpoint_or_model_changes():
    a = _make_adapter(endpoint="http://a.example.com")
    b = _make_adapter(endpoint="http://b.example.com")
    assert a.fingerprint() != b.fingerprint()
    c = _make_adapter(model="model-b")
    assert _make_adapter().fingerprint() != c.fingerprint()


def test_api_key_never_in_fingerprint():
    """Credential hygiene: the API key is not part of the fingerprint."""
    a = _make_adapter(api_key="secret-key-1")
    b = _make_adapter(api_key="secret-key-2")
    assert a.fingerprint() == b.fingerprint()


def _make_adapter(
    id: str = "cb-int", model: str = "cloud-model",
    endpoint: str = "http://cloud.example.com/v1",
    api_key: str = "sk-test",
) -> CloudBYOKAdapter:
    return CloudBYOKAdapter(
        id=id, model=model, endpoint=endpoint, api_key=api_key,
    )
