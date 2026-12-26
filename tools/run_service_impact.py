#!/usr/bin/env python3
"""Shipped public-data service workflow (TODO8 T2).

One command runs the full product lifecycle on a frozen HF host:

  load_model -> train(ce_e2e) -> infer(base) -> mount_organ(±error_probe)
  -> infer(organ) -> revert_organ -> infer(revert) -> seal -> offline verify

No runner surgery: ``--host``, ``--skill-id``, ``--trainer ce_e2e``, ``--output``.
The sealed workspace DB verifies offline with ``organforge verify <db>``.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import torch

from organforge.bus.schemas import canonical
from organforge.evidence.stats import paired_binary_stats
from organforge.evidence.verify import verify_bundle
from organforge.experiments.runner import (
    _item_hash,
    _split_items_for,
    get_skill,
    ordered_items,
    resolve_hf_model_path,
)
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace

BUS_LOCK = {
    "SmolLM2-135M-Instruct": 28,
    "Qwen2.5-0.5B-Instruct": 18,
}


def _ok(skill, item, text: str) -> bool:
    parsed = skill.grounding.parse(text)
    ans = parsed.fields.get("answer", "") if parsed else ""
    return ans.strip().lower() == str(item["answer"]).strip().lower()


def _evaluate(svc, entries, model_id, max_new, seed, skill):
    records = []
    for item in entries:
        result = svc.infer(
            prompt=item["prompt"], model_id=model_id,
            max_new=max_new, temperature=0.0, seed=seed,
        )
        raw = result.get("text", "")
        records.append({
            "item_id": item["id"],
            "item_hash": _item_hash(skill.id, item)[:16],
            "raw": raw,
            "ok": _ok(skill, item, raw),
            "organ_firing": bool(result.get("organ_firing", False)),
            "routing": svc._last_routing_decision,
        })
    return records


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description="OrganForge shipped CE-E2E service workflow")
    p.add_argument("--host", required=True)
    p.add_argument("--skill-id", default="hf_public_agnews_instruct")
    p.add_argument("--trainer", default="ce_e2e", choices=["ce_e2e"])
    p.add_argument("--bus-layer", type=int)
    p.add_argument("--eval-split", default="confirmation")
    p.add_argument("--max-eval-items", type=int)
    p.add_argument("--max-train-items", type=int, default=512)
    p.add_argument("--train-steps", type=int, default=300)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--max-new", type=int, default=2)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--b-init", default="fixed", choices=["random", "fixed", "orthonormal"])
    p.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    p.add_argument("--error-probe-path")
    p.add_argument("--error-probe-threshold", type=float)
    p.add_argument("--output", required=True)
    args = p.parse_args(argv)

    t0 = time.time()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    ws_root = out / "workspace"
    ws_root.mkdir(parents=True, exist_ok=True)
    for name in ("db.sqlite", "db.sqlite-wal", "db.sqlite-shm"):
        f = ws_root / name
        if f.exists():
            f.unlink()

    bus_layer = args.bus_layer or BUS_LOCK.get(args.host)
    if bus_layer is None:
        cfg = json.loads(
            (Path(resolve_hf_model_path(args.host)) / "config.json").read_text()
        )
        bus_layer = int(cfg["num_hidden_layers"]) - 2
    if args.error_probe_path and args.error_probe_threshold is None:
        raise SystemExit("--error-probe-threshold required with --error-probe-path")

    torch.manual_seed(args.seed)
    workspace = Workspace(ws_root)
    svc = WorkbenchService(workspace=workspace)
    model_path = resolve_hf_model_path(args.host)
    model_info = svc.load_model(
        model_id=args.host, family="hf", tier="B",
        model_path=model_path, bus_layer=bus_layer,
        seed=args.seed, use_chat_template=True,
    )
    device = (
        "cuda" if args.device == "auto" and torch.cuda.is_available()
        else "cpu" if args.device == "auto" else args.device
    )
    if device != "cpu":
        svc._host_adapter.model.to(device)
    fp = model_info["fingerprint"]
    skill = get_skill(args.skill_id)
    train_info = svc.train(
        skill_id=skill.id, organ_id=f"service-{skill.domain}",
        model_id=args.host, skill=skill, trainer=args.trainer,
        steps=args.train_steps, lr=args.lr, seed=args.seed, rank=args.rank,
        use_chat_template=True, inference_delta_scale=args.scale,
        bus_layer=bus_layer, b_init=args.b_init,
        max_train_items=args.max_train_items,
    )
    fp_after_train = svc._host_adapter.fingerprint()

    entries = ordered_items(
        list(_split_items_for(skill, args.eval_split)), args.seed
    )
    if args.max_eval_items is not None:
        entries = entries[: args.max_eval_items]
    if not entries:
        raise RuntimeError(f"Empty eval split {args.eval_split!r} for {skill.id}")

    base_records = _evaluate(svc, entries, args.host, args.max_new, args.seed, skill)
    mounted = svc.mount_organ(
        organ_id=f"service-{skill.domain}", model_id=args.host,
        alpha=args.scale, p_min=-1.0, tau=-1.0,
        error_probe_path=args.error_probe_path,
        error_probe_threshold=args.error_probe_threshold,
    )
    if not mounted.get("mounted"):
        raise RuntimeError(f"mount failed: {mounted}")
    organ_records = _evaluate(svc, entries, args.host, args.max_new, args.seed, skill)
    revert = svc.revert_organ(organ_id=f"service-{skill.domain}", model_id=args.host)
    revert_records = _evaluate(svc, entries, args.host, args.max_new, args.seed, skill)

    revert_identical = all(
        b["raw"] == r["raw"] and b["ok"] == r["ok"]
        for b, r in zip(base_records, revert_records)
    )
    base_acc = sum(r["ok"] for r in base_records) / len(base_records)
    organ_acc = sum(r["ok"] for r in organ_records) / len(organ_records)
    base_map = {r["item_id"]: r["ok"] for r in base_records}
    paired = paired_binary_stats(
        [base_map[r["item_id"]] for r in organ_records],
        [r["ok"] for r in organ_records],
        alpha=0.01,
    )
    probe_ok = True
    if args.error_probe_path is not None:
        for r in organ_records:
            scores = (r["routing"] or {}).get("probe_scores", {})
            score = next(iter(scores.values()), None) if scores else None
            expected = score is not None and score >= args.error_probe_threshold
            if bool(r["organ_firing"]) != bool(expected):
                probe_ok = False
    invariants = {
        "base_mut_zero": (
            train_info.get("host_mutated") is False
            and train_info.get("host_grads_all_none") is True
            and fp_after_train == fp
            and svc._check_fingerprint(args.host)
        ),
        "gradient_isolation": bool(train_info.get("socket_grad_nonzero")),
        "zero_init_noop": bool(train_info.get("zero_init_noop")),
        "bit_identical_revert": revert_identical,
        "revert_ok": bool(revert.get("reverted")),
        "gate_threshold_matches_routing": probe_ok,
    }
    invariants_ok = all(invariants.values())
    verdict = "PASS" if invariants_ok else "FAIL"
    config = {
        "host": args.host,
        "model_path": model_path,
        "bus_layer": bus_layer,
        "skill_id": skill.id,
        "trainer": args.trainer,
        "b_init": args.b_init,
        "train_steps": args.train_steps,
        "rank": args.rank,
        "lr": args.lr,
        "scale": args.scale,
        "max_new": args.max_new,
        "seed": args.seed,
        "max_train_items": args.max_train_items,
        "eval_split": args.eval_split,
        "n_eval_items": len(entries),
        "error_probe": (
            {
                "path": args.error_probe_path,
                "sha256": hashlib.sha256(
                    Path(args.error_probe_path).read_bytes()
                ).hexdigest(),
                "threshold": args.error_probe_threshold,
            }
            if args.error_probe_path else None
        ),
    }
    manifest = {
        "format": "organforge-service-impact-v1",
        "config": config,
        "model_fingerprint": fp,
        "skill_split_hashes": getattr(skill, "split_hashes", {}),
        "leakage_audit": skill.leakage_audit,
        "items": [{"id": it["id"], "hash": _item_hash(skill.id, it)} for it in entries],
    }
    manifest_hash = hashlib.sha256(canonical(manifest).encode("utf-8")).hexdigest()[:16]
    summary = {
        "format": "organforge-service-impact-v1",
        "manifest_hash": manifest_hash,
        "verdict": verdict,
        "base_accuracy": base_acc,
        "organ_accuracy": organ_acc,
        "lift": organ_acc - base_acc,
        "paired": paired,
        "n_eval_items": len(entries),
        "gated_fires": sum(int(r["organ_firing"]) for r in organ_records),
        "base_right_subset": paired.get("base_accuracy", {}),
        "invariants": invariants,
        "train": train_info,
        "wall_time_s": time.time() - t0,
    }
    svc.seal("service_impact", {
        "manifest_hash": manifest_hash,
        "verdict": verdict,
        "invariants": invariants,
        "base_accuracy": base_acc,
        "organ_accuracy": organ_acc,
    })
    db_path = str(workspace.db_path)
    workspace.close()
    verify_bundle(db_path)
    cli = subprocess.run(
        [sys.executable, "-m", "organforge.cli.main", "verify", db_path],
        capture_output=True, text=True,
    )
    if cli.returncode != 0:
        raise RuntimeError(f"organforge verify failed: {cli.stderr}{cli.stdout}")
    summary["workspace_db"] = db_path
    summary["receipt_verified"] = True
    summary["cli_verify"] = cli.stdout.strip()

    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    with (out / "per_item.jsonl").open("w") as fh:
        for phase, recs in (("base", base_records), ("organ", organ_records),
                            ("revert", revert_records)):
            for rec in recs:
                fh.write(json.dumps({"phase": phase, **rec}, sort_keys=True) + "\n")
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True))
    cmd = [
        sys.executable, "tools/run_service_impact.py",
        "--host", args.host, "--skill-id", skill.id, "--trainer", "ce_e2e",
        "--bus-layer", str(bus_layer), "--eval-split", args.eval_split,
        "--max-eval-items", str(len(entries)), "--train-steps", str(args.train_steps),
        "--rank", str(args.rank), "--lr", str(args.lr), "--scale", str(args.scale),
        "--seed", str(args.seed), "--b-init", args.b_init, "--output", str(out),
    ]
    if args.error_probe_path:
        cmd += ["--error-probe-path", args.error_probe_path,
                "--error-probe-threshold", str(args.error_probe_threshold)]
    (out / "reproduce.sh").write_text("#!/usr/bin/env bash\nset -euo pipefail\n" + " ".join(cmd) + "\n")
    (out / "reproduce.sh").chmod(0o755)
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
