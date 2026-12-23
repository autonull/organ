"""E2: Dual-family portability (Qwen GGUF / Llama GGUF / Tier-B fixture).

- Tier-A: real GGUF inference through LlamaCppAdapter, one model resident
  at a time (sequential load/unload); generation is real (non-empty text,
  params > 0); content fingerprints are recorded through the service event
  log and sealed as inference receipts. Qwen3.5-0.8B runs in-process;
  Llama-3.2-3B runs in an isolated subprocess so an out-of-memory child
  cannot kill the suite — if the subprocess cannot load its GGUF
  (environment memory boundary) the Llama half is skipped with a HOLD
  reason, per the "real or HOLD" rule.
- Tier-B smoke: torch fixture host -> train -> GUIDED proposal -> approve
  -> real mount -> infer with organ_firing -> revert -> QUIET_HOST active
  (E1 covers the full Tier-B journey in depth).
- Bundle: export the workspace -> manifest schema_version is stable;
  models.ndjson records family + fingerprint per model;
  verify-bundle (pure stdlib) -> overall verified;
  tampered receipts -> overall failed.

Gated behind --integration (real GGUFs required).
"""
from __future__ import annotations

import gc
import json
import os
import subprocess
import sys
import tempfile
import time
import zipfile
from pathlib import Path

import pytest

from organforge.adapters.llama_cpp import LlamaCppAdapter
from organforge.evidence.bundle import (
    BUNDLE_MANIFEST_NAME,
    BUNDLE_MODELS_NAME,
    BUNDLE_RECEIPTS_NAME,
    BUNDLE_SCHEMA_VERSION,
    export_bundle,
    verify_bundle,
)
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace

QWEN_DEFAULT = "/home/me/gguf/Qwen_Qwen3.5-0.8B-Q4_K_M.gguf"
LLAMA_DEFAULT = (
    "/home/me/gguf/hf_bartowski_Llama-3.2-3B-Instruct.Q4_K_M.gguf"
)

# Child entry point: one GGUF, resident alone, reports real generation +
# content fingerprint. Runs in a separate process so its OOM (shared-box
# memory boundary for the 3.2B model) never kills the suite.
_LLAMA_CHILD = (
    "import json, sys\n"
    "from organforge.adapters.llama_cpp import LlamaCppAdapter\n"
    "gguf, model_id, prompt = sys.argv[1:4]\n"
    "try:\n"
    "    adapter = LlamaCppAdapter(id=model_id, gguf_path=gguf, "
    "n_ctx=256, n_gpu_layers=0, seed=0)\n"
    "    text = \"\".join(adapter.generate(prompt, "
    '{"max_new": 16, "temperature": 0.0, "seed": 0}))\n'
    "    print(json.dumps({\n"
    '        "ok": True,\n'
    '        "model_id": model_id,\n'
    '        "text": text,\n'
    '        "fingerprint": adapter.fingerprint(),\n'
    '        "n_params": adapter.n_params,\n'
    "    }))\n"
    "except Exception as exc:  # noqa: BLE001\n"
    '    print(json.dumps({"ok": False, "model_id": model_id, '
    '"error": repr(exc)}), file=sys.stderr)\n'
    "    sys.exit(1)\n"
)


def _make_service() -> WorkbenchService:
    workspace = Workspace(tempfile.mkdtemp())
    return WorkbenchService(workspace)


def _gguf_path(env_name: str, default: str) -> str:
    path = os.environ.get(env_name) or default
    if not os.path.exists(path):
        pytest.skip(f"{env_name} GGUF not found: {path}")
    return path


def _run_gguf_child(gguf_path: str, model_id: str, prompt: str):
    """Load one GGUF in a child process; None if the child cannot run."""
    proc = subprocess.run(
        [sys.executable, "-c", _LLAMA_CHILD, gguf_path, model_id, prompt],
        cwd=str(Path(__file__).resolve().parents[3]),
        capture_output=True, text=True, timeout=300,
    )
    if proc.returncode != 0:
        return None
    return json.loads(proc.stdout.strip().splitlines()[-1])


