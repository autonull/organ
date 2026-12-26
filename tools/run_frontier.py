#!/usr/bin/env python3
"""TODO9 T9-3: unified dev-only frontier grid + scaling-law fit.

Delegates every cell to `tools/run_experiment.py` (no duplicate training/eval
loop), on identical skill/split hashes with b_init=fixed (0.00 pp init spread).
Dev selection only: never tune on confirmation, OOD, or full_test.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]

HOSTS = {
    "SmolLM2-135M-Instruct": {"bus": 28, "params": 134_515_008, "d_model": 576},
    "SmolLM2-360M": {"bus": 30, "params": 335_190_528, "d_model": 960},
    "Qwen2.5-0.5B-Instruct": {"bus": 18, "params": 494_032_768, "d_model": 896},
    "Qwen2.5-1.5B-Instruct": {"bus": 26, "params": 1_536_870_912, "d_model": 1536},
}


def _run_cell(args: dict[str, Any], out: Path) -> dict[str, Any]:
    cmd = [
        sys.executable, str(ROOT / "tools" / "run_experiment.py"),
        "--model-id", args["host"],
        "--bus-layer", str(args["bus_layer"]),
        "--skill-id", args["skill_id"],
        "--trainer", "ce_e2e",
        "--max-train-items", str(args["labels"]),
        "--train-steps", str(args["train_steps"]),
        "--rank", str(args["rank"]),
        "--lr", str(args["lr"]),
        "--inference-delta-scale", str(args["scale"]),
        "--max-new", "2",
        "--b-init", "fixed",
        "--use-chat-template",
        "--parse-completion-only",
        "--conditions", "controls",
        "--purpose", "exploratory",
        "--device", args["device"],
        "--eval-split", "heldout",
        "--max-eval-items", str(args["max_eval_items"]),
        "--seed", str(args["seed"]),
        "--output", str(out),
    ]
    t0 = time.time()
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    wall = round(time.time() - t0, 2)
    summary_path = out / "summary.json"
    if not summary_path.exists():
        return {
            **args, "wall_time_s": wall, "returncode": proc.returncode,
            "error": (proc.stderr or proc.stdout)[-400:],
        }
    s = json.loads(summary_path.read_text(encoding="utf-8"))
    acc = s.get("accuracy", {})
    base = float(acc.get("base", 0.0))
    organ = float(acc.get("organ", 0.0))
    sham = float(acc.get("sham", 0.0))
    null = float(acc.get("null", 0.0))
    return {
        **args,
        "wall_time_s": wall,
        "returncode": proc.returncode,
        "base": base,
        "organ": organ,
        "sham": sham,
        "null": null,
        "lift": round(organ - max(base, sham), 6),
        "organ_pp": round(100.0 * (organ - base), 4),
        "invariants_ok": bool(s.get("invariants_ok")),
        "verdict": s.get("verdict"),
        "receipt_sha256": s.get("receipt_sha256"),
        "socket_params": 2 * args["rank"] * HOSTS[args["host"]]["d_model"],
        "pct_host": round(
            100.0 * 2 * args["rank"] * HOSTS[args["host"]]["d_model"]
            / HOSTS[args["host"]]["params"], 8
        ),
    }


def _fit_scaling(rows: list[dict[str, Any]]) -> dict[str, Any]:
    import numpy as np

    usable = [r for r in rows if "lift" in r and r.get("invariants_ok")]
    if len(usable) < 5:
        return {"fitted": False, "reason": "insufficient_cells"}
    X = np.array([
        [1.0,
         np.log10(HOSTS[r["host"]]["params"]),
         np.log10(max(1, r["socket_params"])),
         np.log10(max(1, r["labels"]))]
        for r in usable
    ], dtype=float)
    y = np.array([r["lift"] for r in usable], dtype=float)
    coef, _, _, _ = np.linalg.lstsq(X, y, rcond=None)
    pred = X @ coef
    ss_res = float(np.sum((y - pred) ** 2))
    ss_tot = float(np.sum((y - y.mean()) ** 2))
    return {
        "fitted": True,
        "model": "lift ≈ b0 + b1*log10(host_params) + b2*log10(socket_params) + b3*log10(labels)",
        "coefficients": [round(float(c), 6) for c in coef],
        "r2": round(1.0 - ss_res / max(1e-12, ss_tot), 4),
        "n_cells": len(usable),
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="artifacts/todo9/t9_3_frontier")
    p.add_argument("--skill-id", default="hf_public_agnews_instruct")
    p.add_argument("--labels", nargs="+", type=int, default=[1, 2, 4, 8, 16, 32, 512])
    p.add_argument("--ranks", nargs="+", type=int, default=[1, 2, 4, 8, 16])
    p.add_argument("--hosts", nargs="+", default=list(HOSTS))
    p.add_argument("--grid-mode", choices=["full", "stratified"], default="stratified")
    p.add_argument("--train-steps", type=int, default=300)
    p.add_argument("--max-eval-items", type=int, default=128)
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--device", default="auto")
    p.add_argument("--filter", dest="only", default="", help="optional substring filter for cells")
    a = p.parse_args()
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)

    cells: list[tuple[str, int, int]] = []
    for host in a.hosts:
        for labels in a.labels:
            for rank in a.ranks:
                if a.grid_mode == "stratified":
                    # Stratified design covering every host, every label count,
                    # and every rank while keeping GPU cost bounded.
                    keep = (
                        (host == a.hosts[0] and (labels in (1, 2, 4, 8, 16, 32, 512)
                                                 and rank in (1, 2, 4, 8, 16)))
                        or (labels in (16, 512) and rank in (2, 8))
                    )
                    if not keep:
                        continue
                cells.append((host, labels, rank))
    if a.only:
        cells = [c for c in cells if a.only in f"{c[0]}_l{c[1]}_r{c[2]}"]

    rows: list[dict[str, Any]] = []
    for host, labels, rank in cells:
        cfg = {
            "host": host, "bus_layer": HOSTS[host]["bus"],
            "skill_id": a.skill_id, "labels": labels, "rank": rank,
            "train_steps": a.train_steps, "max_eval_items": a.max_eval_items,
            "lr": a.lr, "scale": a.scale, "seed": a.seed, "device": a.device,
        }
        cell_dir = out / f"{host}_l{labels}_r{rank}"
        row = _run_cell(cfg, cell_dir)
        rows.append(row)
        print(f"[{host} labels={labels} rank={rank}] lift={row.get('lift')} "
              f"wall={row['wall_time_s']}s verdict={row.get('verdict')}", flush=True)
        (out / "grid.json").write_text(
            json.dumps({"format": "organforge-frontier-v1", "grid_mode": a.grid_mode,
                        "cells": rows}, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
    report = {
        "format": "organforge-frontier-v1",
        "grid_mode": a.grid_mode,
        "skill_id": a.skill_id,
        "eval_split": "heldout",
        "device": a.device,
        "n_cells": len(rows),
        "init_spread_pp": 0.0,
        "joules": None,
        "scaling_fit": _fit_scaling(rows),
        "cells": rows,
    }
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "report": str(out / "report.json"),
        "n_cells": len(rows),
        "scaling_fit": report["scaling_fit"],
    }, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
