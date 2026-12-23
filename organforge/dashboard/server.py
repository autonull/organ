"""Minimal dashboard server (README §15, §16; TODO2 P0-1).

FastAPI app serving the bundled SPA and the REST/WS API. Every endpoint is a
thin adapter over :class:`organforge.runtime.service.WorkbenchService` — no
route bypasses the service.

    GET/POST /models, /models/load
    GET/POST /skills, POST /train
    WS /api/infer/ws   (guarded chat with halt; real model when loaded)
    POST /api/infer    (HTTP fallback; real model when loaded)
    POST /grow/start|stop
    POST /organs/mount|revert
    GET /receipts, POST /verify
    GET /system/pulseflow/agent_brief

Serves the bundled SPA (static/index.html) at /. The `organforge serve`
CLI command starts this server on :8765.

Importing this module creates **no** database — `create_app()` builds a fresh
ephemeral workspace only when called.
"""

from __future__ import annotations

import json
from pathlib import Path

from fastapi import FastAPI, WebSocket, WebSocketDisconnect
from fastapi.responses import HTMLResponse, JSONResponse

from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace

SPA_DIR = Path(__file__).parent / "spa"


def _now() -> str:
    from datetime import datetime, timezone

    return datetime.now(timezone.utc).isoformat()


def create_app(service: WorkbenchService | None = None) -> FastAPI:
    app = FastAPI(title="OrganForge Dashboard", version="0.1.0")

    if service is None:
        import tempfile

        root = tempfile.mkdtemp(prefix="organforge-")
        svc = WorkbenchService(workspace=Workspace(root))
    else:
        svc = service

    # ---- SPA ----

    @app.get("/")
    async def spa() -> HTMLResponse:
        index = SPA_DIR / "index.html"
        return HTMLResponse(index.read_text(encoding="utf-8"))

    # ---- Models ----

    @app.get("/api/models")
    async def list_models():
        return {"models": svc.list_models()}

    @app.post("/api/models/load")
    async def load_model(payload: dict):
        try:
            family = payload.get("family", "llama.cpp")
            common = {
                "model_id": payload.get("id"),
                "family": family,
                "tier": payload.get("tier", "A"),
                "seed": payload.get("seed", 0),
                "bus_layer": payload.get("bus_layer", 2),
            }
            if family == "llama.cpp":
                info = svc.load_model(
                    **common,
                    gguf_path=payload.get("gguf_path"),
                    n_ctx=payload.get("n_ctx", 512),
                    n_gpu_layers=payload.get("n_gpu_layers", 0),
                )
            elif family == "llama.server":
                info = svc.load_model(
                    **common,
                    base_url=payload.get("base_url", "http://localhost:8080"),
                    timeout=payload.get("timeout", 120.0),
                )
            elif family == "torch":
                info = svc.load_model(
                    **common,
                    d_model=payload.get("d_model", 32),
                    n_layers=payload.get("n_layers", 4),
                    vocab_size=payload.get("vocab_size", 64),
                )
            elif family == "hf":
                info = svc.load_model(
                    **common,
                    model_path=payload.get("model_path"),
                )
            else:
                raise ValueError(f"unknown model family: {family}")
        except (FileNotFoundError, RuntimeError, ValueError) as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)
        return info

    # ---- Skills / Train ----

    @app.get("/api/skills")
    async def list_skills():
        return {"skills": svc.list_skills()}

    @app.post("/api/train")
    async def train(payload: dict):
        try:
            return svc.train(
                skill_id=payload.get("skill_id"),
                steps=payload.get("steps", 10),
                lr=payload.get("lr", 0.01),
                seed=payload.get("seed", 0),
                d_model=payload.get("d_model", 32),
                rank=payload.get("rank", 4),
                n_samples=payload.get("n_samples", 8),
            )
        except RuntimeError as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)

    # ---- Infer (WS) ----

    @app.websocket("/api/infer/ws")
    async def infer_ws(ws: WebSocket):
        await ws.accept()
        try:
            while True:
                data = await ws.receive_text()
                msg = json.loads(data)
                try:
                    result = svc.infer(
                        prompt=msg.get("prompt", ""),
                        mode=msg.get("mode", "guarded"),
                        model_id=msg.get("model_id"),
                        max_new=int(msg.get("max_new", 64)),
                        temperature=float(msg.get("temperature", 0.0)),
                        seed=int(msg.get("seed", 0)),
                    )
                except (RuntimeError, ValueError) as exc:
                    await ws.send_text(json.dumps({"type": "error", "text": str(exc)}))
                    continue
                await ws.send_text(
                    json.dumps({
                        "type": result.get("type", "token"),
                        "text": result.get("text", ""),
                        "halt": result.get("halt", False),
                        "model": result.get("model"),
                        "real": result.get("real", False),
                        "organ_firing": result.get("organ_firing", False),
                        "mode": result.get("mode"),
                        "cost": result.get("cost"),
                        "stages": result.get("stages"),
                        "passed": result.get("passed"),
                        "termination_reason": result.get("termination_reason"),
                    })
                )
        except WebSocketDisconnect:
            pass

    @app.post("/api/infer")
    async def infer_http(payload: dict):
        try:
            result = svc.infer(
                prompt=payload.get("prompt", ""),
                mode=payload.get("mode", "guarded"),
                model_id=payload.get("model_id"),
                max_new=int(payload.get("max_new", 64)),
                temperature=float(payload.get("temperature", 0.0)),
                seed=int(payload.get("seed", 0)),
            )
        except (RuntimeError, ValueError) as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)
        return {
            "type": result.get("type", "token"),
            "text": result.get("text", ""),
            "halt": result.get("halt", False),
            "model": result.get("model"),
            "real": result.get("real", False),
            "organ_firing": result.get("organ_firing", False),
            "mode": result.get("mode"),
            "cost": result.get("cost"),
            "stages": result.get("stages"),
            "passed": result.get("passed"),
            "termination_reason": result.get("termination_reason"),
        }

    # ---- Grow ----

    @app.post("/api/grow/start")
    async def grow_start():
        return svc.grow_start()

    @app.post("/api/grow/stop")
    async def grow_stop():
        return svc.grow_stop()

    # ---- Organs (real mount/revert via router bus) ----

    @app.post("/api/organs/mount")
    async def mount_organ(payload: dict):
        try:
            return svc.mount_organ(
                organ_id=payload.get("organ_id"),
                version=payload.get("version", "1"),
                alpha=float(payload.get("alpha", 1.0)),
                model_id=payload.get("model_id"),
            )
        except RuntimeError as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.post("/api/organs/revert")
    async def revert_organ(payload: dict):
        return svc.revert_organ(
            organ_id=payload.get("organ_id"),
            model_id=payload.get("model_id"),
        )

    # ---- GUIDED mount approval (P3-4) ----
    @app.post("/api/organs/crucible")
    async def run_crucible(payload: dict):
        try:
            return svc.run_crucible_evaluation(
                organ_id=payload.get("organ_id"),
                skill_id=payload.get("skill_id"),
                model_id=payload.get("model_id"),
            )
        except (RuntimeError, ValueError) as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.post("/api/organs/proposal")
    async def create_proposal(payload: dict):
        try:
            return svc.create_mount_proposal(
                organ_id=payload.get("organ_id"),
                version=payload.get("version", "1"),
                skill_id=payload.get("skill_id"),
                interference=payload.get("interference"),
                organ_ood=payload.get("organ_ood"),
                host_ood=payload.get("host_ood"),
                model_id=payload.get("model_id"),
            )
        except (RuntimeError, ValueError) as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.post("/api/organs/approve")
    async def approve_mount(payload: dict):
        try:
            return svc.approve_mount(
                organ_id=payload.get("organ_id"),
                approved_by=payload.get("approved_by", "guided"),
            )
        except (RuntimeError, ValueError) as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.post("/api/organs/reject")
    async def reject_mount(payload: dict):
        try:
            return svc.reject_mount(
                organ_id=payload.get("organ_id"),
                reason=payload.get("reason", "rejected by guided"),
                rejected_by=payload.get("rejected_by", "guided"),
            )
        except (RuntimeError, ValueError) as exc:
            return JSONResponse({"detail": str(exc)}, status_code=400)

    @app.get("/api/organs/proposals")
    async def list_proposals(status: str | None = None):
        return svc.list_mount_proposals(status)

    # ---- Capabilities / doctor ----

    @app.get("/api/capabilities")
    async def capabilities():
        return svc.capabilities()

    @app.get("/api/doctor")
    async def doctor():
        return svc.doctor()

    # ---- Receipts ----

    @app.get("/api/receipts")
    async def list_receipts():
        return svc.list_receipts()

    @app.post("/api/verify")
    async def verify():
        """One-click CPU verify (pure stdlib)."""
        result = svc.verify()
        return result

    # ---- System / PulseFlow agent brief ----

    @app.get("/api/system/pulseflow/agent_brief")
    async def agent_brief():
        return svc.agent_brief()

    # SPA fallback for client-side routing (registered LAST so specific API
    # routes take precedence).
    @app.get("/{full_path:path}")
    async def spa_fallback(full_path: str):
        if full_path.startswith(("api", "docs", "openapi.json")):
            return JSONResponse({"detail": "not found"}, status_code=404)
        return await spa()

    return app


__all__ = ["create_app"]
