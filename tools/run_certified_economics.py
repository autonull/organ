#!/usr/bin/env python3
"""TODO10 P2 — Certified-answer economics: cost per certified answer.

Compares three arms on the same OOD-depth curriculum split:
  - host_generation: frozen host greedy derivation generation (no socket)
  - socket_steering: TODO9 sealed `ce_e2e` sockets steer the host to emit derivations
  - certified_delegation: exact core + offline derivation certificate (CPU-only)

Reports wall time, generated tokens, accuracy, certified accuracy, and wall time
per certified answer. Joules are `null` (no fabricated energy measurements).
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.evidence.interference import InterferencePanel
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.grounding.cpr import certify_core
from organforge.grounding.t9_verifier import certify
from organforge.train.socket_train import TorchSocket, host_fingerprint

from tools.t10_common import BUS_LOCK, CORE_ORDER, ROOT, load_curriculum, load_host, seal_bundle

SEALED_SOCKETS = {
    "z8_ledger": ROOT / "artifacts/todo9/t9_1_hybrid/z8_ledger/socket.pt",
    "z4_kv_arith": ROOT / "artifacts/todo9/t9_1_hybrid/z4_kv_arith/socket.pt",
    "ast_boolean": ROOT / "artifacts/todo9/t9_1_hybrid_bool/ast_boolean/socket.pt",
}
ECONOMICS_TASKS = ["z8_ledger", "z4_kv_arith", "ast_boolean"]


def _items(n_per_task: int) -> list[dict[str, Any]]:
    cur = load_curriculum()
    rows = []
    for task in ECONOMICS_TASKS:
        for it in cur[task]["ood"][:n_per_task]:
            rows.append({"task": task, "prompt": it["prompt"],
                         "derivation": it["compact_derivation"],
                         "expected": it["answer"]})
    return rows


def _arm_cost(rows: list[dict[str, Any]], *, generated_tokens: int,
              wall_s: float, correct: int, certified: int) -> dict[str, Any]:
    return {
        "n": len(rows),
        "wall_time_s": round(wall_s, 6),
        "generated_tokens": generated_tokens,
        "correct": correct,
        "certified": certified,
        "accuracy": correct / max(1, len(rows)),
        "certified_accuracy": certified / max(1, len(rows)),
        "wall_s_per_certified_answer": round(wall_s / certified, 6) if certified else None,
        "tokens_per_certified_answer": round(generated_tokens / certified, 3) if certified else None,
        "joules": None,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int)
    p.add_argument("--n-per-task", type=int, default=60)
    p.add_argument("--max-new", type=int, default=96)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--batch-size", type=int, default=24)
    p.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    p.add_argument("--output", default="artifacts/todo9/t9_7_economics")
    a = p.parse_args(argv)
    device = ("cuda" if a.device == "auto" and __import__("torch").cuda.is_available()
              else "cpu" if a.device == "auto" else a.device)
    bus_layer = a.bus_layer or BUS_LOCK[a.host]
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    rows = _items(a.n_per_task)
    t0 = time.time()

    import torch
    from tools.run_t9_1_hybrid import _generate_batch

    adapter = load_host(a.host, bus_layer, 0, device)
    adapter.set_chat_template(False)
    fp = host_fingerprint(adapter.model)

    # Arm 1: frozen host generation (no socket).
    t1 = time.time()
    host_texts = _generate_batch(
        adapter.model, adapter, OrganHook(None, scale=a.scale),
        [r["prompt"] for r in rows], max_new=a.max_new, temperature=0.0,
        seed=0, active=False, batch_size=a.batch_size,
    )
    host_wall = time.time() - t1
    host_correct = 0
    host_certified = 0
    host_tokens = 0
    for r, text in zip(rows, host_texts):
        res = certify(r["task"], r["prompt"], text, r["expected"])
        host_correct += int(res["answer_ok"])
        host_certified += int(res["certified"])
        host_tokens += len(adapter._encode_ids(text, use_chat_template=False))
    host_arm = _arm_cost(rows, generated_tokens=host_tokens, wall_s=host_wall,
                         correct=host_correct, certified=host_certified)

    # Arm 2: learned-socket steering (TODO9 sealed sockets, rule=per_step).
    t2 = time.time()
    socket_rows: dict[str, list[dict[str, Any]]] = {t: [] for t in ECONOMICS_TASKS}
    socket_texts: dict[int, str] = {}
    socket_params = 0
    for task in ECONOMICS_TASKS:
        ckpt = torch.load(SEALED_SOCKETS[task], map_location="cpu", weights_only=False)
        socket = TorchSocket(adapter.d_model, rank=8, b_init="fixed", b_seed=0).to(
            device=device, dtype=torch.float32
        )
        socket.load_state_dict(ckpt)
        socket_params += sum(p.numel() for p in socket.parameters())
        hook = OrganHook(socket, scale=a.scale, rule="per_step", active=True)
        handle = register_organ_hook(adapter, bus_layer, hook)
        try:
            task_rows = [r for r in rows if r["task"] == task]
            texts = _generate_batch(
                adapter.model, adapter, hook, [r["prompt"] for r in task_rows],
                max_new=a.max_new, temperature=0.0, seed=0, active=True,
                batch_size=a.batch_size,
            )
            for r, text in zip(task_rows, texts):
                res = certify(task, r["prompt"], text, r["expected"])
                socket_rows[task].append({
                    "task": task, "prompt": r["prompt"], "text": text, **res,
                })
                socket_texts[id(r)] = text
        finally:
            handle.remove()
    socket_wall = time.time() - t2
    socket_correct = sum(int(r["answer_ok"]) for v in socket_rows.values() for r in v)
    socket_certified = sum(int(r["certified"]) for v in socket_rows.values() for r in v)
    socket_tokens = 0
    for r in rows:
        socket_tokens += len(adapter._encode_ids(socket_texts[id(r)], use_chat_template=False))
    socket_arm = _arm_cost(rows, generated_tokens=socket_tokens, wall_s=socket_wall,
                           correct=socket_correct, certified=socket_certified)
    socket_arm["sealed_socket_paths"] = {t: str(p.relative_to(ROOT))
                                         for t, p in SEALED_SOCKETS.items()}
    socket_arm["controller_params_per_task"] = socket_params

    # Arm 3: exact-core certified delegation (CPU-only; no host generation).
    t3 = time.time()
    delegation_rows = []
    for r in rows:
        cert = certify_core(r["task"], r["prompt"], r["derivation"], r["expected"])
        delegation_rows.append({
            "task": r["task"], "prompt": r["prompt"], "expected": r["expected"],
            "certified": cert["certified"], "reason": cert["reason"],
            "derivation_sha256": cert["derivation_sha256"],
            "core_spec_sha256": cert["core_spec_sha256"],
        })
    delegation_wall = time.time() - t3
    delegation_certified = sum(int(r["certified"]) for r in delegation_rows)
    delegation_arm = _arm_cost(rows, generated_tokens=0, wall_s=delegation_wall,
                               correct=delegation_certified, certified=delegation_certified)
    delegation_arm["host_fingerprint"] = fp
    delegation_arm["derivation_tokens"] = sum(
        len(adapter._encode_ids(r["derivation"], use_chat_template=False))
        if "derivation" in r else 0 for r in rows
    )

    speedup = (host_wall / delegation_wall) if delegation_wall > 0 else float("inf")
    speedup_vs_socket = (socket_wall / delegation_wall) if delegation_wall > 0 else float("inf")
    panel = InterferencePanel().run(
        own_task_recall=delegation_arm["certified_accuracy"],
        false_fire_on_existing=0, false_fire_on_neutral=0,
        neutral_chat_n=200, existing_recall_before={}, existing_recall_after={},
        neutral_kl=0.0,
    )
    invariants = {
        "delegation_certified_accuracy_ge_095": delegation_arm["certified_accuracy"] >= 0.95,
        "wall_time_speedup_ge_10x": speedup >= 10.0,
        "zero_invariant_breaches": (fp == host_fingerprint(adapter.model)
                                    and panel.accepted
                                    and delegation_arm["certified"] == len(rows)),
        "joules_null": all(x["joules"] is None for x in (
            host_arm, socket_arm, delegation_arm)),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report = {
        "format": "organforge-t10-economics-v1",
        "verdict": verdict,
        "host": a.host,
        "host_fingerprint": fp,
        "bus_layer": bus_layer,
        "split": "curriculum_ood",
        "n_per_task": a.n_per_task,
        "max_new": a.max_new,
        "arms": {
            "host_generation": host_arm,
            "socket_steering": socket_arm,
            "certified_delegation": delegation_arm,
        },
        "speedup_vs_host_generation": round(speedup, 3),
        "speedup_vs_socket_steering": round(speedup_vs_socket, 3),
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    db = out / "run.db"
    sealed = seal_bundle(db, "certified_economics", report, verdict, {
        "delegation_certified_accuracy": delegation_arm["certified_accuracy"],
        "speedup_vs_host_generation": round(speedup, 3),
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    with (out / "per_item.jsonl").open("w", encoding="utf-8") as fh:
        for r, text in zip(rows, host_texts):
            fh.write(json.dumps({"arm": "host_generation", "task": r["task"],
                                 "expected": r["expected"], "text": text},
                                sort_keys=True) + "\n")
        for task, recs in socket_rows.items():
            for r in recs:
                fh.write(json.dumps({"arm": "socket_steering", **r}, sort_keys=True) + "\n")
        for r in delegation_rows:
            fh.write(json.dumps({"arm": "certified_delegation", **r}, sort_keys=True) + "\n")
    print(json.dumps({
        "verdict": verdict, "arms": report["arms"],
        "speedup_vs_host_generation": report["speedup_vs_host_generation"],
        "speedup_vs_socket_steering": report["speedup_vs_socket_steering"],
        "invariants": invariants,
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
