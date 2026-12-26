#!/usr/bin/env python3
"""TODO10 W3 E4+E5 — Measured serving latency and batched pipeline efficiency.

Measures per-request latency (p50/p95/p99) through the runtime
`WorkbenchService.serve_certified` path and the CLI serve path, and measures
sequential vs batched authorized-pipeline latency through the shared pipeline
path.  Every receipt is verified offline and batched outcomes must equal
sequential outcomes exactly.
"""

from __future__ import annotations

import argparse
import json
import math
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.control_program import ControlProgramManifest
from organforge.capability.pipeline import (
    execute_authorized_pipeline, execute_pipelines_batch, verify_pipeline_receipt,
)
from organforge.evidence.verify import verify_bundle
from organforge.grounding.cpr import verify_delegation_receipt
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from tools.t10_common import ROOT, eval_items, seal_bundle
from tools.t11_data import extra_items, ops_items, pipeline_items


def _run(cmd: list[str], cwd: Path | None = None) -> tuple[int, str, str]:
    proc = subprocess.run(cmd, cwd=cwd or ROOT, text=True, capture_output=True)
    return proc.returncode, proc.stdout.strip(), proc.stderr.strip()


def _percentile(values: list[float], pct: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if pct <= 0:
        return ordered[0]
    if pct >= 100:
        return ordered[-1]
    rank = max(1, math.ceil(pct / 100.0 * len(ordered)))
    return ordered[min(len(ordered) - 1, rank - 1)]


def _latency_stats(values: list[float], *, unit: str = "ms",
                   scale: float = 1000.0) -> dict[str, Any]:
    converted = [v * scale for v in values]
    return {
        "n": len(values),
        "unit": unit,
        "min": round(min(converted), 6) if converted else None,
        "mean": round(sum(converted) / len(converted), 6) if converted else None,
        "p50": round(_percentile(converted, 50), 6) if converted else None,
        "p95": round(_percentile(converted, 95), 6) if converted else None,
        "p99": round(_percentile(converted, 99), 6) if converted else None,
        "max": round(max(converted), 6) if converted else None,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--manifest",
        default="artifacts/todo9/t9_17_pipeline_planner/control_program_manifest.json",
    )
    p.add_argument("--output", default="artifacts/todo9/t9_23_serving_sla")
    p.add_argument("--seed", type=int, default=31)
    p.add_argument("--serve-per-core", type=int, default=10)
    p.add_argument("--pipeline-per-chain", type=int, default=10)
    p.add_argument("--cli-serve-items", type=int, default=12)
    p.add_argument("--cli-pipeline-items", type=int, default=6)
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    manifest_path = Path(a.manifest)
    if not manifest_path.is_absolute():
        manifest_path = ROOT / manifest_path
    program = ControlProgramManifest.from_file(manifest_path)
    integrity = program.verify_integrity(ROOT)
    if not integrity["ok"]:
        raise RuntimeError(f"manifest integrity failed: {integrity}")
    host_fp = next(iter(program.host_fingerprints.values()), "")
    fp_manifest_before = json.dumps(program.host_fingerprints, sort_keys=True)

    serve_items = (
        eval_items(a.serve_per_core, seed=a.seed)
        + extra_items(a.serve_per_core, a.seed, heldout=True)
        + ops_items(a.serve_per_core, a.seed, heldout=True)
    )
    assert {it["core"] for it in serve_items} == set(program.core_refs)
    pipeline_items_list = pipeline_items(
        a.pipeline_per_chain, seed=a.seed, heldout=True
    )

    # Runtime serving path.
    ws_dir = out / "serve_workspace"
    if ws_dir.exists():
        shutil.rmtree(ws_dir)
    ws_dir.mkdir(parents=True, exist_ok=True)
    serve_lat: list[float] = []
    serve_rows: list[dict[str, Any]] = []
    served_receipts: list[dict[str, Any]] = []
    with Workspace(ws_dir) as workspace:
        svc = WorkbenchService(workspace=workspace)
        for it in serve_items:
            start = time.perf_counter()
            rec = svc.serve_certified(
                program=program, core_id=it["core"], prompt=it["prompt"],
                derivation=it["derivation"], expected=it["gold_answer"],
                host_fingerprint=host_fp,
            )
            serve_lat.append(time.perf_counter() - start)
            wrong = bool(rec["certified"] and rec["answer"] != str(it["gold_answer"]))
            serve_rows.append({
                "core": it["core"], "source": it["source"],
                "certified": bool(rec["certified"]),
                "wrong_certified": wrong,
                "receipt_sha256": rec["receipt_sha256"],
                "latency_ms": round(serve_lat[-1] * 1000, 6),
            })
            served_receipts.append({
                "receipt": rec, "prompt": it["prompt"],
                "derivation": it["derivation"],
                "expected": it["gold_answer"],
            })
    verify_lat: list[float] = []
    verify_ok = 0
    for row in served_receipts:
        start = time.perf_counter()
        res = verify_delegation_receipt(
            row["receipt"], prompt=row["prompt"], derivation=row["derivation"],
            expected=row["expected"], program_digest=program.program_digest(),
            host_fingerprint=host_fp,
        )
        verify_lat.append(time.perf_counter() - start)
        verify_ok += int(bool(res["verified"]))
    serve_db = ws_dir / "db.sqlite"
    verify_bundle(str(serve_db))
    cli_db_rc, _, _ = _run(["organforge", "verify", str(serve_db)])

    # CLI serving path (one item per core).
    cli_ws = out / "cli_serve_workspace"
    if cli_ws.exists():
        shutil.rmtree(cli_ws)
    cli_receipts_dir = out / "cli_receipts"
    if cli_receipts_dir.exists():
        shutil.rmtree(cli_receipts_dir)
    cli_receipts_dir.mkdir(parents=True, exist_ok=True)
    cli_serve_lat: list[float] = []
    cli_serve_rows: list[dict[str, Any]] = []
    by_core: dict[str, dict[str, Any]] = {}
    for it in serve_items:
        by_core.setdefault(it["core"], it)
    cli_items = list(by_core.values())[: a.cli_serve_items]
    for i, it in enumerate(cli_items):
        receipt_json = cli_receipts_dir / f"serve_{i}_{it['core']}.json"
        start = time.perf_counter()
        rc, stdout, stderr = _run([
            sys.executable, "-m", "organforge.cli.main", "capability", "serve",
            "--manifest", str(manifest_path), "--core", it["core"],
            "--prompt", it["prompt"], "--derivation", it["derivation"],
            "--expected", str(it["gold_answer"]), "--workspace", str(cli_ws),
            "--receipt-json", str(receipt_json),
        ])
        cli_serve_lat.append(time.perf_counter() - start)
        parsed = json.loads(stdout) if rc == 0 and stdout else {}
        cli_serve_rows.append({
            "core": it["core"], "rc": rc,
            "certified": bool(parsed.get("certified")),
            "wrong_certified": bool(
                parsed.get("certified")
                and parsed.get("answer") != str(it["gold_answer"])
            ),
            "receipt_json": (str(receipt_json.relative_to(ROOT))
                             if receipt_json.exists() else None),
            "error": stderr[:200] if rc != 0 else "",
            "latency_ms": round(cli_serve_lat[-1] * 1000, 6),
        })
    cli_standalone_ok = 0
    for row in cli_serve_rows:
        if not row["receipt_json"]:
            continue
        path = ROOT / row["receipt_json"]
        rc, _, _ = _run(["organforge", "verify", str(path)])
        cli_standalone_ok += int(rc == 0)

    # Runtime pipeline path: sequential and batched authorized pipelines.
    pipeline_requests = [
        {"selector": it["selector"], "prompt": it["prompt"]}
        for it in pipeline_items_list
    ]
    seq_lat: list[float] = []
    seq_receipts: list[dict[str, Any]] = []
    seq_rows: list[dict[str, Any]] = []
    for it, req in zip(pipeline_items_list, pipeline_requests):
        start = time.perf_counter()
        rec = execute_authorized_pipeline(
            program=program, selector_token=req["selector"],
            prompt=req["prompt"], host_fingerprint=host_fp,
        )
        seq_lat.append(time.perf_counter() - start)
        seq_receipts.append(rec)
        vres = verify_pipeline_receipt(rec)
        seq_rows.append({
            "chain": it["chain_id"], "selector": it["selector"],
            "certified": bool(rec["certified"]),
            "answer": rec.get("answer"),
            "receipt_sha256": rec.get("receipt_sha256"),
            "offline_verified": bool(vres["verified"]),
            "latency_ms": round(seq_lat[-1] * 1000, 6),
        })
    batch_start = time.perf_counter()
    batch = execute_pipelines_batch(
        program=program, requests=pipeline_requests, host_fingerprint=host_fp,
    )
    batch_total_s = time.perf_counter() - batch_start
    batch_receipts = batch["receipts"]
    batch_verify_lat: list[float] = []
    batch_rows: list[dict[str, Any]] = []
    outcomes_equal = len(batch_receipts) == len(seq_receipts)
    for i, (it, rec, seq) in enumerate(zip(
        pipeline_items_list, batch_receipts, seq_receipts
    )):
        start = time.perf_counter()
        vres = verify_pipeline_receipt(rec)
        batch_verify_lat.append(time.perf_counter() - start)
        same_outcome = (
            bool(rec.get("certified")) == bool(seq.get("certified"))
            and rec.get("answer") == seq.get("answer")
        )
        outcomes_equal = outcomes_equal and same_outcome
        batch_rows.append({
            "chain": it["chain_id"], "selector": it["selector"],
            "certified": bool(rec.get("certified")),
            "answer": rec.get("answer"),
            "receipt_sha256": rec.get("receipt_sha256"),
            "offline_verified": bool(vres["verified"]),
            "same_outcome_as_sequential": same_outcome,
            "exact_receipt_equal": rec == seq,
            "amortized_latency_ms": round(
                batch_total_s / max(1, len(batch_receipts)) * 1000, 6
            ),
        })

    # CLI pipeline path (one per chain sample).
    cli_pipeline_dir = out / "cli_pipeline_receipts"
    if cli_pipeline_dir.exists():
        shutil.rmtree(cli_pipeline_dir)
    cli_pipeline_dir.mkdir(parents=True, exist_ok=True)
    cli_pipe_lat: list[float] = []
    cli_pipe_rows: list[dict[str, Any]] = []
    seen_chains: dict[str, int] = {}
    for it in pipeline_items_list:
        count = seen_chains.get(it["chain_id"], 0)
        if count >= max(1, a.cli_pipeline_items // 3):
            continue
        seen_chains[it["chain_id"]] = count + 1
        receipt_json = cli_pipeline_dir / f"plan_{it['chain_id']}_{count}.json"
        start = time.perf_counter()
        rc, stdout, stderr = _run([
            sys.executable, "-m", "organforge.cli.main", "capability", "plan",
            "--manifest", str(manifest_path), "--selector", it["selector"],
            "--prompt", it["prompt"], "--receipt-json", str(receipt_json),
        ])
        cli_pipe_lat.append(time.perf_counter() - start)
        parsed = json.loads(stdout) if rc == 0 and stdout else {}
        cli_pipe_rows.append({
            "chain": it["chain_id"], "selector": it["selector"], "rc": rc,
            "certified": bool(parsed.get("certified")),
            "receipt_json": (str(receipt_json.relative_to(ROOT))
                             if receipt_json.exists() else None),
            "error": stderr[:200] if rc != 0 else "",
            "latency_ms": round(cli_pipe_lat[-1] * 1000, 6),
        })
    cli_pipe_verified = 0
    for row in cli_pipe_rows:
        if not row["receipt_json"]:
            continue
        path = ROOT / row["receipt_json"]
        parsed = json.loads(path.read_text(encoding="utf-8"))
        cli_pipe_verified += int(bool(verify_pipeline_receipt(parsed)["verified"]))

    fp_manifest_after = json.dumps(program.host_fingerprints, sort_keys=True)
    sla = {
        "runtime_serve": _latency_stats(serve_lat),
        "cli_serve": _latency_stats(cli_serve_lat),
        "runtime_pipeline_sequential": _latency_stats(seq_lat),
        "runtime_pipeline_batch_amortized": _latency_stats(
            [batch_total_s / max(1, len(batch_receipts))] * len(batch_receipts)
        ),
        "cli_pipeline_plan": _latency_stats(cli_pipe_lat),
        "offline_verify_served_receipt": _latency_stats(verify_lat),
        "offline_verify_pipeline_receipt": _latency_stats(batch_verify_lat),
        "runtime_pipeline_batch_total": {
            "n": len(batch_receipts), "unit": "s",
            "wall_time_s": round(batch_total_s, 6),
            "throughput_pipelines_per_s": round(
                len(batch_receipts) / batch_total_s, 3
            ) if batch_total_s > 0 else None,
        },
    }
    batch_speedup_vs_cli = (
        (sla["cli_pipeline_plan"]["p50"] or 0.0)
        / (sla["runtime_pipeline_batch_amortized"]["p50"] or 1.0)
        if sla["cli_pipeline_plan"]["p50"] else None
    )

    def _latency_ok(stats: dict[str, Any]) -> bool:
        vals = [stats.get(k) for k in ("p50", "p95", "p99")]
        return (
            stats.get("n", 0) > 0
            and all(v is not None for v in vals)
            and vals[0] <= vals[1] <= vals[2]
        )

    invariants = {
        "source_manifest_integrity": bool(integrity["ok"]),
        "sla_measured_all_paths": all(
            _latency_ok(sla[key]) for key in (
                "runtime_serve", "cli_serve", "runtime_pipeline_sequential",
                "runtime_pipeline_batch_amortized", "cli_pipeline_plan",
                "offline_verify_served_receipt",
                "offline_verify_pipeline_receipt",
            )
        ),
        "serve_all_certified_zero_wrong": (
            len(serve_rows) == len(serve_items)
            and all(r["certified"] for r in serve_rows)
            and all(not r["wrong_certified"] for r in serve_rows)
        ),
        "serve_receipts_offline_verified": verify_ok == len(serve_rows),
        "cli_serve_all_certified_zero_wrong": (
            len(cli_serve_rows) == len(cli_items)
            and all(r["rc"] == 0 and r["certified"] for r in cli_serve_rows)
            and all(not r["wrong_certified"] for r in cli_serve_rows)
        ),
        "cli_serve_standalone_verified": cli_standalone_ok == len(cli_serve_rows),
        "pipeline_sequential_all_certified_verified": (
            len(seq_rows) == len(pipeline_requests)
            and all(r["certified"] and r["offline_verified"] for r in seq_rows)
        ),
        "pipeline_batch_all_certified_verified": (
            len(batch_rows) == len(pipeline_requests)
            and batch["certified"] is True
            and all(r["certified"] and r["offline_verified"] for r in batch_rows)
        ),
        "batch_outcomes_equal_sequential": outcomes_equal,
        "cli_pipeline_all_certified_verified": (
            len(cli_pipe_rows) == len(cli_pipe_lat)
            and all(r["rc"] == 0 and r["certified"] for r in cli_pipe_rows)
            and cli_pipe_verified == len(cli_pipe_rows)
        ),
        "workspace_db_offline_verify": cli_db_rc == 0,
        "base_mut_zero_where_host_used": (
            fp_manifest_before == fp_manifest_after
            and all(
                r["receipt"].get("host_fingerprint") == host_fp
                for r in served_receipts
            )
        ),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-serving-sla-v1",
        "verdict": verdict,
        "manifest": str(manifest_path.relative_to(ROOT)),
        "program_digest": program.program_digest(),
        "host_fingerprint": host_fp,
        "host_loaded": False,
        "sla": sla,
        "batch": {
            "n": len(batch_receipts),
            "total_wall_s": round(batch_total_s, 6),
            "speedup_vs_cli_pipeline_p50": (
                round(batch_speedup_vs_cli, 3)
                if batch_speedup_vs_cli is not None else None
            ),
            "outcomes_equal_sequential": outcomes_equal,
            "exact_receipts_equal_sequential": all(
                r["exact_receipt_equal"] for r in batch_rows
            ),
        },
        "counts": {
            "serve_items": len(serve_items),
            "cli_serve_items": len(cli_items),
            "pipeline_items": len(pipeline_items_list),
            "cli_pipeline_items": len(cli_pipe_rows),
        },
        "rows": {
            "serve": serve_rows,
            "cli_serve": cli_serve_rows,
            "pipeline_sequential": seq_rows,
            "pipeline_batch": batch_rows,
            "cli_pipeline": cli_pipe_rows,
        },
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    db = out / "run.db"
    sealed = seal_bundle(db, "serving_sla", report, verdict, {
        "runtime_serve_p50_ms": sla["runtime_serve"]["p50"],
        "runtime_serve_p99_ms": sla["runtime_serve"]["p99"],
        "batch_outcomes_equal_sequential": 1.0 if outcomes_equal else 0.0,
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    with (out / "per_item.jsonl").open("w", encoding="utf-8") as fh:
        for stream, rows in report["rows"].items():
            for row in rows:
                fh.write(json.dumps({"stream": stream, **row},
                                    sort_keys=True) + "\n")
    print(json.dumps({
        "verdict": verdict, "sla": {
            k: {kk: vv for kk, vv in v.items() if kk in ("n", "unit", "p50", "p95", "p99")}
            for k, v in sla.items() if isinstance(v, dict)
        },
        "invariants": invariants, "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
