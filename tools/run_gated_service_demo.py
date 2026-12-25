#!/usr/bin/env python3
"""Service-path mount/route/revert demo with the learned error-probe gate.

Trains the Candidate A v7 preserve-capability socket on Qwen2.5-0.5B-Instruct,
mounts it through WorkbenchService with a frozen learned base-error probe,
routes OOD prompts (gate fires only when probe score >= threshold), reverts
bit-identically, and verifies the sealed workspace bundle offline.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch

from organforge.bus.schemas import canonical
from organforge.evidence.stats import paired_binary_stats
from organforge.evidence.verify import verify_bundle
from organforge.experiments.runner import (
    _item_hash,
    get_skill,
    ordered_items,
    resolve_hf_model_path,
)
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace


def _ok(skill, item, text: str) -> bool:
    parsed = skill.grounding.parse(text)
    ans = parsed.fields.get("answer", "") if parsed else ""
    return ans.strip().lower() == str(item["answer"]).strip().lower()


def evaluate(svc, entries, model_id, max_new, seed):
    records = []
    for item, skill in entries:
        result = svc.infer(
            prompt=item["prompt"], model_id=model_id,
            max_new=max_new, temperature=0.0, seed=seed,
        )
        raw = result.get("text", "")
        routing = svc._last_routing_decision
        records.append({
            "item_id": item["id"],
            "item_hash": _item_hash(skill.id, item)[:16],
            "raw": raw,
            "ok": _ok(skill, item, raw),
            "organ_firing": bool(result.get("organ_firing", False)),
            "routing": routing,
        })
    return records


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", default="Qwen2.5-0.5B-Instruct")
    p.add_argument("--bus-layer", type=int, default=22)
    p.add_argument("--skill-id", default="hf_semantic_label_fresh3_instruct")
    p.add_argument("--max-new", type=int, default=2)
    p.add_argument("--train-steps", type=int, default=50)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--lr", type=float, default=0.01)
    p.add_argument("--scale", type=float, default=1000.0)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--error-probe-path", required=True)
    p.add_argument("--error-probe-threshold", type=float, required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args(argv)

    t0 = time.time()
    out = Path(args.output)
    ws_root = out / "workspace"
    ws_root.mkdir(parents=True, exist_ok=True)
    for name in ("db.sqlite", "db.sqlite-wal", "db.sqlite-shm"):
        f = ws_root / name
        if f.exists():
            f.unlink()

    torch.manual_seed(args.seed)
    workspace = Workspace(ws_root)
    svc = WorkbenchService(workspace=workspace)
    model_info = svc.load_model(
        model_id=args.model_id, family="hf", tier="B",
        model_path=resolve_hf_model_path(args.model_id),
        bus_layer=args.bus_layer, seed=args.seed,
        use_chat_template=True,
    )
    fp = model_info["fingerprint"]
    skill = get_skill(args.skill_id)

    # Identify base-wrong train items (same filter as sealed Candidate A v7).
    train_pool = ordered_items(list(skill.train_items), args.seed)
    wrong_items = []
    for item in train_pool:
        res = svc.infer(
            prompt=item["prompt"], model_id=args.model_id,
            max_new=args.max_new, temperature=0.0, seed=args.seed,
        )
        if not _ok(skill, item, res.get("text", "")):
            wrong_items.append(item)
    training_skill = replace(skill, train_items=wrong_items)
    train_summary = svc.train(
        skill_id=skill.id, organ_id="candidate-a-v7", model_id=args.model_id,
        skill=training_skill, steps=args.train_steps, lr=args.lr,
        seed=args.seed, rank=args.rank, use_chat_template=True,
        train_delta_scale=2.0, target_mode="prefill", trainer="batched",
        bus_layer=args.bus_layer, max_train_items=None,
    )
    fp_after_train = svc._host_adapter.fingerprint()

    entries = [
        (it, skill)
        for it in ordered_items(list(skill.ood_items), args.seed)
    ]
    base_records = evaluate(
        svc, entries, args.model_id, args.max_new, args.seed
    )

    mounted = svc.mount_organ(
        organ_id="candidate-a-v7", model_id=args.model_id,
        alpha=args.scale, p_min=-1.0, tau=-1.0,
        error_probe_path=args.error_probe_path,
        error_probe_threshold=args.error_probe_threshold,
    )
    if not mounted.get("mounted"):
        raise RuntimeError(f"mount failed: {mounted}")
    gated_records = evaluate(
        svc, entries, args.model_id, args.max_new, args.seed
    )

    revert = svc.revert_organ(organ_id="candidate-a-v7", model_id=args.model_id)
    revert_records = evaluate(
        svc, entries, args.model_id, args.max_new, args.seed
    )
    revert_identical = all(
        b["raw"] == r["raw"] and b["ok"] == r["ok"]
        for b, r in zip(base_records, revert_records)
    )
    base_acc = sum(r["ok"] for r in base_records) / len(base_records)
    gated_acc = sum(r["ok"] for r in gated_records) / len(gated_records)
    base_by_id = {r["item_id"]: r["ok"] for r in base_records}
    paired = paired_binary_stats(
        [base_by_id[r["item_id"]] for r in gated_records],
        [r["ok"] for r in gated_records],
        alpha=0.01,
    )
    firing = [r for r in gated_records if r["organ_firing"]]
    thresholds_ok = True
    for r in gated_records:
        scores = (r["routing"] or {}).get("probe_scores", {})
        score = next(iter(scores.values()), None) if scores else None
        expected = score is not None and score >= args.error_probe_threshold
        if bool(r["organ_firing"]) != bool(expected):
            thresholds_ok = False

    invariants = {
        "base_mut_zero": (
            train_summary.get("host_mutated") is False
            and train_summary.get("host_grads_all_none") is True
            and fp_after_train == fp
            and svc._check_fingerprint(args.model_id)
        ),
        "gradient_isolation": bool(train_summary.get("socket_grad_nonzero")),
        "zero_init_noop": bool(train_summary.get("zero_init_noop", True)),
        "gate_threshold_matches_routing": thresholds_ok,
        "bit_identical_revert": revert_identical,
        "revert_ok": bool(revert.get("reverted")),
        "base_right_preserved": all(
            g["ok"] for b, g in zip(base_records, gated_records) if b["ok"]
        ),
    }
    invariants_ok = all(invariants.values())
    verdict = "PASS" if invariants_ok else "FAIL"
    manifest = {
        "format": "organforge-gated-service-demo-v1",
        "model_id": args.model_id,
        "model_fingerprint": fp,
        "bus_layer": args.bus_layer,
        "skill_id": skill.id,
        "seed": args.seed,
        "error_probe": {
            "path": args.error_probe_path,
            "sha256": hashlib.sha256(
                Path(args.error_probe_path).read_bytes()
            ).hexdigest(),
            "threshold": args.error_probe_threshold,
        },
        "config": {
            "train_steps": args.train_steps,
            "rank": args.rank,
            "lr": args.lr,
            "scale": args.scale,
            "max_new": args.max_new,
            "train_items": len(wrong_items),
        },
        "items": [
            {"id": it["id"], "hash": _item_hash(skill.id, it)}
            for it, _ in entries
        ],
    }
    manifest_hash = hashlib.sha256(
        canonical(manifest).encode("utf-8")
    ).hexdigest()[:16]
    summary = {
        "manifest_hash": manifest_hash,
        "verdict": verdict,
        "base_accuracy": base_acc,
        "gated_accuracy": gated_acc,
        "lift": gated_acc - base_acc,
        "paired": paired,
        "n_items": len(entries),
        "gated_fires": len(firing),
        "invariants": invariants,
        "train": train_summary,
        "wall_time_s": time.time() - t0,
    }
    svc.seal("gated_service_demo", {
        "manifest_hash": manifest_hash,
        "verdict": verdict,
        "invariants": invariants,
        "base_accuracy": base_acc,
        "gated_accuracy": gated_acc,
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

    (out / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True)
    )
    with (out / "per_item.jsonl").open("w") as f:
        for rec in base_records + gated_records + revert_records:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True)
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
