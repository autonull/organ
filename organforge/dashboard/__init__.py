"""Bundled dashboard SPA + FastAPI server (README §15; TODO M6-5).

Five workspaces: Models, Skills/Train, Infer/Chat, Evidence/Verify,
System/PulseFlow. `organforge serve` starts the FastAPI server on :8765.
"""

from organforge.dashboard.server import create_app

__all__ = ["create_app"]