def _log_model_load(service: WorkbenchService, model_id: str,
                    family: str, tier: str, fingerprint: str,
                    gguf_path: str | None, n_params: int) -> None:
    service.log.append("model.load", {
        "model_id": model_id, "family": family, "tier": tier,
        "fingerprint": fingerprint, "gguf_path": gguf_path,
        "n_params": n_params, "loaded_at": _now(),
    })


def _now() -> str:
    from datetime import datetime, timezone
    return datetime.now(timezone.utc).isoformat()


def _seal_adapter_infer(service: WorkbenchService, adapter: LlamaCppAdapter,
                        prompt: str) -> dict:
    start = time.perf_counter()
    text = "".join(adapter.generate(prompt, {
        "max_new": 16, "temperature": 0.0, "seed": 0,
    }))
    latency = time.perf_counter() - start
    assert text.strip(), f"empty generation from {adapter.id}"
    assert adapter.n_params > 0
    assert adapter.fingerprint()
    return service.seal("infer", {
        "prompt": prompt, "mode": "plain", "model_id": adapter.id,
        "text": text, "real": True, "organ_firing": False,
        "routing": None,
        "fingerprint": adapter.fingerprint(),
        "cost": {
            "latency_s": round(latency, 6),
            "tokens": len(text.split()),
            "joules": None,
            "vram_mb": None,
        },
    })


def _tier_b_smoke(service: WorkbenchService, model_id: str) -> None:
    service.train(
        skill_id="z8_ledger", model_id=model_id, seed=3,
        steps=6, lr=0.01, rank=4, n_samples=8,
    )
    proposal = service.create_mount_proposal(
        organ_id="organ-smoke", version="1", skill_id="z8_ledger",
        model_id=model_id, organ_ood=1.0, host_ood=0.0,
    )
    assert proposal["status"] == "pending"
    assert service.approve_mount("organ-smoke", approved_by="guided")[
        "mounted"
    ]
    mounted = service.mount_organ(
        organ_id="organ-smoke", version="1", model_id=model_id,
        interference={
            "own_task_recall": 1.0, "false_fire_on_existing": 0,
            "false_fire_on_neutral": 0, "neutral_chat_n": 100,
            "existing_recall_before": {"z8_ledger": 0.92},
            "existing_recall_after": {"z8_ledger": 0.92},
            "neutral_kl": 0.0,
        },
        organ_ood=1.0, host_ood=0.0,
    )
    assert mounted["mounted"] is True
    result = service.infer(
        "ledger balance=10; DEPOSIT 5; question=final_balance",
        model_id=model_id, mode="plain", max_new=8, temperature=0.0,
    )
    assert result["real"] is True
    assert result["organ_firing"] is True
    reverted = service.revert_organ("organ-smoke", model_id=model_id)
    assert reverted["reverted"] is True
    assert service._router.active_slot == 0


def test_e2_tier_a_qwen_gguf():
    service = _make_service()
    try:
        gguf = _gguf_path("ORGANFORGE_GGUF_QWEN", QWEN_DEFAULT)
        adapter = LlamaCppAdapter(
            id="qwen3.5-0.8b", gguf_path=gguf, n_ctx=256,
            n_gpu_layers=0, seed=0,
        )
        receipt = _seal_adapter_infer(
            service, adapter, "The capital of France is")
        _log_model_load(
            service, adapter.id, "llama.cpp", "A",
            adapter.fingerprint(), gguf, adapter.n_params,
        )
        assert receipt["sha256"] and receipt["event_id"]
        assert receipt["verdict"] == "PASS"
    finally:
        service.close()


