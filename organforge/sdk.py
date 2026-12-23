"""OrganForge Workbench SDK (README §16; TODO M7-2).

`Workbench` is the high-level client for the OrganForge workbench:

    wb = Workbench("http://127.0.0.1:8765")
    wb.load("gguf-7b", family="llama.cpp", tier="A")
    wb.train(skill_id="z8_ledger")
    wb.infer("Hello", mode="guarded")
    wb.mount("organ-1")
    wb.revert("organ-1")
    wb.verify()  # one-click CPU verify

Pure stdlib (urllib). No model, no network at import time.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any


class WorkbenchError(RuntimeError):
    """Raised when a Workbench call fails."""


class Workbench:
    """Client for the OrganForge dashboard server."""

    def __init__(self, base_url: str = "http://127.0.0.1:8765",
                 timeout: float = 10.0) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout = timeout

    def _post(self, path: str, payload: dict[str, Any] | None = None
              ) -> dict[str, Any]:
        url = self.base_url + path
        data = json.dumps(payload or {}).encode("utf-8")
        req = urllib.request.Request(
            url, data=data,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as resp:
                body = resp.read()
                return json.loads(body) if body else {}
        except urllib.error.URLError as exc:
            raise WorkbenchError(f"request to {url} failed: {exc}") from exc

    def _get(self, path: str) -> dict[str, Any]:
        url = self.base_url + path
        try:
            with urllib.request.urlopen(url, timeout=self.timeout) as resp:
                body = resp.read()
                return json.loads(body) if body else {}
        except urllib.error.URLError as exc:
            raise WorkbenchError(f"request to {url} failed: {exc}") from exc

    # ---- Workbench API ------------------------------------------------

    def load(self, model_id: str, family: str = "llama.cpp",
             tier: str = "A") -> dict[str, Any]:
        return self._post("/api/models/load",
                          {"id": model_id, "family": family, "tier": tier})

    def train(self, skill_id: str) -> dict[str, Any]:
        return self._post("/api/train", {"skill_id": skill_id})

    def infer(self, prompt: str, mode: str = "guarded") -> dict[str, Any]:
        return self._post("/api/infer", {"prompt": prompt, "mode": mode})

    def mount(self, organ_id: str, version: str = "1") -> dict[str, Any]:
        return self._post("/api/organs/mount",
                          {"organ_id": organ_id, "version": version})

    def revert(self, organ_id: str) -> dict[str, Any]:
        return self._post("/api/organs/revert", {"organ_id": organ_id})

    def verify(self) -> dict[str, Any]:
        """One-click CPU verify — seals a run offline."""
        return self._post("/api/verify")

    def receipts(self) -> dict[str, Any]:
        return self._get("/api/receipts")

    def agent_brief(self) -> dict[str, Any]:
        return self._get("/api/system/pulseflow/agent_brief")

    def doctor(self) -> dict[str, Any]:
        """Doctor report: capability registry + live model state."""
        return self._get("/api/doctor")


__all__ = ["Workbench", "WorkbenchError"]
