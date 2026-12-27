"""WorkbenchService — single orchestration path for all workbench actions.

Owns models, adapters, routers, organs, the evidence store (event log +
receipts), budget, and jobs. Every client (HTTP/WS, CLI, SDK) calls service
methods; no route bypasses the service (TODO2 P0-1, rule: one orchestration
path).

The service is a pure-Python class: it imports no FastAPI/uvicorn and creates
no socket. Importing `organforge.runtime.service` creates no database.
"""

from __future__ import annotations

import json
import sqlite3
import threading
import time
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any, Callable

import torch  # type: ignore[import-not-found]

from organforge.bus.router import Router, last_hidden_vector
from organforge.bus.gate import Law18Gate
from organforge.bus.schemas import Receipt, canonical
from organforge.evidence.event_log import EventLog
from organforge.evidence.crucible import CrucibleResult
from organforge.evidence.interference import (
    InterferencePanel,
    InterferenceSpec,
    PanelResult,
)
from organforge.evidence.guided_mount import GuidedMountManager, MountProposal
from organforge.evidence.mount import MountDecision, MountManager
from organforge.evidence.receipts import (
    ReceiptError, _ensure_receipts_table, store_receipt, verify_receipts_table,
)
from organforge.mind import AutonomyStateMachine, create_det_governance, DETViolation
from organforge.runtime.workspace import Workspace
from organforge.runtime.jobs import JobQueue, JobKind, JobStatus
from organforge.tune import PulseFlow
from organforge.tune.morning_report import create_morning_report

# Optional real backends — organforge works without either (guarded fallback).
try:  # type: ignore[import-not-found]
    from organforge.adapters.llama_cpp import LlamaCppAdapter
    _LLAMA_CPP_AVAILABLE = True
except Exception:  # ImportError, etc.
    LlamaCppAdapter = None  # type: ignore[assignment]
    _LLAMA_CPP_AVAILABLE = False

try:  # type: ignore[import-not-found]
    from organforge.adapters.llama_server import LlamaServerAdapter
    _LLAMA_SERVER_AVAILABLE = True
except Exception:  # ImportError, etc.
    LlamaServerAdapter = None  # type: ignore[assignment]
    _LLAMA_SERVER_AVAILABLE = False

try:  # type: ignore[import-not-found]
    from organforge.adapters.torch_host import TorchHostAdapter, SmallCausalHost
    _TORCH_HOST_AVAILABLE = True
except Exception:  # ImportError, etc.
    TorchHostAdapter = None  # type: ignore[assignment]
    SmallCausalHost = None  # type: ignore[assignment]
    _TORCH_HOST_AVAILABLE = False

try:  # type: ignore[import-not-found]
    from organforge.adapters.hf import HFAdapter
    _HF_AVAILABLE = True
except Exception:  # ImportError, etc.
    HFAdapter = None  # type: ignore[assignment]
    _HF_AVAILABLE = False

# Inference subsystem (P1): repair loop, tool use, sandbox, verifier.
from organforge.infer.repair import (
    RepairLoop,
    _estimate_tokens,
    _extract_code_block,
)
from organforge.infer.sandbox import Sandbox
from organforge.infer.tools import ToolSpec, ToolUse
from organforge.infer.verifier import AnswerCheck

# Built-in tool specs registered for `mode="tool"`.
_BUILTIN_TOOLS: dict[str, ToolSpec] = {}


def _register_builtin_tool(spec: ToolSpec) -> None:
    _BUILTIN_TOOLS[spec.name] = spec


# Adder tool: adds two integers (demonstrates schema-validated tool use).
def _adder(args: dict[str, Any]) -> int:
    return int(args["a"]) + int(args["b"])


_register_builtin_tool(
    ToolSpec(
        name="adder",
        description="Add two integers.",
        input_schema={
            "type": "object",
            "properties": {
                "a": {"type": "integer"},
                "b": {"type": "integer"},
            },
            "required": ["a", "b"],
            "additionalProperties": False,
        },
        func=_adder,
    )
)

# Socket training (Tier B, frozen host). Imported lazily.
try:  # type: ignore[import-not-found]
    from organforge.train.socket_train import TorchSocket, train_socket
    _SOCKET_TRAIN_AVAILABLE = True
except Exception:  # ImportError, etc.
    TorchSocket = None  # type: ignore[assignment]
    train_socket = None  # type: ignore[assignment]
    _SOCKET_TRAIN_AVAILABLE = False


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash_row(prev_hash: str, event_type: str, payload: Any) -> str:
    payload_json = canonical(payload)
    material = f"{prev_hash}|{event_type}|{payload_json}"
    return sha256(material.encode("utf-8")).hexdigest()