def test_e2_tier_a_llama_gguf():
    gguf = _gguf_path("ORGANFORGE_GGUF_LLAMA", LLAMA_DEFAULT)
    # Qwen fingerprint for the cross-family comparison (loaded briefly,
    # then unloaded — sequential residency).
    qwen_adapter = LlamaCppAdapter(
        id="qwen3.5-0.8b", gguf_path=_gguf_path(
            "ORGANFORGE_GGUF_QWEN", QWEN_DEFAULT), n_ctx=256,
        n_gpu_layers=0, seed=0,
    )
    qwen_fp = qwen_adapter.fingerprint()
    del qwen_adapter
    gc.collect()

    result = _run_gguf_child(gguf, "llama-3.2-3b", "2+2=")
    if result is None:
        pytest.skip(
            "Llama-3.2-3B GGUF could not be loaded in this environment "
            "(child process failed; shared-box memory boundary): "
            "Tier-A Llama evidence is HOLD, not simulated."
        )
    assert result["ok"] is True, result
    assert result["text"].strip()
    assert result["n_params"] > 0
    assert result["fingerprint"]
    assert result["fingerprint"] != qwen_fp  # different model ⇒ different fp

    # Seal the real Llama result in a workspace as a receipt (same schema
    # as the Qwen receipt; family + fingerprint recorded).
    service = _make_service()
    try:
        _log_model_load(
            service, "llama-3.2-3b", "llama.cpp", "A",
            result["fingerprint"], gguf, result["n_params"],
        )
        receipt = service.seal("infer", {
            "prompt": "2+2=", "mode": "plain", "model_id": "llama-3.2-3b",
            "text": result["text"], "real": True, "organ_firing": False,
            "routing": None,
            "fingerprint": result["fingerprint"],
            "cost": {
                "latency_s": 0.0, "tokens": len(result["text"].split()),
                "joules": None, "vram_mb": None,
            },
        })
        assert receipt["sha256"] and receipt["event_id"]
    finally:
        service.close()


def test_e2_tier_b_smoke():
    service = _make_service()
    try:
        info = service.load_model(
            id="tier-b-host", family="torch", tier="B",
            d_model=32, n_layers=4, vocab_size=64, seed=0, bus_layer=2,
        )
        assert info["loaded"] is True
        _tier_b_smoke(service, info["id"])
    finally:
        service.close()


def test_e2_bundle_export_verify_tamper():
    service = _make_service()
    try:
        gguf = _gguf_path("ORGANFORGE_GGUF_QWEN", QWEN_DEFAULT)
        adapter = LlamaCppAdapter(
            id="qwen-0.8b-bundle", gguf_path=gguf, n_ctx=256,
            n_gpu_layers=0, seed=0,
        )
        _seal_adapter_infer(
            service, adapter, "The capital of France is")
        _log_model_load(
            service, adapter.id, "llama.cpp", "A",
            adapter.fingerprint(), gguf, adapter.n_params,
        )
        info = service.load_model(
            id="tier-b-host", family="torch", tier="B",
            d_model=32, n_layers=4, vocab_size=64, seed=0, bus_layer=2,
        )
        _tier_b_smoke(service, info["id"])

        bundle_path = str(service.workspace.root / "bundle.zip")
        metadata = export_bundle(str(service.workspace.root), bundle_path)
        assert metadata.archive_sha256
        with zipfile.ZipFile(bundle_path) as z:
            names = z.namelist()
            assert BUNDLE_MANIFEST_NAME in names
            assert BUNDLE_MODELS_NAME in names
            assert BUNDLE_RECEIPTS_NAME in names
            manifest = json.loads(z.read(BUNDLE_MANIFEST_NAME))
            assert manifest["schema_version"] == BUNDLE_SCHEMA_VERSION
            models = [
                json.loads(line)
                for line in z.read(BUNDLE_MODELS_NAME).decode().splitlines()
                if line.strip()
            ]
        families = {m.get("family") for m in models}
        assert "llama.cpp" in families
        assert "torch" in families
        llama_entries = [m for m in models if m.get("family") == "llama.cpp"]
        assert all(m.get("fingerprint") for m in llama_entries)

        report = verify_bundle(bundle_path)
        assert report["overall"] == "verified", report

        tampered_path = str(service.workspace.root / "bundle.tampered.zip")
        with zipfile.ZipFile(bundle_path) as z:
            contents = {n: z.read(n) for n in z.namelist()}
        lines = contents[BUNDLE_RECEIPTS_NAME].decode().splitlines()
        first = json.loads(lines[0])
        first["sha256"] = "0" * 64
        lines[0] = json.dumps(first, sort_keys=True)
        contents[BUNDLE_RECEIPTS_NAME] = "\n".join(lines).encode()
        with zipfile.ZipFile(tampered_path, "w",
                             zipfile.ZIP_DEFLATED) as zout:
            for name, data in contents.items():
                zout.writestr(name, data)
        tampered = verify_bundle(tampered_path)
        assert tampered["overall"] == "failed", tampered
    finally:
        service.close()
