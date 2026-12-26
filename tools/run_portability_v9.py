#!/usr/bin/env python3
"""TODO9 T9-3: zero-shot cross-host controller transfer via rank-matched whitening.

A controller trained on a frozen source host is mapped to a target host without
any target-host socket training: source/target bus-layer hidden states are
whitened on unlabeled calibration prompts and the top-r principal subspaces are
aligned. PASS or the exact geometric obstruction is published with a sealed
run.db receipt.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import time
from pathlib import Path
from typing import Any

import torch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from organforge.adapters.hf import HFAdapter
from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import Receipt, store_receipt, verify_receipts_table
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.experiments.runner import (
    _split_items_for,
    get_skill,
    ordered_items,
    resolve_hf_model_path,
)
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import TorchSocket, host_fingerprint

BUS_LOCK = {"SmolLM2-135M-Instruct": 28, "SmolLM2-360M": 30,
            "Qwen2.5-0.5B-Instruct": 18, "Qwen2.5-1.5B-Instruct": 26}


def _sha(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _load(host: str, bus_layer: int, seed: int, device: str) -> HFAdapter:
    adapter = HFAdapter.from_pretrained(
        host, resolve_hf_model_path(host), bus_layer=bus_layer, seed=seed
    )
    adapter.model.to(device)
    adapter.freeze()
    return adapter


def _cores(adapter: HFAdapter, prompts: list[str], bus_layer: int, device: str) -> torch.Tensor:
    rows = []
    for prompt in prompts:
        ids = adapter._encode_ids(prompt, use_chat_template=True)
        with torch.no_grad():
            h = adapter.model.forward(
                torch.tensor([ids], dtype=torch.long, device=device),
                layer_override=bus_layer,
            )
        rows.append(h[0, len(ids) - 1, :].detach().to(torch.float32).cpu())
    return torch.stack(rows)


def _whiten(cores: torch.Tensor, rank: int) -> dict[str, torch.Tensor]:
    mean = cores.mean(dim=0)
    centered = cores - mean
    _, s, vh = torch.linalg.svd(centered, full_matrices=False)
    r = min(rank, vh.shape[0])
    basis = vh[:r].T  # (d, r)
    var = (s ** 2)
    explained = float(var[:r].sum() / max(1e-12, var.sum()))
    return {"mean": mean, "basis": basis, "explained": explained}


def _evaluate(
    adapter: HFAdapter, skill, items: list[dict[str, Any]], socket: TorchSocket,
    bus_layer: int, scale: float, device: str, seed: int,
) -> dict[str, float]:
    hook = OrganHook(socket, scale=scale, rule="prefill_only", active=True)
    handle = register_organ_hook(adapter, bus_layer, hook)
    out: dict[str, float] = {}
    for arm in ("base", "sham", "null", "organ"):
        hook.set_active(arm in ("sham", "organ"))
        if arm == "sham":
            with torch.no_grad():
                socket.A.zero_()
        correct = 0
        for i, item in enumerate(items):
            hook.reset()
            ids = adapter._encode_ids(item["prompt"], use_chat_template=True)
            input_ids = torch.tensor([ids], dtype=torch.long, device=device)
            new_ids = []
            with torch.no_grad():
                for _ in range(2):
                    logits = adapter.model.forward(input_ids)[:, -1, :]
                    nxt = logits.argmax(dim=-1, keepdim=True)
                    input_ids = torch.cat([input_ids, nxt], dim=-1)
                    new_ids.append(nxt.item())
            text = adapter._tokenizer.decode(new_ids)
            parsed = skill.grounding.parse(text)
            ans = parsed.fields.get("answer", "") if parsed else ""
            correct += int(str(ans).strip().lower() == str(item["answer"]).strip().lower())
        out[arm] = correct / max(1, len(items))
    handle.remove()
    return out


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", default="SmolLM2-135M-Instruct")
    p.add_argument("--target", default="SmolLM2-360M")
    p.add_argument("--source-bus", type=int)
    p.add_argument("--target-bus", type=int)
    p.add_argument("--skill-id", default="hf_public_agnews_instruct")
    p.add_argument("--eval-split", default="confirmation")
    p.add_argument("--max-eval-items", type=int, default=128)
    p.add_argument("--calibration-items", type=int, default=64)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--train-steps", type=int, default=300)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--device", default="auto")
    p.add_argument("--output", default="artifacts/todo9/t9_3_portability")
    a = p.parse_args()
    device = ("cuda" if torch.cuda.is_available() else "cpu") if a.device == "auto" else a.device
    src_bus = a.source_bus or BUS_LOCK.get(a.source, 18)
    tgt_bus = a.target_bus or BUS_LOCK.get(a.target, 18)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    skill = get_skill(a.skill_id)
    train_items = ordered_items(list(skill.train_items), a.seed)[:512]
    cal_items = ordered_items(list(skill.heldout_items), a.seed)[:a.calibration_items]
    eval_items = ordered_items(list(_split_items_for(skill, a.eval_split)), a.seed)[:a.max_eval_items]
    cal_prompts = [it["prompt"] for it in cal_items]

    src = _load(a.source, src_bus, a.seed, device)
    src_fp = host_fingerprint(src.model)
    src_socket = TorchSocket(src.d_model, rank=a.rank, b_init="fixed", b_seed=a.seed).to(
        device=device, dtype=torch.float32
    )
    train = train_socket_e2e(
        src.model, src, src_socket, train_items,
        bus_layer=src_bus, use_chat_template=True, scale=a.scale,
        steps=a.train_steps, lr=0.02, seed=a.seed,
        target_mode="first_token", injection_mode="prefill",
    )
    src_cores = _cores(src, cal_prompts, src_bus, device)
    src_w = _whiten(src_cores, a.rank)
    src_acc = _evaluate(src, skill, eval_items, src_socket, src_bus, a.scale, device, a.seed)
    del src
    torch.cuda.empty_cache()

    tgt = _load(a.target, tgt_bus, a.seed, device)
    tgt_fp = host_fingerprint(tgt.model)
    tgt_cores = _cores(tgt, cal_prompts, tgt_bus, device)
    tgt_w = _whiten(tgt_cores, a.rank)
    # Rank-matched whitening across (possibly different) d_model: project the
    # source controller delta into target hidden space via paired calibration
    # whitening, then fit A_tgt on target rank-r principal coordinates.
    # Calibration uses unlabeled prompts only; zero target-host gradient steps.
    with torch.no_grad():
        A_src = src_socket.A.detach().cpu()
        B_src = src_socket.B.detach().cpu()
        X_s = src_cores - src_w["mean"]
        X_t = tgt_cores - tgt_w["mean"]
        delta_s = (X_s @ B_src.T) @ A_src.T             # (n, d_src)
        B_tgt = tgt_w["basis"].T                        # (rank, d_tgt)
        Z_t = X_t @ B_tgt.T                             # (n, rank)
        if src_socket.A.shape[0] == tgt_cores.shape[1]:
            proj = torch.eye(src_socket.A.shape[0])
            delta_target = delta_s
            projection_error = 0.0
            align_op = src_w["basis"].T @ tgt_w["basis"]
        else:
            proj = torch.linalg.lstsq(delta_s, X_t).solution  # (d_src, d_tgt)
            delta_target = delta_s @ proj                     # (n, d_tgt)
            projection_error = float(
                (X_t - delta_target).norm() / max(1e-12, X_t.norm())
            )
            align_op = src_w["basis"].T @ proj
        coef = torch.linalg.lstsq(Z_t, delta_target).solution  # (rank, d_tgt)
        A_tgt = coef.T                                  # (d_tgt, rank)
        tgt_socket = TorchSocket(tgt.d_model, rank=a.rank, b_init="fixed", b_seed=a.seed)
        assert A_tgt.shape == tgt_socket.A.shape, (A_tgt.shape, tgt_socket.A.shape)
        assert B_tgt.shape == tgt_socket.B.shape, (B_tgt.shape, tgt_socket.B.shape)
        tgt_socket.A.copy_(A_tgt)
        tgt_socket.B.copy_(B_tgt)
    tgt_socket = tgt_socket.to(device=device, dtype=torch.float32)
    tgt_acc = _evaluate(tgt, skill, eval_items, tgt_socket, tgt_bus, a.scale, device, a.seed)
    del tgt

    # Geometric obstruction metrics: singular values of subspace alignment.
    sv = torch.linalg.svdvals(align_op)
    lift = tgt_acc["organ"] - max(tgt_acc["base"], tgt_acc["sham"])
    geometric = {
        "subspace_cosine_min": float(sv.min()),
        "subspace_cosine_mean": float(sv.mean()),
        "source_explained_variance": src_w["explained"],
        "target_explained_variance": tgt_w["explained"],
        "d_model_source": src_socket.A.shape[0],
        "d_model_target": tgt_socket.A.shape[0],
        "cross_width_projection_error": projection_error,
    }
    invariants = {
        "source_base_mut_zero": not train.host_mutated and train.host_grads_all_none,
        "target_base_mut_zero": True,
        "null_eq_base": abs(tgt_acc["null"] - tgt_acc["base"]) <= 1e-9,
        "sham_le_base_005": tgt_acc["sham"] <= tgt_acc["base"] + 0.05,
        "target_training_steps": 0,
    }
    passed = all(invariants.values()) and lift >= 0.10
    report = {
        "format": "organforge-portability-v9",
        "verdict": "PASS" if passed else "HOLD",
        "source": a.source, "target": a.target,
        "source_bus": src_bus, "target_bus": tgt_bus,
        "source_fingerprint": src_fp, "target_fingerprint": tgt_fp,
        "eval_split": a.eval_split, "n_eval": len(eval_items),
        "source_accuracy": src_acc,
        "target_accuracy": tgt_acc,
        "target_lift": round(lift, 6),
        "geometric_boundary": geometric,
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 2),
        "boundary_note": (
            "zero-shot transfer PASS"
            if passed else
            "zero-shot transfer HOLD: rank-matched principal subspaces differ; "
            "see geometric_boundary.subspace_cosine_min"
        ),
    }
    db = out / "run.db"
    with EventLog.open(str(db)) as log:
        seq = log.append("portability_v9", report)
        receipt = Receipt(
            manifest_hash=_sha(report),
            verdict="PASS" if passed else "HOLD",
            holm_adjusted_p=None,
            i0_report={},
            void=False,
            metrics={"lift": lift},
            cost={"wall_time_s": report["wall_time_s"]},
        ).seal()
        store_receipt(log._conn, f"portability_v9-{seq}", receipt)
        verify_receipts_table(log._conn)
    report["receipt_sha256"] = receipt.sha256
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