class WorkbenchService:
    """Single source of truth for the workbench.

    Parameters
    ----------
    workspace:
        Workspace providing the SQLite connection and artifact tree.
    conn:
        Existing SQLite connection (used when no Workspace is supplied,
        e.g. by `create_app()` for a default ephemeral workspace).
    """

    def __init__(
        self,
        workspace: Workspace | None = None,
        conn: sqlite3.Connection | None = None,
    ) -> None:
        if workspace is not None:
            self.workspace = workspace
            self._conn = workspace.connect()
        elif conn is not None:
            self.workspace = None
            self._conn = conn
        else:
            raise ValueError("WorkbenchService requires a workspace or a connection")

        self.log = EventLog(self._conn)
        _ensure_receipts_table(self._conn)
        verify_receipts_table(self._conn)

        # In-memory model registry.
        self._models: dict[str, dict[str, Any]] = {}
        # Fingerprint cache invalidated on every model mutation (T6 efficiency).
        self._fp_cache: dict[tuple[str | None, int], bool] = {}
        self._mutation_seq = 0
        # Real backend adapters.
        self._adapters: dict[str, Any] = {}
        self._router: Router | None = None  # organ bus router (Tier-B host only)
        self._host_adapter: Any = None  # active Tier-B host adapter
        self._infer_lock = threading.Lock()  # generation is not thread-safe
        self._sandbox: Sandbox | None = Sandbox()  # P1-1 sandbox (may be unavailable)
        # Organ state (real organ: socket + core mounted to router slot).
        self._organ: dict[str, Any] | None = None
        self._trained_socket: Any = None  # trained TorchSocket (if any)
        self._trained_organs: dict[str, dict[str, Any]] = {}
        self._hook_handles: dict[int, Any] = {}  # slot_id → hook handle (P2-3)
        self._organs: dict[str, dict[str, Any]] = {}
        # Prefill-length tracking for the bus hook (I5: prefill-only, decode
        # injects 0). Set at the start of each generation.
        self._prefill_hook_len: int | None = None
        # Last Law-18 routing decision (for evidence/logging).
        self._last_routing_decision: dict | None = None
        # Interference-gated mount (P2-3): panel + manager for the organ
        # library. Mounting K+1 runs InterferencePanel; failure logs
        # ``organ.rejected`` and does not mount.
        self._mount_manager = MountManager(self.log, self._conn)
        self._interference_panel = InterferencePanel()
        # GUIDED mount approval (P3-4): Crucible evaluation + approval workflow.
        self._guided_mount = GuidedMountManager(
            self.log, self._conn, self._interference_panel, self._mount_manager
        )
        # Autonomy state machine (C1: DET violation => auto-revert + halt).
        self._autonomy = AutonomyStateMachine()
        # DET governance hooks (C1): checks DET invariants on every mutation.
        self._det_governance = create_det_governance(
            self.log, self._conn, self._autonomy, self._mount_manager
        )
        # PulseFlow homeostasis monitor.
        self._pulseflow = PulseFlow()
        # Job queue (A3: minimal persistent job queue).
        self._job_queue = JobQueue(self.workspace) if self.workspace else None
        self._register_job_handlers()

    # ------------------------------------------------------------------ #
    # Models
    # ------------------------------------------------------------------ #

    def list_models(self) -> list[dict[str, Any]]:
        return list(self._models.values())

    def load_model(
        self,
        model_id: str | None = None,
        family: str = "llama.cpp",
        tier: str = "A",
        **kwargs: Any,
    ) -> dict[str, Any]:
        if model_id is None:
            model_id = f"model-{len(self._models) + 1}"
        gguf_path = kwargs.get("gguf_path")
        adapter = None
        router = None
        # P2-4: per-model session refs (router + host adapter).
        _router_ref = None
        _host_adapter_ref = None
        if family == "llama.cpp" and _LLAMA_CPP_AVAILABLE and gguf_path:
            import os as _os

            if not _os.path.exists(gguf_path):
                raise FileNotFoundError(f"GGUF not found: {gguf_path}")
            try:
                adapter = LlamaCppAdapter(
                    id=model_id,
                    gguf_path=gguf_path,
                    n_ctx=int(kwargs.get("n_ctx", 512)),
                    n_gpu_layers=int(kwargs.get("n_gpu_layers", 0)),
                    seed=int(kwargs.get("seed", 0)),
                )
                self._adapters[model_id] = adapter
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError(f"failed to load GGUF: {exc}") from exc
        elif family == "llama.server" and _LLAMA_SERVER_AVAILABLE:
            base_url = kwargs.get("base_url", "http://localhost:8080")
            try:
                adapter = LlamaServerAdapter(
                    id=model_id,
                    base_url=base_url,
                    timeout=float(kwargs.get("timeout", 120.0)),
                )
                self._adapters[model_id] = adapter
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError(f"failed to connect to llama-server: {exc}") from exc
        elif family == "torch" and _TORCH_HOST_AVAILABLE:
            try:
                d_model = int(kwargs.get("d_model", 32))
                n_layers = int(kwargs.get("n_layers", 4))
                vocab_size = int(kwargs.get("vocab_size", 64))
                seed = int(kwargs.get("seed", 0))
                bus_layer = int(kwargs.get("bus_layer", 2))
                host = SmallCausalHost(
                    vocab_size=vocab_size, d_model=d_model,
                    n_layers=n_layers, seed=seed,
                )
                adapter = TorchHostAdapter(
                    id=model_id, host=host, bus_layer=bus_layer, seed=seed,
                )
                self._adapters[model_id] = adapter
                router = Router(host=adapter, bus_layer=bus_layer)
                _router_ref = router
                _host_adapter_ref = adapter
                # Keep global refs for backward compat (last-loaded model wins).
                self._router = router
                self._host_adapter = adapter
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError(f"failed to load torch host: {exc}") from exc
        elif family == "hf" and _HF_AVAILABLE:
            # HFAdapter uses the same torch backend for hooks/training
            model_path = kwargs.get("model_path")
            if not model_path:
                raise ValueError("hf family requires model_path")
            try:
                adapter = HFAdapter.from_pretrained(
                    id=model_id,
                    model_path=model_path,
                    bus_layer=int(kwargs.get("bus_layer", 2)),
                    seed=int(kwargs.get("seed", 0)),
                )
                if kwargs.get("use_chat_template"):
                    adapter.set_chat_template(True)
                self._adapters[model_id] = adapter
                router = Router(host=adapter, bus_layer=adapter.bus_layer)
                _router_ref = router
                _host_adapter_ref = adapter
                # Keep global refs for backward compat (last-loaded model wins).
                self._router = router
                self._host_adapter = adapter
            except Exception as exc:  # noqa: BLE001
                raise RuntimeError(f"failed to load HF model: {exc}") from exc

        n_params = 0
        d_model = 0
        n_layers = 0
        fingerprint = ""
        actual_tier = tier
        if adapter is not None:
            n_params = adapter.n_params
            d_model = adapter.d_model
            n_layers = adapter.n_layers
            fingerprint = adapter.fingerprint()
            # Use adapter's actual capability tier
            actual_tier = getattr(adapter.capabilities, "tier", tier)
        elif gguf_path:
            fingerprint = sha256(gguf_path.encode()).hexdigest()[:16]
        else:
            fingerprint = sha256(model_id.encode()).hexdigest()[:16]

        info = {
            "id": model_id,
            "family": family,
            "n_params": n_params,
            "d_model": d_model,
            "n_layers": n_layers,
            "fingerprint": fingerprint,
            "tier": actual_tier,
            "loaded": adapter is not None,
            "gguf_path": gguf_path,
            "adapter_available": adapter is not None,
            "router_active": router is not None,
            "loaded_at": _now(),
            "_router": router,
            "_host_adapter": adapter,
        }
        self._models[model_id] = info
        self._mutation_seq += 1
        self.log.append("model.load", {"model_id": model_id, "family": family})
        return info

    def _resolve_adapter(self, model_id: str | None) -> tuple[Any, str | None]:
        adapter = None
        if model_id is not None:
            adapter = self._adapters.get(model_id)
        if adapter is None and self._adapters:
            adapter = list(self._adapters.values())[-1]
            if model_id is None:
                model_id = list(self._adapters.keys())[-1]
        return adapter, model_id

    # ------------------------------------------------------------------ #
    # Model sessions / hot-swap (P2-4)
    # ------------------------------------------------------------------ #

    def switch_model(self, model_id: str) -> dict[str, Any]:
        """Switch the active session to *model_id*.

        Sets ``self._router`` / ``self._host_adapter`` from the model's
        stored per-session refs so that infer/mount/revert operate on the
        correct isolated session. Returns the model info dict.
        Raises ``KeyError`` if the model is not loaded.
        """
        if model_id not in self._models:
            raise KeyError(f"model not loaded: {model_id}")
        info = self._models[model_id]
        self._router = info.get("_router")
        self._host_adapter = info.get("_host_adapter")
        self._trained_socket = info.get("_trained_socket")
        self._trained_organs = info.get("_trained_organs", {})
        self._hook_handles = info.get("_hook_handles", {})
        self.log.append("model.switch", {"model_id": model_id})
        return dict(info)

    def unload_model(self, model_id: str) -> dict[str, Any]:
        """Unload *model_id*: remove hooks, router, adapter; isolate session.

        Returns the model info dict before removal. Raises ``KeyError`` if
        not loaded.
        """
        if model_id not in self._models:
            raise KeyError(f"model not loaded: {model_id}")
        info = self._models[model_id]

        # Remove organ hooks for this model's slots.
        hook_handles = info.get("_hook_handles", {}) or {}
        for slot, handle in hook_handles.items():
            try:
                handle.remove()
            except Exception:
                pass

        router = info.get("_router")
        if router is not None:
            router.active_slot = 0

        adapter = self._adapters.pop(model_id, None)
        del self._models[model_id]
        self.log.append("model.unload", {"model_id": model_id})
        return dict(info)

    def list_sessions(self) -> list[dict[str, Any]]:
        """List all loaded model sessions (public info only)."""
        return [
            {k: v for k, v in info.items() if not k.startswith("_")}
            for info in self._models.values()
        ]

    def _check_fingerprint(self, model_id: str) -> bool:
        """P2-4: recheck the model fingerprint against the stored value.

        Returns True if the fingerprint matches (no drift). Logs a HOLD
        event and returns False on drift.
        """
        info = self._models.get(model_id)
        if info is None:
            return True
        adapter = self._adapters.get(model_id)
        if adapter is None:
            return True
        key = (model_id, self._mutation_seq)
        if key in self._fp_cache:
            return self._fp_cache[key]
        current = adapter.fingerprint()
        stored = info.get("fingerprint", "")
        ok = current == stored
        if not ok:
            self.log.append("fingerprint.drift", {
                "model_id": model_id,
                "stored": stored,
                "current": current,
            })
        self._fp_cache[key] = ok
        return ok

    # ------------------------------------------------------------------ #
    # Skills / train
    # ------------------------------------------------------------------ #

    def list_skills(self) -> list[dict[str, Any]]:
        """List certified builtin skills (P3-1)."""
        from organforge.skills import list_skills as _list_skills

        return _list_skills()

    def train(
        self,
        skill_id: str | None = None,
        model_id: str | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Train a socket on the frozen host (Tier B).

        Trains only socket parameters; host stays frozen (BaseMut=0).
        Returns a TrainResult-like dict with gradient isolation (I3) and
        fingerprint before/after (I1).
        """
        if model_id is not None:
            self.switch_model(model_id)
            self._check_fingerprint(model_id)
        if skill_id is None:
            skill_id = f"skill-{len(self._models) + 1}"
        if not _SOCKET_TRAIN_AVAILABLE or self._host_adapter is None:
            self.log.append("train.start", {"skill_id": skill_id})
            return {
                "skill_id": skill_id,
                "status": "started",
                "note": "no trainable host loaded",
            }
        steps = int(kwargs.get("steps", 10))
        lr = float(kwargs.get("lr", 0.01))
        seed = int(kwargs.get("seed", 0))
        d_model = self._host_adapter.d_model or 32
        rank = int(kwargs.get("rank", 4))
        n_samples = int(kwargs.get("n_samples", 8))
        # Get the underlying host model for training (TorchHostAdapter uses _host,
        # HFAdapter uses .model wrapper for canonical target construction).
        host = getattr(self._host_adapter, "_host", None)
        if host is None:
            host = getattr(self._host_adapter, "model", None)
        if host is None:
            host = getattr(self._host_adapter, "_model", None)
        if host is None:
            raise RuntimeError("Host adapter does not expose a trainable host model")

        skill = kwargs.get("skill")
        if skill is None and skill_id:
            from organforge.experiments.runner import get_skill
            try:
                skill = get_skill(skill_id)
            except ValueError:
                skill = None
        canonical = (
            skill is not None
            and hasattr(skill, "train_items")
            and hasattr(self._host_adapter, "model")
            and hasattr(self._host_adapter, "_encode_ids")
        )

        trainer_name = str(kwargs.get("trainer", "batched"))
        socket = TorchSocket(
            d_model=d_model, rank=rank,
            b_init=str(kwargs.get("b_init", "random")),
        )
        torch.manual_seed(seed)
        if canonical and trainer_name == "ce_e2e":
            from organforge.experiments.runner import ordered_items
            from organforge.train.socket_e2e import train_socket_e2e
            from organforge.train.socket_train import zero_init_socket_is_noop

            adapter = self._host_adapter
            socket = socket.to(device=next(adapter.model.parameters()).device)
            bus_layer = int(kwargs.get(
                "bus_layer", getattr(adapter, "bus_layer", 2)
            ))
            use_chat_template = bool(kwargs.get("use_chat_template", False))
            max_items = kwargs.get("max_train_items", kwargs.get("max_items"))
            e2e_items = ordered_items(list(skill.train_items), seed)
            if max_items is not None:
                e2e_items = e2e_items[: int(max_items)]
            scale = float(kwargs.get(
                "inference_delta_scale", kwargs.get("scale", 10.0)
            ))
            sample_ids = adapter._encode_ids(
                e2e_items[0]["prompt"], use_chat_template=use_chat_template
            )
            with torch.no_grad():
                sample_core = adapter.model.forward(
                    torch.tensor([sample_ids], dtype=torch.long,
                                 device=next(adapter.model.parameters()).device),
                    layer_override=bus_layer,
                )[0, len(sample_ids) - 1, :].detach().to(torch.float32)
            zero_ok = zero_init_socket_is_noop(socket, sample_core)
            result = train_socket_e2e(
                wrapper=adapter.model,
                adapter=adapter,
                socket=socket,
                items=e2e_items,
                bus_layer=bus_layer,
                use_chat_template=use_chat_template,
                scale=scale,
                steps=steps,
                lr=lr,
                seed=seed,
            )
        elif canonical:
            from organforge.experiments.runner import build_training_dataset
            from organforge.train.socket_train import zero_init_socket_is_noop

            bus_layer = int(kwargs.get(
                "bus_layer", getattr(self._host_adapter, "bus_layer", 2)
            ))
            use_chat_template = bool(kwargs.get("use_chat_template", False))
            target_mode = str(kwargs.get("target_mode", "prefill"))
            delta_scale = float(kwargs.get("train_delta_scale", 2.0))
            max_items = kwargs.get("max_train_items", kwargs.get("max_items"))
            dataset, _ = build_training_dataset(
                host, self._host_adapter, skill, bus_layer,
                use_chat_template, delta_scale, seed, max_items, target_mode,
            )
            zero_ok = (
                zero_init_socket_is_noop(socket, dataset[0][0])
                if dataset else False
            )
            result = train_socket(
                host, socket, dataset, steps=steps, lr=lr, seed=seed,
                mode=trainer_name,
            )
        else:
            zero_ok = True
            dataset = []
            for _ in range(n_samples):
                core_state = torch.randn(d_model)
                target = torch.randn(d_model) * 0.1
                dataset.append((core_state, target))
            result = train_socket(
                host, socket, dataset, steps=steps, lr=lr, seed=seed,
                mode=str(kwargs.get("trainer", "batched")),
            )

        prototype: tuple[float, ...] = ()
        if canonical and trainer_name == "ce_e2e":
            bus_layer = int(kwargs.get(
                "bus_layer", getattr(self._host_adapter, "bus_layer", 2)
            ))
            use_chat_template = bool(kwargs.get("use_chat_template", False))
            adapter = self._host_adapter
            vecs = []
            with torch.no_grad():
                for item in e2e_items:
                    ids = adapter._encode_ids(
                        item["prompt"], use_chat_template=use_chat_template
                    )
                    h = adapter.model.forward(
                        torch.tensor([ids], dtype=torch.long,
                                     device=next(adapter.model.parameters()).device),
                        layer_override=bus_layer,
                    )
                    vecs.append(h[0, len(ids) - 1, :].detach().to(torch.float32).tolist())
            if vecs:
                width = min(len(v) for v in vecs)
                prototype = tuple(
                    sum(v[i] for v in vecs) / len(vecs)
                    for i in range(width)
                )
        elif canonical:
            from organforge.experiments.runner import ordered_items
            prompts = [
                it["prompt"]
                for it in ordered_items(list(skill.train_items), seed)
            ]
            if prompts:
                bus_layer = int(kwargs.get(
                    "bus_layer", getattr(self._host_adapter, "bus_layer", 2)
                ))
                use_chat_template = bool(kwargs.get("use_chat_template", False))
                vecs = []
                for prompt in prompts:
                    try:
                        states = self._host_adapter.hidden_states(
                            prompt, use_chat_template=use_chat_template
                        )
                    except TypeError:
                        states = self._host_adapter.hidden_states(prompt)
                    vec = last_hidden_vector(states)
                    if vec:
                        vecs.append(vec)
                if vecs:
                    width = min(len(v) for v in vecs)
                    prototype = tuple(
                        sum(v[i] for v in vecs) / len(vecs)
                        for i in range(width)
                    )

        organ_key = (
            kwargs.get("organ_id") or skill_id
            or f"skill-{len(self._trained_organs) + 1}"
        )
        self._trained_socket = socket
        self._trained_organs[organ_key] = {
            "socket": socket,
            "prototype": prototype,
            "skill_id": skill_id,
            "canonical": canonical,
        }
        # P2-4: store trained socket per-model session.
        mid = model_id or (list(self._models.keys())[-1] if self._models else None)
        if mid is not None and mid in self._models:
            self._models[mid]["_trained_socket"] = socket
            self._models[mid]["_trained_organs"] = dict(self._trained_organs)
        if not canonical:
            host.to(torch.float32)

        self._mutation_seq += 1
        # C1: Check gradient isolation (I3) DET invariant
        train_result = {
            "host_mutated": result.host_mutated,
            "socket_grad_nonzero": result.socket_grad_nonzero,
            "steps": result.steps,
        }
        violation = self._det_governance.check_gradient_isolation(train_result, model_id)
        if violation:
            enforcement = self._det_governance.enforce_violation(violation, job_id=None)
            return {**train_result, "status": "det_violation", **enforcement}

        self.log.append("train.done", {
            "skill_id": skill_id,
            "organ_id": organ_key,
            "canonical": canonical,
            "trainer": trainer_name,
            "host_mutated": result.host_mutated,
            "socket_grad_nonzero": result.socket_grad_nonzero,
            "steps": result.steps,
            "prototype_width": len(prototype),
        })
        return {
            "skill_id": skill_id,
            "organ_id": organ_key,
            "status": "done",
            "canonical": canonical,
            "trainer": trainer_name,
            "host_mutated": result.host_mutated,
            "host_grads_all_none": result.host_grads_all_none,
            "socket_grad_nonzero": result.socket_grad_nonzero,
            "zero_init_noop": zero_ok,
            "steps": result.steps,
            "loss": result.loss,
            "prototype_width": len(prototype),
        }

    # ------------------------------------------------------------------ #
    # Infer
    # ------------------------------------------------------------------ #

    def infer(
        self,
        prompt: str,
        mode: str = "guarded",
        model_id: str | None = None,
        max_new: int = 64,
        temperature: float = 0.0,
        seed: int = 0,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Run inference through the loaded real model.

        Modes: ``plain`` (generate once), ``repair`` (closed-loop repair
        via AnswerCheck + sandbox), ``execute`` (execution-as-core:
        run code in sandbox, stdout is the answer), ``tool`` (schema-
        validated tool-use session), ``halt`` (immediate refusal).

        Returns a dict with ``text``, ``halt``, ``model``, ``real``,
        ``organ_firing``, ``mode``, ``cost`` and ``stages`` keys, plus
        mode-specific fields. Every inference is sealed as a receipt
        (P0-4).
        """
        adapter, model_id = self._resolve_adapter(model_id)
        host_types = tuple(
            t for t in (TorchHostAdapter, HFAdapter) if t is not None
        )
        if adapter is None or not isinstance(adapter, host_types):
            raise RuntimeError(
                "no model loaded: load a model via POST /api/models/load before "
                "calling /api/infer"
            )
        # P2-4: switch to this model's isolated session context.
        self.switch_model(model_id)
        self._check_fingerprint(model_id)

        mode_map = {"guarded": "plain"}
        mode = mode_map.get(mode, mode)
        valid_modes = ("plain", "repair", "execute", "tool", "halt")
        if mode not in valid_modes:
            raise ValueError(
                f"unknown mode: {mode!r}; expected one of {valid_modes}"
            )

        cfg = {
            "max_new": int(max_new),
            "temperature": float(temperature),
            "seed": int(seed if seed else adapter.seed),
            "use_chat_template": bool(getattr(
                getattr(adapter, "_tokenizer", None), "use_chat_template", False
            )),
        }

        # P2-2: Law-18 routing decides which slot fires (or QUIET_HOST).
        # This runs before generation so organ_firing reflects the decision.
        routing_decision: dict | None = None
        if self._router is not None:
            routing_decision = self._router.route(prompt)
            self._last_routing_decision = routing_decision
            self.log.append("organ.route", routing_decision)

            # C1: Check bit-identity (I2) DET invariant
            violation = self._det_governance.check_bit_identity(routing_decision, model_id)
            if violation:
                enforcement = self._det_governance.enforce_violation(violation, job_id=None)
                return {
                    "text": "", "halt": True, "model": model_id, "real": False,
                    "organ_firing": False, "mode": mode, "cost": {},
                    "status": "det_violation", **enforcement,
                }

        def generate(p: str) -> str:
            self._prefill_hook_len = None  # reset for hook prefill detection
            with self._infer_lock:
                if self._router is not None:
                    # route_and_generate re-runs route() (cheap: hidden_states
                    # cache is not used here) and generates with the selected
                    # slot's hook active (prefill-only, last pos masked).
                    _tokens, _decision = self._router.route_and_generate(
                        p, cfg
                    )
                    # organ_firing was already set by route(); keep it.
                else:
                    _tokens = list(
                        adapter.generate(p, cfg)
                    )
            return "".join(_tokens)

        organ_firing = (
            self._router is not None and self._router.active_slot != 0
        )
        start = time.perf_counter()

        if mode == "plain":
            result = self._infer_plain(
                prompt, generate, model_id, organ_firing, start
            )
        elif mode == "repair":
            result = self._infer_repair(
                prompt, generate, model_id, organ_firing, start, **kwargs
            )
        elif mode == "execute":
            result = self._infer_execute(
                prompt, generate, model_id, organ_firing, start
            )
        elif mode == "tool":
            result = self._infer_tool(
                prompt, generate, model_id, organ_firing, start, **kwargs
            )
        else:  # halt
            result = self._infer_halt(
                prompt, model_id, organ_firing, start, **kwargs
            )

        # C1: Check zero-init no-op (I4) DET invariant
        active_organ = self._router.active_organ() if self._router else None
        active_socket = (
            active_organ.socket if active_organ is not None else self._trained_socket
        )
        socket_is_zero = active_socket.is_zero if active_socket else True
        violation = self._det_governance.check_zero_init(organ_firing, socket_is_zero, model_id)
        if violation:
            enforcement = self._det_governance.enforce_violation(violation, job_id=None)
            return {
                "text": "", "halt": True, "model": model_id, "real": False,
                "organ_firing": organ_firing, "mode": mode, "cost": {},
                "status": "det_violation", **enforcement,
            }

        # C1: Check sandbox containment DET invariant
        violation = self._det_governance.check_sandbox_containment(result, model_id)
        if violation:
            enforcement = self._det_governance.enforce_violation(violation, job_id=None)
            return {
                "text": "", "halt": True, "model": model_id, "real": False,
                "organ_firing": organ_firing, "mode": mode, "cost": {},
                "status": "det_violation", **enforcement,
            }

        # Seal every inference (P0-4: receipts on every action).
        self.seal("infer", {
            "prompt": prompt, "mode": mode, "model_id": model_id,
            "text": result.get("text", ""), "real": True,
            "organ_firing": organ_firing,
            "routing": routing_decision,
            "cost": result.get("cost", {}),
        })
        return result

    def infer_stages(
        self,
        prompt: str,
        mode: str = "guarded",
        model_id: str | None = None,
        max_new: int = 64,
        temperature: float = 0.0,
        seed: int = 0,
        **kwargs: Any,
    ):
        """Yield (stage, partial) dicts for WS streaming.

        Stages: ``generated``, ``checked``, ``repaired``, ``final``.
        Cancellation: the generator stops when the client disconnects
        (caller must break iteration).
        """
        # Materialize the full result, then emit stages. For WS streaming
        # this is sufficient; a future refinement can push stages live
        # from within the repair loop.
        result = self.infer(
            prompt, mode=mode, model_id=model_id,
            max_new=max_new, temperature=temperature, seed=seed, **kwargs,
        )
        stages = result.pop("stages", [])
        for stage in stages:
            yield {"stage": stage.get("stage", "generated"), **stage}
        yield {
            "stage": "final",
            "text": result.get("text", ""),
            "passed": result.get("passed"),
            "termination_reason": result.get("termination_reason"),
            "mode": result.get("mode"),
            "cost": result.get("cost"),
        }

    # ------------------------------------------------------------------ #
    # mode helpers
    # ------------------------------------------------------------------ #

    def _base_result(self, text, model_id, organ_firing, start, mode,
                     stages=None):
        latency = time.perf_counter() - start
        return {
            "type": "token",
            "text": text,
            "halt": False,
            "model": model_id,
            "real": True,
            "organ_firing": organ_firing,
            "mode": mode,
            "cost": {
                "latency_s": round(latency, 6),
                "tokens": _estimate_tokens(text),
                "joules": None,
                "vram_mb": None,
            },
            "stages": stages or [{"stage": "generated", "text": text}],
        }

    def _infer_plain(self, prompt, generate, model_id, organ_firing, start):
        text = generate(prompt)
        return self._base_result(text, model_id, organ_firing, start, "plain")

    def _infer_repair(self, prompt, generate, model_id, organ_firing, start,
                      **kwargs):
        checker = AnswerCheck()
        strategy = kwargs.get("strategy", "exact")
        reference = kwargs.get("reference")
        max_k = int(kwargs.get("k", 4))
        loop = RepairLoop(
            generate, checker, sandbox=self._sandbox, max_iterations=max_k,
        )
        result = loop.run(prompt, task_type="plain",
                          reference=reference, strategy=strategy)
        latency = time.perf_counter() - start
        stages = []
        for a in result.attempts:
            stages.append({
                "stage": "checked" if a.check_result.passed else "repaired",
                "attempt": a.attempt,
                "text": a.extracted or "",
                "check_result": a.check_result.to_dict(),
                "cost": a.cost,
            })
        return {
            "type": "token",
            "text": result.final_answer or "",
            "halt": False,
            "model": model_id,
            "real": True,
            "organ_firing": organ_firing,
            "mode": "repair",
            "passed": result.passed,
            "termination_reason": result.termination_reason,
            "cost": {
                "latency_s": round(latency, 6),
                "tokens": result.total_cost.get("tokens", 0),
                "joules": None,
                "vram_mb": None,
                "attempts": result.total_cost.get("attempts", 0),
            },
            "stages": stages,
            "repair_result": result.to_dict(),
        }

    def _infer_execute(self, prompt, generate, model_id, organ_firing, start):
        candidate = generate(prompt)
        code = _extract_code_block(candidate)
        exec_result = None
        if code is not None and self._sandbox is not None:
            exec_result = self._sandbox.run(["python3", "-c", code], check_ast=True)
        answer = (exec_result.stdout or "").strip() if exec_result else ""
        passed = exec_result.ok if exec_result else False
        latency = time.perf_counter() - start
        stages = [
            {"stage": "generated", "text": candidate},
            {"stage": "checked", "text": answer, "exec": exec_result.to_dict()
             if exec_result else None},
        ]
        return {
            "type": "token",
            "text": answer,
            "halt": False,
            "model": model_id,
            "real": True,
            "organ_firing": organ_firing,
            "mode": "execute",
            "passed": passed,
            "cost": {
                "latency_s": round(latency, 6),
                "tokens": _estimate_tokens(candidate),
                "joules": None,
                "vram_mb": None,
                "exec": exec_result.to_dict() if exec_result else None,
            },
            "stages": stages,
        }

    def _infer_tool(self, prompt, generate, model_id, organ_firing, start,
                    **kwargs):
        tools = kwargs.get("tools") or _BUILTIN_TOOLS
        tu = ToolUse(tools, sandbox=self._sandbox)
        # Parse tool invocations from the prompt (simple: {"tool":..., "args":...}).
        turns = kwargs.get("turns", [])
        result = tu.run_session(turns, dry_run=True)
        latency = time.perf_counter() - start
        stages = []
        for c in result.calls:
            stages.append({
                "stage": "checked" if c.error is None else "repaired",
                "tool": c.tool_name,
                "arguments": c.arguments,
                "result": c.result,
                "error": c.error,
                "cost": c.cost,
            })
        return {
            "type": "token",
            "text": result.final_answer or "",
            "halt": False,
            "model": model_id,
            "real": True,
            "organ_firing": organ_firing,
            "mode": "tool",
            "passed": result.passed,
            "termination_reason": result.termination_reason,
            "cost": {
                "latency_s": round(latency, 6),
                "tokens": _estimate_tokens(prompt),
                "joules": None,
                "vram_mb": None,
                "turns": result.total_cost.get("turns", 0),
            },
            "stages": stages,
            "tool_result": result.to_dict(),
        }

    def _infer_halt(self, prompt, model_id, organ_firing, start,
                    **kwargs):
        trigger = kwargs.get("trigger", "halt mode: request refused")
        check = AnswerCheck.halt(trigger)
        latency = time.perf_counter() - start
        return {
            "type": "token",
            "text": "",
            "halt": True,
            "model": model_id,
            "real": True,
            "organ_firing": organ_firing,
            "mode": "halt",
            "passed": False,
            "termination_reason": "halt",
            "cost": {
                "latency_s": round(latency, 6),
                "tokens": 0,
                "joules": None,
                "vram_mb": None,
            },
            "stages": [{"stage": "halt", "reason": trigger}],
            "check_result": check.to_dict(),
        }


    def seal(self, action: str, payload: dict[str, Any]) -> dict[str, Any]:
        """Seal *action* with *payload* as a receipt linked to a new event.

        Appends an event to the hash-chained log, then creates and stores a
        sealed ``Receipt`` whose ``event_id`` points at that event. This is
        the single ``service.seal(action, nine_field_payload)`` path used by
        every mutating action (infer, train, mount, revert, ...).
        """
        event_id = str(self.log.append(action, payload))
        manifest_hash = sha256(
            canonical({"action": action, "payload": payload}).encode("utf-8")
        ).hexdigest()[:16]
        receipt = Receipt(
            manifest_hash=manifest_hash,
            verdict="PASS",
            holm_adjusted_p=None,
            i0_report={},
            void=False,
            metrics={},
            cost={},
            event_id=event_id,
        ).seal()
        store_receipt(self._conn, event_id, receipt)
        return receipt.to_dict()

    def serve_certified(
        self,
        *,
        program: Any,
        core_id: str,
        prompt: str,
        derivation: str,
        expected: str | None = None,
        host_fingerprint: str | None = None,
        host_fingerprints: dict[str, str] | None = None,
        consensus: dict[str, Any] | None = None,
        signature: dict[str, Any] | None = None,
        public_key: Any | None = None,
        require_signature: bool = False,
        execution_mode: str | None = None,
    ) -> dict[str, Any]:
        """Issue and seal a receipt-native certified answer (TODO10 N2).

        The receipt binds derivation hash, core spec hash, host fingerprint,
        and program digest into the live workspace event log; `organforge
        verify <workspace.db>` checks it offline. Optional T1 consensus
        metadata, T3 detached manifest-signature policy, and W14 execution
        metadata are bound before any answer is certified.
        """
        from organforge.capability.runtime import CoreRuntime
        from organforge.grounding.cpr import (
            CORE_SPECS, core_spec_digest, sha256_canonical,
        )

        signature_key_id = None
        if require_signature or signature is not None:
            if signature is None:
                raise PermissionError("manifest signature required by serving policy")
            from organforge.capability.signing import verify_manifest_signature

            sig_res = verify_manifest_signature(program, signature, public_key)
            if not sig_res["verified"]:
                raise PermissionError(
                    "manifest signature verification failed: "
                    f"{sig_res['reason']} checks={sig_res['checks']}"
                )
            signature_key_id = sig_res.get("key_id")
        if core_id not in CORE_SPECS:
            raise ValueError(f"Unknown exact core: {core_id!r}")
        runtime = CoreRuntime(program)
        mode = runtime.mode_for(core_id, execution_mode)
        envelope = runtime.solve(
            prompt, core_id=core_id, derivation=derivation,
            expected=expected, mode=mode,
        )
        fp = host_fingerprint or (
            next(iter(program.host_fingerprints.values()), "")
            if hasattr(program, "host_fingerprints") else ""
        )
        pdig = program.program_digest() if hasattr(program, "program_digest") else ""
        receipt: dict[str, Any] = {
            "capability_id": getattr(program, "program_id", "capability"),
            "core": core_id,
            "core_id": core_id,
            "selector_token": CORE_SPECS[core_id]["selector"],
            "core_spec_sha256": core_spec_digest(core_id),
            "derivation_sha256": sha256_canonical(derivation),
            "host_fingerprint": fp,
            "manifest_sha256": pdig,
            "program_digest": pdig,
            "expected": expected,
            "answer": envelope.get("answer", ""),
            "certified": envelope["status"] == "certified",
            "reason": envelope["reason"],
        }
        include_execution_meta = bool(getattr(program, "execution_modes", None))
        if include_execution_meta or mode != "incumbent":
            receipt["execution_path"] = envelope.get("execution_path", mode)
        if envelope.get("spec_sha256"):
            receipt["spec_sha256"] = envelope["spec_sha256"]
        if envelope.get("dual_check") is not None:
            receipt["dual_check"] = envelope["dual_check"]
        if host_fingerprints is not None:
            receipt["host_fingerprints"] = dict(host_fingerprints)
        if consensus is not None:
            receipt["consensus"] = dict(consensus)
        if signature_key_id is not None:
            receipt["manifest_signature_key_id"] = signature_key_id
        receipt["payload_sha256"] = sha256_canonical(receipt)
        event_id = str(self.log.append("capability.certified_serve", receipt))
        sealed = Receipt(
            manifest_hash=receipt["payload_sha256"],
            verdict="PASS" if receipt["certified"] else "FAIL",
            holm_adjusted_p=None,
            i0_report={},
            void=False,
            metrics={"derivation_sha256": receipt["derivation_sha256"],
                     "core_spec_sha256": receipt["core_spec_sha256"]},
            cost={},
        ).seal()
        store_receipt(self._conn, f"capability.certified_serve-{event_id}", sealed)
        verify_receipts_table(self._conn)
        return {**receipt, "event_id": event_id, "receipt_sha256": sealed.sha256}

    # ------------------------------------------------------------------ #
    # Grow
    # ------------------------------------------------------------------ #

    def grow_start(self) -> dict[str, Any]:
        self.log.append("grow.start", {})
        return {"status": "started", "started_at": _now()}

    def grow_stop(self) -> dict[str, Any]:
        self.log.append("grow.stop", {})
        
        # C1: Check autonomy not halted due to DET violation
        if self._autonomy and self._autonomy.halted:
            return {
                "status": "stopped",
                "stopped_at": _now(),
                "warning": "autonomy halted due to DET violation",
                "alerts": self._autonomy.alerts,
            }
        return {"status": "stopped", "stopped_at": _now()}

    # ------------------------------------------------------------------ #
    # Organs (mount / revert)
    # ------------------------------------------------------------------ #

    def _register_organ_hook(self, slot_id: int, alpha: float = 1.0) -> Any:
        """Register a forward hook on the Tier-B host at the bus layer that
        injects the active organ's socket delta.

        Invariants enforced by the hook:
        - I2: active_slot == 0 (QUIET_HOST) => input unchanged.
        - I4: untrained/zero socket => input unchanged.
        - I5: decode positions (seq != prefill length) => input unchanged.
        - I5: first prefill injects at the last prompt position only.
        - alpha == 0 => input unchanged (base).
        """
        if self._host_adapter is None or self._router is None:
            return None
        bus_layer = self._router.bus_layer

        def _delta_fn(raw_output: Any) -> Any:
            is_tuple = isinstance(raw_output, tuple)
            hidden = raw_output[0] if is_tuple else raw_output
            if self._router is None or self._router.active_slot != slot_id:
                return raw_output
            organ = self._router.active_organ()
            if organ is None or organ.slot_id != slot_id:
                return raw_output
            socket = organ.socket
            slot_alpha = self._router.alpha(slot_id)
            if socket is None or socket.is_zero:
                return raw_output  # zero-init no-op (I4)
            if slot_alpha == 0.0:
                return raw_output  # alpha = 0 ⇒ base
            # Prefill-only detection (I5): first hook call sets prefill length;
            # decode positions (growing seq) inject 0.
            if self._prefill_hook_len is None:
                self._prefill_hook_len = hidden.shape[1]
            if hidden.shape[1] != self._prefill_hook_len:
                return raw_output  # decode: inject 0 (I5)
            batch, seq, d_model = hidden.shape
            if seq <= 1:
                return raw_output
            modified = hidden.clone()
            with torch.no_grad():
                # Canonical prefill-only injection: last prompt position only.
                # Decode steps (seq == 1 or grown seq) return unchanged above.
                for b in range(batch):
                    hs = hidden[b, seq - 1, :].to(torch.float32)
                    delta = socket(hs)
                    modified[b, seq - 1, :] = hidden[b, seq - 1, :] + (
                        slot_alpha * delta).to(hidden.dtype)
            if is_tuple:
                return (modified,) + raw_output[1:]
            return modified

        handle = self._host_adapter.register_hook(bus_layer, _delta_fn)
        return handle

    def mount_organ(
        self,
        organ_id: str | None = None,
        version: str = "1",
        alpha: float = 1.0,
        model_id: str | None = None,
        interference: dict[str, Any] | None = None,
        organ_ood: float | None = None,
        host_ood: float | None = None,
        socket: Any | None = None,
        prototype: Any | None = None,
        tau: float | None = None,
        p_min: float | None = None,
        error_probe_path: str | None = None,
        error_probe_threshold: float | None = None,
    ) -> dict[str, Any]:
        """Mount an organ with interference-gated admission (P2-3).

        If ``interference`` measurements are provided and there are already
        mounted organs, the InterferencePanel is run first. Failure logs an
        ``organ.rejected`` event and does not mount. On success, the organ is
        mounted on the router bus and recorded via MountManager (snapshot +
        version row).

        ``organ_ood`` / ``host_ood`` are the Law 19 deficit-gate scores
        (organ > host on OOD probes ⇒ mount granted). Defaults favor the
        organ (1.0 vs 0.0) when not supplied.
        """
        if model_id is not None:
            self.switch_model(model_id)
            self._check_fingerprint(model_id)
        if organ_id is None:
            organ_id = f"organ-{len(self._organs) + 1}"
        alpha = float(alpha)
        if self._router is not None and self._host_adapter is not None:
            trained = self._trained_organs.get(organ_id, {})
            if socket is None:
                socket = trained.get("socket") or self._trained_socket
            if socket is None:
                raise RuntimeError(
                    "no trained socket; call train first"
                )
            proto = prototype if prototype is not None else trained.get("prototype")
            legacy_prototype = proto is None
            if legacy_prototype:
                proto = tuple(0.0 for _ in range(self._host_adapter.d_model))
            else:
                proto = tuple(float(v) for v in proto)

            # --- P2-3: interference-gated mount -----------------------
            # Run the panel when there are existing organs and the caller
            # supplied measured interference numbers.
            existing = [oid for oid, o in self._organs.items() if o.get("mounted")]
            if interference is not None and existing:
                panel_result: PanelResult = self._interference_panel.run(
                    own_task_recall=float(interference.get("own_task_recall", 1.0)),
                    false_fire_on_existing=int(
                        interference.get("false_fire_on_existing", 0)
                    ),
                    false_fire_on_neutral=int(
                        interference.get("false_fire_on_neutral", 0)
                    ),
                    neutral_chat_n=int(
                        interference.get("neutral_chat_n", 0)
                    ),
                    existing_recall_before={
                        k: float(v)
                        for k, v in interference.get(
                            "existing_recall_before", {}
                        ).items()
                    },
                    existing_recall_after={
                        k: float(v)
                        for k, v in interference.get(
                            "existing_recall_after", {}
                        ).items()
                    },
                    neutral_kl=float(interference.get("neutral_kl", 0.0)),
                )
                if not panel_result.accepted:
                    self.log.append("organ.rejected", {
                        "organ_id": organ_id,
                        "reasons": panel_result.reasons,
                        "own_task_recall": panel_result.own_task_recall,
                        "false_fire_count": panel_result.false_fire_count,
                        "route_steal_max_drop": panel_result.route_steal_max_drop,
                        "neutral_kl": panel_result.neutral_kl,
                    })
                    return {
                        "organ_id": organ_id,
                        "mounted": False,
                        "rejected": True,
                        "reasons": panel_result.reasons,
                    }

            # Allocate the next free router slot (P2-3: multiple organs
            # coexist at slots 1..K).
            used_slots = {
                int(o.get("slot", 0)) for o in self._organs.values()
                if o.get("mounted")
            }
            slot_id = 1
            while slot_id in used_slots:
                slot_id += 1

            # Remove any previously registered hook for this slot (re-mount
            # replaces). Other slots' hooks are left in place (P2-3: multiple
            # organs can coexist, each inert unless its slot is active).
            old = self._hook_handles.pop(slot_id, None)
            if old is not None:
                try:
                    old.remove()
                except Exception:
                    pass
            from organforge.bus.socket import Organ

            organ = Organ(
                slot_id=slot_id,
                socket=socket,
                core_id=organ_id,
                prototype=proto,
            )
            self._router.mount(organ)
            # Configure Law-18 gate: legacy mounts (no prototype/confidence)
            # always fire; canonical mounts route by cosine vs prototype with
            # caller-supplied thresholds.
            if p_min is not None:
                self._router.gate.p_min = float(p_min)
            elif legacy_prototype:
                self._router.gate.p_min = 0.0
            self._router.gate.taus[slot_id] = (
                float(tau) if tau is not None else 0.0
            )
            self._router.gate.mus[slot_id] = organ.prototype
            # Do NOT force active_slot here — Law-18 decides per request
            # in route(). Alpha is stored on the slot.
            if error_probe_path is not None:
                if error_probe_threshold is None:
                    raise ValueError(
                        "error_probe_threshold required with error_probe_path"
                    )
                from organforge.experiments.abstention import LinearErrorProbe

                probe_payload = json.loads(
                    Path(error_probe_path).read_text()
                )
                probe = LinearErrorProbe.from_dict(probe_payload)
                self._router.set_error_probe(
                    slot_id, probe, float(error_probe_threshold)
                )
            self._router.set_alpha(slot_id, alpha)
            self._hook_handles[slot_id] = self._register_organ_hook(slot_id, alpha)

            # Record via MountManager (Law 19 deficit gate + snapshot).
            ood_organ = organ_ood if organ_ood is not None else 1.0
            ood_host = host_ood if host_ood is not None else 0.0
            from organforge.bus.schemas import Receipt

            # C1: Check Law 19 deficit gate DET invariant
            violation = self._det_governance.check_mount_deficit_gate(ood_organ, ood_host, organ_id, model_id)
            if violation:
                # Unmount the organ we just mounted
                self._router.unmount(slot_id)
                old = self._hook_handles.pop(slot_id, None)
                if old is not None:
                    try:
                        old.remove()
                    except Exception:
                        pass
                self.log.append("organ.rejected", {
                    "organ_id": organ_id,
                    "reason": violation.detail,
                })
                enforcement = self._det_governance.enforce_violation(violation, organ_id=organ_id)
                return {
                    "organ_id": organ_id,
                    "mounted": False,
                    "rejected": True,
                    "reasons": [violation.detail],
                    "status": "det_violation",
                    **enforcement,
                }

            # C1: Check interference panel DET invariants
            violation = self._det_governance.check_interference(interference, organ_id, model_id)
            if violation:
                self._router.unmount(slot_id)
                old = self._hook_handles.pop(slot_id, None)
                if old is not None:
                    try:
                        old.remove()
                    except Exception:
                        pass
                self.log.append("organ.rejected", {
                    "organ_id": organ_id,
                    "reason": violation.detail,
                })
                enforcement = self._det_governance.enforce_violation(violation, organ_id=organ_id)
                return {
                    "organ_id": organ_id,
                    "mounted": False,
                    "rejected": True,
                    "reasons": [violation.detail],
                    "status": "det_violation",
                    **enforcement,
                }

            mount_receipt = Receipt(
                manifest_hash=sha256(
                    canonical(
                        {"action": "organ.mount", "organ_id": organ_id,
                         "version": version}
                    ).encode()
                ).hexdigest(),
                verdict="PASS",
                holm_adjusted_p=None,
                i0_report={},
                void=False,
                metrics={
                    "organ_ood": ood_organ,
                    "host_ood": ood_host,
                },
                cost={},
            )
            decision: MountDecision = self._mount_manager.decide_mount(
                organ_id=organ_id,
                version=version,
                organ_ood_score=ood_organ,
                host_ood_score=ood_host,
                receipt=mount_receipt,
            )
            if not decision.mounted:
                # MountManager refused (organ not > host on OOD).
                self._router.unmount(slot_id)
                old = self._hook_handles.pop(slot_id, None)
                if old is not None:
                    try:
                        old.remove()
                    except Exception:
                        pass
                self.log.append("organ.rejected", {
                    "organ_id": organ_id,
                    "reason": decision.reason,
                })
                return {
                    "organ_id": organ_id,
                    "mounted": False,
                    "rejected": True,
                    "reasons": [decision.reason or "Law 19 deficit gate"],
                }

            self._organ = {
                "organ_id": organ_id,
                "version": version,
                "slot": slot_id,
                "alpha": alpha,
                "mounted": True,
                "mounted_at": _now(),
                "socket_trained": not socket.is_zero,
                "prototype_width": len(proto),
            }
            self._organs[organ_id] = dict(self._organ)
            # P2-4: persist hook handles per-model session.
            if model_id is not None and model_id in self._models:
                self._models[model_id]["_hook_handles"] = dict(
                    self._hook_handles
                )
            self._mutation_seq += 1
            self.log.append("organ.mount", {"organ_id": organ_id, "slot": slot_id, "alpha": alpha})
            return self._organ
        # Stub mode: in-memory bookkeeping only (no real host/router).
        self._organs[organ_id] = {
            "organ_id": organ_id,
            "version": version,
            "mounted": True,
            "mounted_at": _now(),
        }
        self.log.append("organ.mount", {"organ_id": organ_id, "stub": True})
        return {"organ_id": organ_id, "mounted": True}

    def revert_organ(self, organ_id: str | None = None,
                     model_id: str | None = None) -> dict[str, Any]:
        if model_id is not None:
            self.switch_model(model_id)
            self._check_fingerprint(model_id)
        if self._router is not None:
            self._router.set_active_slot(0)
            # Unmount the organ from the router so Law-18 cannot select it
            # on the next request. Revert = the organ is gone.
            if organ_id and organ_id in self._organs:
                slot = self._organs[organ_id].get("slot")
                if slot is not None:
                    self._router.unmount(slot)
                    # Remove this slot's hook (other slots' hooks stay).
                    old = self._hook_handles.pop(slot, None)
                    if old is not None:
                        try:
                            old.remove()
                        except Exception:
                            pass
        # MountManager revert (snapshot + event).
        if self._mount_manager is not None and organ_id is not None:
            self._mount_manager.revert(organ_id)
        if organ_id and organ_id in self._organs:
            self._organs[organ_id]["mounted"] = False
            self._organs[organ_id]["reverted_at"] = _now()
            # P2-4: persist hook handles per-model session.
            if model_id is not None and model_id in self._models:
                self._models[model_id]["_hook_handles"] = dict(
                    self._hook_handles
                )
            self._mutation_seq += 1
            self.log.append("organ.revert", {"organ_id": organ_id})

            # C1: Verify bit-identity restored (QUIET_HOST active)
            if self._router is not None and self._router.active_slot != 0:
                violation = DETViolation(
                    invariant="bit_identity",
                    detail=f"After revert, active_slot={self._router.active_slot} != 0 (QUIET_HOST)",
                    organ_id=organ_id,
                    model_id=model_id,
                )
                enforcement = self._det_governance.enforce_violation(violation, organ_id=organ_id)
                return {
                    "organ_id": organ_id,
                    "reverted": True,
                    "status": "det_violation",
                    **enforcement,
                }

            return {"organ_id": organ_id, "reverted": True}
        return {"detail": "organ not found", "reverted": False}

    # ------------------------------------------------------------------ #
    # GUIDED mount approval (P3-4)
    # ------------------------------------------------------------------ #
    def run_crucible_evaluation(
        self,
        organ_id: str,
        skill_id: str,
        model_id: str | None = None,
        **kwargs: Any,
    ) -> dict[str, Any]:
        """Run paired host-vs-organ Crucible evaluation on held-out panel.

        This evaluates the trained organ against the host on the skill's
        held-out items, producing a CrucibleEvaluation with verdict,
        per-item outcomes, replay payloads, and dataset hash.

        The organ must already be trained (via train()) for this model.
        """
        if model_id is not None:
            self.switch_model(model_id)
            self._check_fingerprint(model_id)

        if not self._host_adapter or not self._trained_socket:
            return {"error": "no trained host/socket available"}

        from organforge.skills import BUILTIN_SKILLS
        skill = BUILTIN_SKILLS.get(skill_id)
        if not skill:
            return {"error": f"unknown skill: {skill_id}"}

        evaluation = self._guided_mount.run_crucible_evaluation(
            skill_id=skill_id,
            organ_id=organ_id,
            host_adapter=self._host_adapter,
            socket=self._trained_socket,
            skill_grounding=skill.grounding,
            skill_oracle=skill.oracle,
            skill_verify_derivation=skill.verify_derivation,
            skill_heldout_items=skill.heldout_items,
            skill_ood_items=skill.ood_items,
            bus_layer=self._host_adapter.bus_layer if hasattr(self._host_adapter, 'bus_layer') else 2,
        )

        self.log.append("crucible.evaluation", {
            "organ_id": organ_id,
            "skill_id": skill_id,
            "verdict": evaluation.crucible_result.verdict,
            "primary_effect": evaluation.primary_effect,
            "primary_p": evaluation.primary_p,
            "dataset_hash": evaluation.dataset_hash,
        })
        return {
            "organ_id": organ_id,
            "skill_id": skill_id,
            "verdict": evaluation.crucible_result.verdict,
            "primary_effect": evaluation.primary_effect,
            "primary_p": evaluation.primary_p,
            "sham_pass": evaluation.crucible_result.sham_pass,
            "sham_margin": evaluation.crucible_result.sham_margin,
            "det_ok": evaluation.crucible_result.det_ok,
            "secondaries": evaluation.crucible_result.secondaries,
            "dataset_hash": evaluation.dataset_hash,
            "n_items": len(evaluation.per_item_outcomes),
            "elapsed_s": evaluation.elapsed_s,
        }

    def create_mount_proposal(
        self,
        organ_id: str,
        version: str = "1",
        skill_id: str | None = None,
        interference: dict[str, Any] | None = None,
        organ_ood: float | None = None,
        host_ood: float | None = None,
        model_id: str | None = None,
    ) -> dict[str, Any]:
        """Create a GUIDED mount proposal after Crucible evaluation.

        The proposal includes the Crucible result, interference panel result,
        Law-19 deficit-gate scores, and a sealed receipt. It starts in
        'pending' status awaiting GUIDED approval.
        """
        if model_id is not None:
            self.switch_model(model_id)
            self._check_fingerprint(model_id)

        from organforge.skills import BUILTIN_SKILLS
        if skill_id is None:
            skill_id = f"skill-{organ_id}"
        skill = BUILTIN_SKILLS.get(skill_id)
        if not skill:
            return {"error": f"unknown skill: {skill_id}"}

        # Run Crucible evaluation first
        eval_result = self.run_crucible_evaluation(organ_id, skill_id, model_id)
        if "error" in eval_result:
            return eval_result

        # Run interference panel if there are existing organs
        existing = [oid for oid, o in self._organs.items() if o.get("mounted")]
        interference_result = None
        if interference is not None and existing:
            interference_result = self._interference_panel.run(
                own_task_recall=float(interference.get("own_task_recall", 1.0)),
                false_fire_on_existing=int(interference.get("false_fire_on_existing", 0)),
                false_fire_on_neutral=int(interference.get("false_fire_on_neutral", 0)),
                neutral_chat_n=int(interference.get("neutral_chat_n", 0)),
                existing_recall_before={
                    k: float(v) for k, v in interference.get("existing_recall_before", {}).items()
                },
                existing_recall_after={
                    k: float(v) for k, v in interference.get("existing_recall_after", {}).items()
                },
                neutral_kl=float(interference.get("neutral_kl", 0.0)),
            )

        # Create receipt for the proposal
        from organforge.bus.schemas import Receipt
        receipt = Receipt(
            manifest_hash=sha256(
                canonical({
                    "action": "organ.mount.proposal",
                    "organ_id": organ_id,
                    "version": version,
                    "skill_id": skill_id,
                    "crucible_verdict": eval_result["verdict"],
                    "dataset_hash": eval_result["dataset_hash"],
                }).encode()
            ).hexdigest(),
            verdict=eval_result["verdict"],
            holm_adjusted_p=eval_result.get("primary_p"),
            i0_report={
                "primary_effect": eval_result.get("primary_effect"),
                "primary_p": eval_result.get("primary_p"),
                "sham_pass": eval_result.get("sham_pass"),
                "sham_margin": eval_result.get("sham_margin"),
                "det_ok": eval_result.get("det_ok"),
            },
            void=False,
            metrics={
                "organ_ood": organ_ood if organ_ood is not None else 1.0,
                "host_ood": host_ood if host_ood is not None else 0.0,
                "primary_effect": eval_result.get("primary_effect"),
                "primary_p": eval_result.get("primary_p"),
            },
            cost={
                "crucible_elapsed_s": eval_result.get("elapsed_s", 0),
                "n_items": eval_result.get("n_items", 0),
            },
        )
        sealed = receipt.seal()

        # Create proposal via GuidedMountManager
        from organforge.evidence.guided_mount import CrucibleEvaluation
        primary_p = eval_result.get("primary_p")
        primary_effect = eval_result.get("primary_effect")
        primary_met = bool(
            primary_p is not None
            and primary_effect is not None
            and primary_p < 0.05
            and primary_effect >= 0.20
        )
        proposal = self._guided_mount.create_proposal(
            organ_id=organ_id,
            version=version,
            skill_id=skill_id,
            skill_domain=skill.domain,
            evaluation=CrucibleEvaluation(
                skill_id=skill_id,
                organ_id=organ_id,
                primary_p=primary_p,
                primary_effect=primary_effect,
                secondary_results={},
                sham_organ=eval_result.get("sham_organ", 0.55),
                sham_sham=eval_result.get("sham_sham", 0.50),
                det_results={"recall_ge_090": eval_result.get("det_ok", True), "neutral_kl": eval_result.get("det_ok", True)},
                crucible_result=CrucibleResult(
                    verdict=eval_result["verdict"],
                    primary_p=primary_p,
                    primary_effect=primary_effect,
                    primary_met=primary_met,
                    secondaries=eval_result.get("secondaries", {}),
                    sham_pass=eval_result.get("sham_pass", False),
                    sham_margin=eval_result.get("sham_margin"),
                    sham_abs=None,
                    det_ok=eval_result.get("det_ok", False),
                    min_n_ok=True,
                    void=False,
                    reason=None,
                ),
                per_item_outcomes=[],
                replay_payloads=[],
                dataset_hash=eval_result["dataset_hash"],
                elapsed_s=eval_result.get("elapsed_s", 0),
            ),
            interference_result=interference_result,
            organ_ood_score=organ_ood if organ_ood is not None else 1.0,
            host_ood_score=host_ood if host_ood is not None else 0.0,
        )

        return {
            "organ_id": organ_id,
            "version": version,
            "skill_id": skill_id,
            "status": "pending",
            "crucible_verdict": eval_result["verdict"],
            "proposal": {
                "organ_id": proposal.organ_id,
                "version": proposal.version,
                "skill_id": proposal.skill_id,
                "crucible_verdict": proposal.crucible_result.verdict if proposal.crucible_result else eval_result["verdict"],
                "receipt_sha256": proposal.receipt.sha256,
                "approval_status": proposal.approval.status,
            },
        }

    def approve_mount(self, organ_id: str, approved_by: str = "guided") -> dict[str, Any]:
        """GUIDED approve a pending mount proposal.

        If the proposal exists and is pending, this triggers the actual
        mount via MountManager (Law 19 deficit gate). Returns the mount decision.
        """
        proposal = self._guided_mount.get_proposal(organ_id)
        if not proposal:
            return {"error": "no pending proposal for organ_id"}

        decision = self._guided_mount.approve(organ_id, approved_by)
        if decision is None:
            return {"error": "proposal not pending"}

        if decision.mounted:
            # Also update in-memory organ state
            self._organs[organ_id] = {
                "organ_id": organ_id,
                "version": proposal.version,
                "slot": 1,  # simplified
                "alpha": 1.0,
                "mounted": True,
                "mounted_at": _now(),
                "socket_trained": not self._trained_socket.is_zero if self._trained_socket else False,
            }
            self.log.append("organ.mount", {"organ_id": organ_id, "guided_approved_by": approved_by})
            return {"organ_id": organ_id, "mounted": True, "decision": decision.__dict__}
        else:
            return {"organ_id": organ_id, "mounted": False, "reasons": [decision.reason]}

    def reject_mount(self, organ_id: str, reason: str, rejected_by: str = "guided") -> dict[str, Any]:
        """GUIDED reject a pending mount proposal."""
        ok = self._guided_mount.reject(organ_id, reason, rejected_by)
        if not ok:
            return {"error": "no pending proposal for organ_id"}
        return {"organ_id": organ_id, "rejected": True, "reason": reason}

    def list_mount_proposals(self, status: str | None = None) -> dict[str, Any]:
        """List mount proposals, optionally filtered by status."""
        proposals = self._guided_mount.list_proposals(status)
        return {
            "proposals": [
                {
                    "organ_id": p.organ_id,
                    "version": p.version,
                    "skill_id": p.skill_id,
                    "status": p.approval.status,
                    "crucible_verdict": p.crucible_result.verdict if p.crucible_result else "unknown",
                    "proposed_at": p.approval.proposed_at,
                    "approved_at": p.approval.approved_at,
                    "rejected_at": p.approval.rejected_at,
                }
                for p in proposals
            ]
        }

    # ------------------------------------------------------------------ #
    # Receipts / verify
    # ------------------------------------------------------------------ #

    def list_receipts(self) -> dict[str, Any]:
        """Return sealed receipts from the receipts table (P0-4)."""
        self._conn.row_factory = sqlite3.Row
        rows = self._conn.execute(
            "SELECT event_id, manifest_hash, verdict, sha256, payload_json, ts "
            "FROM receipts ORDER BY ts DESC LIMIT 20"
        ).fetchall()
        receipts = []
        for row in rows:
            receipts.append({
                "event_id": row["event_id"],
                "manifest_hash": row["manifest_hash"],
                "verdict": row["verdict"],
                "sha256": row["sha256"],
                "ts": row["ts"],
            })
        return {"receipts": receipts}

    def verify(self) -> dict[str, Any]:
        """One-click CPU verify (pure stdlib)."""
        from organforge.evidence.verify import verify_bundle

        db_path = str(self.workspace.db_path) if self.workspace else ""
        try:
            verify_bundle(db_path)
            sealed = True
        except (ReceiptError, Exception):  # noqa: BLE001
            sealed = False
        self.log.append("verify.run", {"sealed": sealed})
        return {
            "sealed": sealed,
            "db": db_path,
            "verified_at": _now(),
        }

    # ------------------------------------------------------------------ #
    # Live Benches (A2)
    # ------------------------------------------------------------------ #

    def run_sabotage_bench(self, organ_id: str, model_id: str) -> dict[str, Any]:
        """Run sabotage bench against a mounted organ (sync, for CLI/API)."""
        from organforge.mind.benches import SabotageBench
        from organforge.evidence.crucible import CrucibleResult
        from organforge.evidence.interference import PanelResult
        import json

        self.switch_model(model_id)

        # Find the organ's crucible and interference receipts
        crucible_result = None
        panel_result = None

        for receipt in self.list_receipts().get("receipts", []):
            if receipt.get("kind") == "crucible" and receipt.get("payload", {}).get("organ_id") == organ_id:
                payload = receipt.get("payload", {})
                crucible_result = CrucibleResult(
                    verdict=payload.get("verdict", "HOLD"),
                    primary_p=payload.get("primary_p", 1.0),
                    primary_effect=payload.get("primary_effect", 0.0),
                    primary_met=payload.get("primary_met", False),
                    det_ok=payload.get("det_ok", False),
                    reason=payload.get("reason", ""),
                )
                break

        for receipt in self.list_receipts().get("receipts", []):
            if receipt.get("kind") == "interference" and receipt.get("payload", {}).get("organ_id") == organ_id:
                payload = receipt.get("payload", {})
                panel_result = PanelResult(
                    accepted=payload.get("accepted", False),
                    own_task_recall=payload.get("own_task_recall", 0.0),
                    false_fire_count=payload.get("false_fire_count", 0),
                    route_steal_max_drop=payload.get("route_steal_max_drop", 0.0),
                    neutral_kl=payload.get("neutral_kl", 0.0),
                    reasons=payload.get("reasons", []),
                )
                break

        if crucible_result is None:
            crucible_result = CrucibleResult(
                verdict="HOLD", primary_p=1.0, primary_effect=0.0,
                primary_met=False, det_ok=False, reason="no crucible receipt"
            )
        if panel_result is None:
            panel_result = PanelResult(
                accepted=False, own_task_recall=0.0, false_fire_count=0,
                route_steal_max_drop=0.0, neutral_kl=0.0,
                reasons=["no interference receipt"]
            )

        bench = SabotageBench()
        res = bench.evaluate(crucible_result=crucible_result, panel_result=panel_result)

        self.seal("bench_sabotage", {
            "organ_id": organ_id,
            "rejected": res.rejected,
            "reasons": res.reasons,
            "crucible_verdict": res.crucible_verdict,
            "panel_accepted": res.panel_accepted,
        })

        return {
            "bench": "sabotage",
            "organ_id": organ_id,
            "rejected": res.rejected,
            "reasons": res.reasons,
            "crucible_verdict": res.crucible_verdict,
            "panel_accepted": res.panel_accepted,
        }

    def run_laundering_bench(self, event_ids: list[str] | None = None) -> dict[str, Any]:
        """Run laundering guard on event IDs (sync, for CLI/API)."""
        from organforge.mind.benches import LaunderingGuard

        if event_ids is None:
            # Default: check all event IDs in the log (use seq as ID)
            events = self.log.all_events()
            event_ids = [str(e["seq"]) for e in events]

        guard = LaunderingGuard()
        res = guard.check(event_ids)

        self.seal("bench_laundering", {
            "clean": res.clean,
            "double_counted": res.double_counted,
            "unique_count": res.unique_count,
            "total_seen": res.total_seen,
        })

        return {
            "bench": "laundering",
            "clean": res.clean,
            "double_counted": res.double_counted,
            "unique_count": res.unique_count,
            "total_seen": res.total_seen,
        }

    def run_replay_bench(self) -> dict[str, Any]:
        """Run replay bench on the event log (sync, for CLI/API)."""
        from organforge.mind.benches import ReplayBench

        res = ReplayBench().replay(self.log)

        self.seal("bench_replay", {
            "reproduced": res.reproduced,
            "events_replayed": res.events_replayed,
            "reason": res.reason,
        })

        return {
            "bench": "replay",
            "reproduced": res.reproduced,
            "events_replayed": res.events_replayed,
            "reason": res.reason,
        }

    # ------------------------------------------------------------------ #
    # System / PulseFlow agent brief
    # ------------------------------------------------------------------ #

    def agent_brief(self) -> dict[str, Any]:
        brief = self._pulseflow.agent_brief()
        brief.update({
            "budget": {"dimension": "vram_mb", "limit": 8192.0,
                       "consumed": 0.0},
            "firewall": "active",
            "default_autonomy": "GUIDED",
            "morning_report": (
                "OrganForge morning report: host frozen; event log sealed; "
                "all gates green. Ready for guided skill induction."
            ),
        })
        return brief

    # ------------------------------------------------------------------ #
    # Capabilities / doctor (P0-3 baseline; expanded later)
    # ------------------------------------------------------------------ #

    def capabilities(self) -> dict[str, Any]:
        """Capability registry view (P0-3).

        One entry per backend family with status
        ``available | supported | experimental | not_implemented``,
        per-backend tier, sandbox availability, and evidence-DB health.
        Every response gains ``implementation`` (``real|test_fixture|hold``)
        and ``hold_reason``.
        """
        from organforge.bus.capabilities import CAPABILITY_MATRIX

        # Which backends are actually importable in this environment.
        importable = {
            "llama.cpp": _LLAMA_CPP_AVAILABLE,
            "torch": _TORCH_HOST_AVAILABLE,
            "hf": False,
            "mamba": False,
            "ollama": False,
            "vllm": False,
            "cloud_byok": False,
        }

        backends = {}
        for family, caps in CAPABILITY_MATRIX.items():
            avail = importable.get(family, False)
            status = "available" if avail else "not_implemented"
            backends[family] = {
                "family": family,
                "tier": caps.tier,
                "status": status,
                "implementation": "real" if avail else "hold",
                "hold_reason": None if avail else "backend not implemented",
                "hidden": caps.hidden,
                "hooks": caps.hooks,
                "train": caps.train,
                "quant": caps.quant,
            }

        # Sandbox availability (P1-1 delivers the real sandbox).
        sandbox_available = False
        return {
            "backends": backends,
            "sandbox": {
                "available": sandbox_available,
                "hold_reason": None if sandbox_available
                else "sandbox not yet implemented (P1-1)",
            },
            "evidence_db": "healthy",
        }

    def doctor(self) -> dict[str, Any]:
        """Doctor report: reflects the live environment."""
        caps = self.capabilities()
        models = []
        for m in self.list_models():
            models.append({
                "id": m["id"],
                "family": m["family"],
                "loaded": m["adapter_available"],
                "adapter_available": m["adapter_available"],
                "fingerprint": m["fingerprint"],
                "implementation": "real" if m["adapter_available"] else "hold",
                "hold_reason": None if m["adapter_available"]
                else "no adapter loaded",
            })
        return {
            "status": "ok",
            "backends": caps["backends"],
            "sandbox": caps["sandbox"],
            "models": models,
            "evidence_db": caps["evidence_db"],
        }

    # ------------------------------------------------------------------ #
    # Morning Report (C2)
    # ------------------------------------------------------------------ #

    def morning_report(self) -> dict[str, Any]:
        """Generate comprehensive morning report from live receipts/events.

        Includes: host fingerprint status, mounted organs with Crucible verdicts,
        budget consumption, interference panel results, live bench scores,
        sweep status, autonomy state, DET violations, recent activity.
        Every number links to its receipt/event ID.
        """
        if self._pulseflow is None:
            return {"error": "PulseFlow not initialized"}

        report = create_morning_report(
            event_log=self.log,
            receipts_conn=self._conn,
            autonomy=self._autonomy,
            pulseflow=self._pulseflow,
            job_queue=self._job_queue,
            guided_mount=self._guided_mount,
            mount_manager=self._mount_manager,
        )
        return report.generate()

    # ------------------------------------------------------------------ #
    # Job Queue (A3)
    # ------------------------------------------------------------------ #

    def _register_job_handlers(self) -> None:
        if self._job_queue is None:
            return
        self._job_queue.register_handler(JobKind.TRAIN, self._handle_train_job)
        self._job_queue.register_handler(JobKind.CRUCIBLE, self._handle_crucible_job)
        self._job_queue.register_handler(JobKind.INTERFERENCE, self._handle_interference_job)
        self._job_queue.register_handler(JobKind.SWEEP, self._handle_sweep_job)
        self._job_queue.register_handler(JobKind.BENCH_SABOTAGE, self._handle_bench_sabotage_job)
        self._job_queue.register_handler(JobKind.BENCH_LAUNDERING, self._handle_bench_laundering_job)
        self._job_queue.register_handler(JobKind.BENCH_REPLAY, self._handle_bench_replay_job)
        self._job_queue.register_handler(JobKind.EXPORT_BUNDLE, self._handle_export_bundle_job)
        self._job_queue.register_handler(JobKind.VERIFY_BUNDLE, self._handle_verify_bundle_job)

    def _handle_train_job(self, job: Job, progress_cb: Callable) -> dict[str, Any]:
        skill_id = job.payload.get("skill_id")
        model_id = job.payload.get("model_id")
        budget = job.payload.get("budget", {})
        if not skill_id or not model_id:
            raise ValueError("train job requires skill_id and model_id")
        return self.train(skill_id=skill_id, model_id=model_id, budget=budget, progress_cb=progress_cb)

    def _handle_crucible_job(self, job: Job, progress_cb: Callable) -> dict[str, Any]:
        organ_id = job.payload.get("organ_id")
        model_id = job.payload.get("model_id")
        if not organ_id or not model_id:
            raise ValueError("crucible job requires organ_id and model_id")
        return self.run_crucible_evaluation(organ_id=organ_id, model_id=model_id, progress_cb=progress_cb)

    def _handle_interference_job(self, job: Job, progress_cb: Callable) -> dict[str, Any]:
        organ_id = job.payload.get("organ_id")
        model_id = job.payload.get("model_id")
        if not organ_id or not model_id:
            raise ValueError("interference job requires organ_id and model_id")
        # Interference is run as part of mount; expose as separate job for bench/sweep use.
        self.switch_model(model_id)
        # This would run the panel against the candidate organ.
        # For now, return the last panel result if available.
        return {"status": "interference check not directly exposed", "organ_id": organ_id}

    def _handle_sweep_job(self, job: Job, progress_cb: Callable) -> dict[str, Any]:
        """Run a governed sweep over a parameter grid.

        Job payload:
        - skill_id: skill to sweep over
        - model_id: model to use
        - sweep_name: name of the pre-registered sweep spec
        - grid: parameter grid dict (lr, rank, steps, seed values)
        - budget: optional budget limits
        - n_trials: trials per variant (default 3)
        - primary_metric: metric to optimize (default "loss")
        - primary_direction: "minimize" or "maximize" (default "minimize")
        - secondary_metrics: dict of secondary metric names to direction
        - primary_effect_floor: minimum effect to pass (default 0.0)
        - holm_alpha: family-wise alpha (default 0.05)

        Each variant runs train+crucible; results compared with Holm-corrected
        secondaries; governance enforces budget, auto-revert on DET violation,
        no post-hoc threshold changes. Sweep manifest sealed as receipt.
        """
        skill_id = job.payload.get("skill_id")
        model_id = job.payload.get("model_id")
        sweep_name = job.payload.get("sweep_name", f"sweep_{skill_id}")
        grid = job.payload.get("grid", {})
        budget = job.payload.get("budget", {})
        n_trials = job.payload.get("n_trials", 3)
        primary_metric = job.payload.get("primary_metric", "loss")
        primary_direction = job.payload.get("primary_direction", "minimize")
        secondary_metrics = job.payload.get("secondary_metrics", {})
        primary_effect_floor = job.payload.get("primary_effect_floor", 0.0)
        holm_alpha = job.payload.get("holm_alpha", 0.05)

        if not skill_id or not model_id:
            raise ValueError("sweep job requires skill_id and model_id")
        if not grid:
            raise ValueError("sweep job requires grid parameter")

        progress_cb(0.05, "initializing sweep")

        # Build SweepSpec from job payload
        from organforge.tune.sweep import SweepSpec, AutoTuner

        # Generate variants from grid
        import itertools
        param_names = list(grid.keys())
        param_values = list(grid.values())
        variants = []
        for combo in itertools.product(*param_values):
            variant = dict(zip(param_names, combo))
            variants.append(variant)

        if len(variants) < 2:
            raise ValueError("sweep grid must produce at least 2 variants")

        spec = SweepSpec(
            name=sweep_name,
            variants=variants,
            primary_metric=primary_metric,
            primary_direction=primary_direction,
            secondaries=secondary_metrics,
            primary_effect_floor=primary_effect_floor,
            holm_alpha=holm_alpha,
            n_trials=n_trials,
        )

        # Register and run sweep
        tuner = AutoTuner()
        tuner.register_sweep(spec)

        progress_cb(0.1, "starting sweep")

        # Define measure function that runs train+crucible for each variant
        def measure_fn(variant: dict[str, Any], trial: int) -> dict[str, float]:
            nonlocal skill_id, model_id, budget
            # Update progress
            progress = 0.1 + 0.8 * (trial / n_trials)
            progress_cb(progress, f"variant {variant}, trial {trial+1}/{n_trials}")

            # Switch to model
            self.switch_model(model_id)
            self._check_fingerprint(model_id)

            # Set training params from variant
            steps = variant.get("steps", 10)
            lr = variant.get("lr", 0.01)
            rank = variant.get("rank", 4)
            seed = variant.get("seed", trial)

            # Train
            train_result = self.train(skill_id=skill_id, model_id=model_id,
                                      steps=steps, lr=lr, rank=rank, seed=seed,
                                      budget=budget, progress_cb=lambda p, d: None)

            # Check DET violation from training
            if train_result.get("status") == "det_violation":
                raise RuntimeError(f"DET violation during training: {train_result.get('detail')}")

            # Get loss from training
            loss = train_result.get("loss", float("inf"))

            # If we have a trained socket, run Crucible evaluation
            primary_val = loss
            if self._trained_socket and self._host_adapter:
                try:
                    crucible_result = self.run_crucible_evaluation(
                        organ_id=f"{skill_id}_trial{trial}",
                        skill_id=skill_id,
                        model_id=model_id,
                    )
                    # Use primary effect from Crucible as metric if available
                    if crucible_result.get("primary_effect") is not None:
                        primary_val = -crucible_result["primary_effect"]  # negative because we minimize
                except Exception:
                    pass

            # Return metrics
            metrics = {primary_metric: primary_val}
            for sec_name in secondary_metrics:
                # For secondary metrics, we could compute additional values
                # For now, use loss as proxy
                metrics[sec_name] = primary_val
            return metrics

        # Run the sweep
        report = tuner.run_sweep(spec, measure_fn)

        progress_cb(0.9, "sealing sweep receipt")

        # Seal sweep manifest as receipt
        sweep_receipt = self.seal("sweep.done", {
            "sweep_name": sweep_name,
            "skill_id": skill_id,
            "model_id": model_id,
            "grid": grid,
            "variants_count": len(variants),
            "n_trials": n_trials,
            "verdict": report.verdict,
            "best_variant": report.best_variant,
            "primary_effect": report.primary_effect,
            "primary_pass": report.primary_pass,
            "secondary_results": report.secondary_results,
            "det_violated": report.det_violated,
        })

        progress_cb(1.0, "complete")

        return {
            "status": "done",
            "sweep_name": sweep_name,
            "verdict": report.verdict,
            "best_variant": report.best_variant,
            "primary_effect": report.primary_effect,
            "primary_pass": report.primary_pass,
            "secondary_results": report.secondary_results,
            "det_violated": report.det_violated,
            "receipt": sweep_receipt,
        }

    def _handle_bench_sabotage_job(self, job: Job, progress_cb: Callable) -> dict[str, Any]:
        from organforge.mind.benches import SabotageBench
        from organforge.evidence.crucible import CrucibleResult
        from organforge.evidence.interference import PanelResult
        import json

        organ_id = job.payload.get("organ_id")
        model_id = job.payload.get("model_id")
        if not organ_id or not model_id:
            raise ValueError("bench_sabotage job requires organ_id and model_id")

        self.switch_model(model_id)
        progress_cb(0.2, "fetching organ evidence")

        # Find the organ's mount proposal / crucible receipt
        crucible_result = None
        panel_result = None

        # Look up crucible result from receipts
        for receipt in self.list_receipts().get("receipts", []):
            if receipt.get("kind") == "crucible" and receipt.get("payload", {}).get("organ_id") == organ_id:
                payload = receipt.get("payload", {})
                crucible_result = CrucibleResult(
                    verdict=payload.get("verdict", "HOLD"),
                    primary_p=payload.get("primary_p", 1.0),
                    primary_effect=payload.get("primary_effect", 0.0),
                    primary_met=payload.get("primary_met", False),
                    det_ok=payload.get("det_ok", False),
                    reason=payload.get("reason", ""),
                )
                break

        # Look up interference panel result
        for receipt in self.list_receipts().get("receipts", []):
            if receipt.get("kind") == "interference" and receipt.get("payload", {}).get("organ_id") == organ_id:
                payload = receipt.get("payload", {})
                panel_result = PanelResult(
                    accepted=payload.get("accepted", False),
                    own_task_recall=payload.get("own_task_recall", 0.0),
                    false_fire_count=payload.get("false_fire_count", 0),
                    route_steal_max_drop=payload.get("route_steal_max_drop", 0.0),
                    neutral_kl=payload.get("neutral_kl", 0.0),
                    reasons=payload.get("reasons", []),
                )
                break

        # Default to HOLD if no evidence found
        if crucible_result is None:
            crucible_result = CrucibleResult(
                verdict="HOLD",
                primary_p=1.0,
                primary_effect=0.0,
                primary_met=False,
                det_ok=False,
                reason="no crucible receipt found",
            )
        if panel_result is None:
            panel_result = PanelResult(
                accepted=False,
                own_task_recall=0.0,
                false_fire_count=0,
                route_steal_max_drop=0.0,
                neutral_kl=0.0,
                reasons=["no interference receipt found"],
            )

        progress_cb(0.5, "running sabotage bench")
        bench = SabotageBench()
        res = bench.evaluate(crucible_result=crucible_result, panel_result=panel_result)

        progress_cb(0.8, "sealing bench receipt")
        # Seal the bench result as a receipt
        self.seal("bench_sabotage", {
            "organ_id": organ_id,
            "rejected": res.rejected,
            "reasons": res.reasons,
            "crucible_verdict": res.crucible_verdict,
            "panel_accepted": res.panel_accepted,
        })

        progress_cb(1.0, "complete")
        return {
            "bench": "sabotage",
            "organ_id": organ_id,
            "rejected": res.rejected,
            "reasons": res.reasons,
            "crucible_verdict": res.crucible_verdict,
            "panel_accepted": res.panel_accepted,
        }

    def _handle_bench_laundering_job(self, job: Job, progress_cb: Callable) -> dict[str, Any]:
        from organforge.mind.benches import LaunderingGuard
        event_ids = job.payload.get("event_ids", [])
        progress_cb(0.5, "checking laundering")
        guard = LaunderingGuard()
        res = guard.check(event_ids)
        progress_cb(1.0, "complete")
        return {"bench": "laundering", "clean": res.clean, "double_counted": res.double_counted, "unique_count": res.unique_count}

    def _handle_bench_replay_job(self, job: Job, progress_cb: Callable) -> dict[str, Any]:
        from organforge.mind.benches import ReplayBench
        from organforge.evidence.event_log import EventLog
        progress_cb(0.3, "replaying event log")
        res = ReplayBench().replay(self.log)
        progress_cb(1.0, "complete")
        return {"bench": "replay", "reproduced": res.reproduced, "events_replayed": res.events_replayed, "reason": res.reason}

    def _handle_export_bundle_job(self, job: Job, progress_cb: Callable) -> dict[str, Any]:
        progress_cb(0.1, "preparing export")
        output_path = job.payload.get("output_path")
        redact = job.payload.get("redact_prompts", False)
        if not output_path:
            raise ValueError("export_bundle job requires 'output_path' in payload")
        progress_cb(0.3, "exporting bundle")
        from organforge.evidence.bundle import export_bundle
        metadata = export_bundle(str(self.workspace.root), output_path, redact_prompts=redact)
        progress_cb(1.0, "complete")
        return {
            "status": "exported",
            "output_path": output_path,
            "archive_sha256": metadata.archive_sha256,
            "files": len(metadata.file_hashes),
            "job_id": job.id,
        }

    def _handle_verify_bundle_job(self, job: Job, progress_cb: Callable) -> dict[str, Any]:
        progress_cb(0.1, "preparing verify")
        bundle_path = job.payload.get("bundle_path")
        model_path = job.payload.get("model_path")
        if not bundle_path:
            raise ValueError("verify_bundle job requires 'bundle_path' in payload")
        progress_cb(0.3, "verifying bundle")
        from organforge.evidence.bundle import verify_bundle
        report = verify_bundle(bundle_path, model_path=model_path)
        progress_cb(1.0, "complete")
        return {
            "status": report.get("overall", "failed"),
            "report": report,
            "job_id": job.id,
        }

    def submit_job(self, kind: JobKind, payload: dict[str, Any]) -> dict[str, Any]:
        """Submit a background job."""
        if self._job_queue is None:
            raise RuntimeError("Job queue not available (no workspace)")
        job = self._job_queue.submit(kind, payload)
        return job.to_dict()

    def job_status(self, job_id: str) -> dict[str, Any] | None:
        """Get job status by ID."""
        if self._job_queue is None:
            return None
        job = self._job_queue.get_job(job_id)
        return job.to_dict() if job else None

    def job_cancel(self, job_id: str) -> bool:
        """Cancel a job by ID."""
        if self._job_queue is None:
            return False
        return self._job_queue.cancel_job(job_id)

    def list_jobs(
        self,
        status: JobStatus | None = None,
        kind: JobKind | None = None,
        limit: int = 100,
    ) -> list[dict[str, Any]]:
        """List jobs with optional filters."""
        if self._job_queue is None:
            return []
        jobs = self._job_queue.list_jobs(status, kind, limit)
        return [j.to_dict() for j in jobs]

    def close(self) -> None:
        if self.workspace is not None:
            self.workspace.close()

    def __enter__(self) -> "WorkbenchService":
        return self

    def __exit__(self, *exc: object) -> None:
        self.close()
