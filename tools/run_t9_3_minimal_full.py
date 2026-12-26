#!/usr/bin/env python3
"""TODO9 T9-3: pre-register dev-selected minimal recipe on untouched full_test.

3 deterministic seeds with `--replicate-from` for seeds 1/2 (b_init=fixed),
canonical `tools/run_experiment.py` with Rule 3 gate enforced by `_verdict`.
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
ART = ROOT / "artifacts" / "todo9"
BUS = {
    "SmolLM2-135M-Instruct": 28,
    "SmolLM2-360M": 30,
    "Qwen2.5-0.5B-Instruct": 18,
    "Qwen2.5-1.5B-Instruct": 26,
}


def _select_recipe(frontier: dict[str, Any]) -> dict[str, Any]:
    eligible = [
        c for c in frontier["cells"]
        if c.get("invariants_ok") and c["labels"] <= 16 and c["rank"] <= 2
        and "lift" in c
    ]
    if not eligible:
        raise RuntimeError("No minimal (<=16 labels, <=rank 2) dev cell passed invariants")
    eligible.sort(key=lambda c: (-c["lift"], c["labels"], c["rank"]))
    return eligible[0]


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--frontier", default=str(ART / "t9_3_frontier" / "report.json"))
    p.add_argument("--output", default=str(ART / "t9_3_minimal_full_test"))
    p.add_argument("--override-host")
    p.add_argument("--override-labels", type=int)
    p.add_argument("--override-rank", type=int)
    p.add_argument("--seeds", nargs="+", type=int, default=[0, 1, 2])
    p.add_argument("--device", default="auto")
    a = p.parse_args()
    frontier = json.loads(Path(a.frontier).read_text())
    recipe = _select_recipe(frontier)
    host = a.override_host or recipe["host"]
    labels = a.override_labels or recipe["labels"]
    rank = a.override_rank or recipe["rank"]
    bus = BUS[host]
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    prereg = ART / "preregistration.md"
    seed_rows = []
    seed0_dir = None
    for seed in a.seeds:
        d = out / f"seed{seed}"
        cmd = [
            sys.executable, str(ROOT / "tools" / "run_experiment.py"),
            "--model-id", host, "--bus-layer", str(bus),
            "--skill-id", "hf_public_agnews_instruct",
            "--trainer", "ce_e2e", "--max-train-items", str(labels),
            "--train-steps", "300", "--rank", str(rank),
            "--lr", "0.02", "--inference-delta-scale", "10",
            "--max-new", "2", "--b-init", "fixed",
            "--use-chat-template", "--parse-completion-only",
            "--conditions", "full", "--purpose", "confirmation",
            "--effect-floor", "0.10", "--mcnemar-alpha", "0.01",
            "--prereg-path", str(prereg),
            "--eval-split", "full_test", "--seed", str(seed),
            "--device", a.device, "--output", str(d),
        ]
        if seed != a.seeds[0]:
            if seed0_dir is None:
                raise RuntimeError("seed0 directory not established")
            cmd += ["--replicate-from", str(seed0_dir)]
        t0 = time.time()
        proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
        wall = round(time.time() - t0, 2)
        s = json.loads((d / "summary.json").read_text())
        acc = s.get("accuracy", {})
        paired = s.get("paired", {}).get("organ", {})
        row = {
            "seed": seed,
            "base": acc.get("base"),
            "organ": acc.get("organ"),
            "sham": acc.get("sham"),
            "null": acc.get("null"),
            "lift": round(acc.get("organ", 0) - max(acc.get("base", 0), acc.get("sham", 0)), 6),
            "p": paired.get("mcnemar_exact_p"),
            "net_corrected_items": paired.get("net_corrected_items"),
            "verdict": s.get("verdict"),
            "invariants_ok": s.get("invariants_ok"),
            "receipt_sha256": s.get("receipt_sha256"),
            "run_db": str(d / "run.db"),
            "wall_time_s": wall,
            "returncode": proc.returncode,
        }
        seed_rows.append(row)
        if seed == a.seeds[0]:
            seed0_dir = d
        (out / "report.json").write_text(
            json.dumps({
                "format": "organforge-t9-3-minimal-full-test-v1",
                "recipe": {"host": host, "bus_layer": bus, "labels": labels,
                           "rank": rank, "dev_cell": recipe},
                "seeds": seed_rows,
            }, indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        print(f"[seed {seed}] {row['base']:.4f}->{row['organ']:.4f} "
              f"lift={row['lift']:+.4f} p={row['p']} verdict={row['verdict']} "
              f"wall={wall}s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
