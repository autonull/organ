"""Cloud BYOK (bring-your-own-key) backend adapter — Tier A, degraded (README §2.1; TODO deferred after G7).

Backend contract: talks to a cloud inference endpoint over HTTP (stdlib
urllib only), authenticated with a user-supplied API key. No hidden states,
no hooks, no training, no quantisation (provider-managed). Tier A inference
floor but **degraded**: the host is not certifiable, so the UI must flag it
and never claim KL=0 (README §2.1).

The module imports cleanly with zero third-party dependencies. Constructing
a `CloudBYOKAdapter` raises `CloudBYOKUnavailable` if no endpoint/API key is
configured. No network is required to import; a live cloud endpoint is only
needed for integration tests.

Gated behind `experimental.adapter.cloud_byok` (default `False`) — see
`organforge.experimental`.
"""

from __future__ import annotations
from hashlib import sha256
from typing import Iterator
from urllib import request as urllib_request
from urllib.error import URLError
from organforge.bus.capabilities import CapabilitySet
from organforge.bus.protocols import ModelAdapter, Token


class CloudBYOKUnavailable(RuntimeError):
    """Raised when no cloud endpoint/API key is configured or the endpoint
    cannot be reached."""


class CloudBYOKAdapter:
    """Tier A cloud BYOK backend.

    Capability flags are truthful:
      hidden=False  -> no hidden states exposed (cloud-owned)
      hooks=False   -> register_hook returns None (no hook bus)
      train=False   -> freeze() is a no-op (provider owns the weights)
      quant=False   -> quantisation is provider-managed, not exposed
      tier="A"      -> inference floor, degraded (no certifiable KL=0)
    """
    family = "cloud_byok"
    capabilities = CapabilitySet(
        hidden=False, hooks=False, train=False, quant=False, tier="A",
    )
    degraded_perception = True  # cloud-owned host; never claim KL=0

    def __init__(
        self,
        id: str,
        model: str,
        endpoint: str,
        api_key: str | None = None,
        timeout: float = 15.0,
    ) -> None:
        if not endpoint:
            raise CloudBYOKUnavailable(
                "cloud BYOK endpoint is required; pass endpoint=<URL>"
            )
        if not api_key:
            raise CloudBYOKUnavailable(
                "cloud BYOK API key is required; pass api_key=<key>"
            )
        self._endpoint = endpoint.rstrip("/")
        self._api_key = api_key
        self._timeout = timeout
        self.id = id
        self.model = model
        self.endpoint = endpoint
        self.timeout = timeout
        # Provider-owned: no local param count / dims / layers to fingerprint.
        self.n_params = -1
        self.d_model = -1
        self.n_layers = -1
        self._frozen = False

    # -- ModelAdapter contract -------------------------------------------
    def fingerprint(self) -> str:
        """SHA-256 of endpoint + model — stable across reloads (C1) for a
        fixed deployment. The API key itself is never hashed into the
        fingerprint (credential hygiene)."""
        payload = "|".join(
            f"{k}={v}" for k, v in sorted(
                {
                    "endpoint": self._endpoint,
                    "model": self.model,
                    "family": self.family,
                }.items()
            )
        )
        return sha256(payload.encode("utf-8")).hexdigest()

    def generate(self, prompt: str, cfg: dict) -> Iterator[Token]:
        """Stream tokens via the cloud endpoint (best-effort HTTP)."""
        max_new = int((cfg or {}).get("max_new", 64))
        temperature = float((cfg or {}).get("temperature", 0.0))
        payload = {
            "model": self.model,
            "prompt": prompt,
            "max_tokens": max_new,
            "temperature": temperature,
            "stream": True,
        }
        body = __import__("json").dumps(payload).encode("utf-8")
        req = urllib_request.Request(
            self._endpoint + "/v1/completions",
            data=body,
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Bearer {self._api_key}",
            },
            method="POST",
        )
        try:
            with urllib_request.urlopen(req, timeout=self._timeout) as resp:
                for line in resp:
                    line = line.strip()
                    if not line or not line.startswith(b"data: "):
                        continue
                    chunk = line[len(b"data: "):]
                    if chunk == b"[DONE]":
                        break
                    try:
                        import json
                        data = json.loads(chunk)
                    except Exception:  # noqa: BLE001 — skip malformed frames
                        continue
                    text = (
                        data.get("choices", [{}])[0].get("text", "")
                        if isinstance(data, dict) else ""
                    )
                    if text:
                        yield text
        except URLError as exc:  # noqa: BLE001 — surface connectivity clearly
            raise CloudBYOKUnavailable(
                f"cloud endpoint {self._endpoint!r} unreachable: {exc}"
            ) from exc

    def hidden_states(self, prompt: str) -> None:
        """No hidden states exposed by a cloud BYOK backend (hidden=False)."""
        return None

    def register_hook(self, layer: int, fn: object) -> None:
        """No hook bus on a cloud backend; returns None (truthful)."""
        return None

    def freeze(self) -> None:
        """No-op — the provider owns the weights; host is already frozen."""
        self._frozen = True

    def reload(self) -> "CloudBYOKAdapter":
        """Return a fresh instance pointed at the same endpoint+model (C1)."""
        clone = CloudBYOKAdapter.__new__(CloudBYOKAdapter)
        clone.__dict__.update(self.__dict__)
        return clone


__all__ = [
    "CloudBYOKAdapter",
    "CloudBYOKUnavailable",
]
