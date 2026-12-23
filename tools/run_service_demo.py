#!/usr/bin/env python3
"""Service-level organ composition demo (TODO6 Candidate D).

Runs the canonical socket + router loop through WorkbenchService:
train two organs on one frozen host, mount both via the service API, route
mixed prompts with at most one firing, revert bit-identically, and verify the
sealed workspace bundle with `organforge verify`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
import time
from pathlib import Path
from types import SimpleNamespace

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
from organforge.grounding.exact_parser import CoreInput, ExactParserGrounding
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace


def _parser(text: str):
    m = re.search(r"(?<![A-Za-z])([AB])(?![A-Za-z])", text)
    return CoreInput(fields={"answer": m.group(1)}) if m else None


def make_tasks(base_skill, n_train: int, n_eval: int, seed: int):
    train_animals = [it for it in base_skill.train_items if it["category"] == "animal"]
    train_objects = [it for it in base_skill.train_items if it["category"] == "object"]
    held = ordered_items(base_skill.heldout_items, seed)
    eval_animals = [it for it in held if it["category"] == "animal"]
    eval_objects = [it for it in held if it["category"] == "object"]
    n_tr_a = n_train // 2
    n_tr_o = n_train - n_tr_a
    n_ev_a = n_eval // 2
    n_ev_o = n_eval - n_ev_a
    ground = ExactParserGrounding(
        mode="exact_parser", parser_ref=_parser,
        fixtures=[("A", CoreInput(fields={"answer": "A"})),
                  ("B", CoreInput(fields={"answer": "B"}))],
        floor=0.9,
    )

    def build(prefix: str, reverse: bool):
        def label(cat: str) -> str:
            if reverse:
                return "B" if cat == "animal" else "A"
            return "A" if cat == "animal" else "B"

        def prompt(word: str) -> str:
            a, b = ("B", "A") if reverse else ("A", "B")
            return (f"{prefix} Word: {word}. If it is an animal answer {a}; "
                    f"if it is an object answer {b}. Answer with one letter.")

        train_pool = train_animals[:n_tr_a] + train_objects[:n_tr_o]
        eval_pool = eval_animals[:n_ev_a] + eval_objects[:n_ev_o]
        train = [
            {"id": f"{prefix.split()[1]}-tr-{i}", "word": it["word"],
             "category": it["category"], "prompt": prompt(it["word"]),
             "answer": label(it["category"])}
            for i, it in enumerate(train_pool)
        ]
        ev = [
            {"id": f"{prefix.split()[1]}-ev-{i}", "word": it["word"],
             "category": it["category"], "prompt": prompt(it["word"]),
             "answer": label(it["category"])}
            for i, it in enumerate(eval_pool)
        ]
        return SimpleNamespace(
            id=prefix, train_items=train, heldout_items=ev, grounding=ground
        )

    return build("Task ALPHA.", False), build("Task BETA.", True)


def evaluate(svc: WorkbenchService, entries, model_id: str, max_new: int):
    records = []
    for item, skill in entries:
        result = svc.infer(
            prompt=item["prompt"], model_id=model_id,
            max_new=max_new, temperature=0.0,
        )
        raw = result.get("text", "")
        parsed = skill.grounding.parse(raw)
        ans = parsed.fields.get("answer", "") if parsed else ""
        ok = ans.strip().lower() == str(item["answer"]).strip().lower()
        records.append({
            "item_id": item["id"],
            "task": skill.id,
            "item_hash": _item_hash(skill.id, item)[:16],
            "raw": raw,
            "parsed": ans,
            "ok": bool(ok),
            "organ_firing": bool(result.get("organ_firing", False)),
            "routing": svc._last_routing_decision,
        })
    return records


def accuracy(records, task: str | None = None) -> float:
    rows = [r for r in records if task is None or r["task"] == task]
    return sum(r["ok"] for r in rows) / len(rows) if rows else 0.0


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--max-new", type=int, default=2)
    p.add_argument("--train-steps", type=int, default=10)
    p.add_argument("--train-items", type=int, default=16)
    p.add_argument("--eval-items", type=int, default=8)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--lr", type=float, default=0.01)
    p.add_argument("--scale", type=float, default=1000.0)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--p-min", type=float, default=-1.0)
    p.add_argument("--tau", type=float, default=-1.0)
    p.add_argument("--output", required=True)
    args = p.parse_args(argv)

    t0 = time.time()
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    ws_root = out / "workspace"
    ws_root.mkdir(parents=True, exist_ok=True)
    for name in ("db.sqlite", "db.sqlite-wal", "db.sqlite-shm"):
        candidate = ws_root / name
        if candidate.exists():
            candidate.unlink()

    torch.manual_seed(args.seed)
    workspace = Workspace(ws_root)
    svc = WorkbenchService(workspace=workspace)
    model_id = args.model_id
    model_info = svc.load_model(
        model_id=model_id, family="hf", tier="B",
        model_path=resolve_hf_model_path(model_id),
        bus_layer=args.bus_layer, seed=args.seed,
        use_chat_template=True,
    )
    fp = model_info["fingerprint"]
    base_skill = get_skill("hf_semantic_label_instruct")
    s1, s2 = make_tasks(base_skill, args.train_items, args.eval_items, args.seed)
    skills = {s1.id: s1, s2.id: s2}

    train_summary = {}
    for sid, skill in skills.items():
        tr = svc.train(
            skill_id=sid, organ_id=sid, model_id=model_id, skill=skill,
            steps=args.train_steps, lr=args.lr, seed=args.seed, rank=args.rank,
            use_chat_template=True, train_delta_scale=2.0,
            target_mode="prefill", trainer="batched",
        )
        train_summary[sid] = tr

    fp_after_train = svc._host_adapter.fingerprint()
    entries = [
        (item, skill)
        for skill in skills.values()
        for item in skill.heldout_items
    ]
    base_records = evaluate(svc, entries, model_id, args.max_new)

    slots = {}
    for sid in skills:
        mounted = svc.mount_organ(
            organ_id=sid, model_id=model_id, alpha=args.scale,
            p_min=args.p_min, tau=args.tau,
        )
        if not mounted.get("mounted"):
            raise RuntimeError(f"mount failed for {sid}: {mounted}")
        slots[sid] = mounted["slot"]

    routed_records = evaluate(svc, entries, model_id, args.max_new)

    revert_results = [
        svc.revert_organ(organ_id=sid, model_id=model_id) for sid in skills
    ]
    revert_records = evaluate(svc, entries, model_id, args.max_new)
    revert_identical = all(
        b["raw"] == r["raw"] and b["parsed"] == r["parsed"] and b["ok"] == r["ok"]
        for b, r in zip(base_records, revert_records)
    )

    slot_to_task = {v: k for k, v in slots.items()}
    routed_decisions = [
        r["routing"]["slot"]
        for r in routed_records if r["routing"] is not None
    ]
    at_most_one_fires = (
        len(routed_decisions) == len(entries)
        and all(slot in slot_to_task for slot in routed_decisions)
        and all(r["organ_firing"] for r in routed_records)
    )
    routed_correct_task = sum(
        slot_to_task.get(r["routing"]["slot"]) == r["task"]
        for r in routed_records if r["routing"] is not None
    )

    base_by_id = {r["item_id"]: r["ok"] for r in base_records}
    per_task = {}
    for sid in skills:
        rr = [r for r in routed_records if r["task"] == sid]
        per_task[sid] = {
            "base": accuracy(base_records, sid),
            "routed": accuracy(routed_records, sid),
            "paired": paired_binary_stats(
                [base_by_id[r["item_id"]] for r in rr],
                [r["ok"] for r in rr], alpha=0.05,
            ),
        }

    invariants = {
        "base_mut_zero": (
            all(t["host_mutated"] is False and t["host_grads_all_none"]
                for t in train_summary.values())
            and fp_after_train == fp
            and svc._check_fingerprint(model_id)
        ),
        "gradient_isolation": all(
            t["socket_grad_nonzero"] for t in train_summary.values()
        ),
        "zero_init_noop": all(
            t["zero_init_noop"] for t in train_summary.values()
        ),
        "at_most_one_fires_per_request": at_most_one_fires,
        "bit_identical_revert": revert_identical,
        "all_reverts_ok": all(r.get("reverted") for r in revert_results),
    }
    invariants_ok = all(invariants.values())
    verdict = "PASS" if invariants_ok else "FAIL"

    manifest = {
        "format": "organforge-service-demo-v1",
        "model_id": model_id,
        "model_fingerprint": fp,
        "bus_layer": args.bus_layer,
        "seed": args.seed,
        "config": {
            "train_steps": args.train_steps,
            "train_items_per_task": args.train_items,
            "eval_items_per_task": args.eval_items,
            "rank": args.rank,
            "lr": args.lr,
            "scale": args.scale,
            "max_new": args.max_new,
            "p_min": args.p_min,
            "tau": args.tau,
            "use_chat_template": True,
        },
        "skills": list(skills),
        "slots": slots,
        "items": [
            {"id": it["id"], "task": skill.id,
             "hash": _item_hash(skill.id, it)}
            for it, skill in entries
        ],
        "injection": "prefill_only_at_most_one_slot_per_request",
    }
    manifest_hash = hashlib.sha256(
        canonical(manifest).encode("utf-8")
    ).hexdigest()[:16]
    summary = {
        "manifest_hash": manifest_hash,
        "verdict": verdict,
        "base_accuracy": accuracy(base_records),
        "routed_accuracy": accuracy(routed_records),
        "per_task": per_task,
        "routed_correct_task": routed_correct_task,
        "n_requests": len(entries),
        "invariants": invariants,
        "train": train_summary,
        "revert_bit_identical": revert_identical,
        "wall_time_s": time.time() - t0,
    }
    svc.seal("service_demo", {
        "manifest_hash": manifest_hash,
        "verdict": verdict,
        "invariants": invariants,
        "base_accuracy": summary["base_accuracy"],
        "routed_accuracy": summary["routed_accuracy"],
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
        for rec in base_records + routed_records + revert_records:
            f.write(json.dumps(rec, sort_keys=True) + "\n")
    (out / "summary.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True)
    )
    print(json.dumps({
        "verdict": verdict,
        "base_accuracy": summary["base_accuracy"],
        "routed_accuracy": summary["routed_accuracy"],
        "routed_correct_task": routed_correct_task,
        "n_requests": len(entries),
        "slots": slots,
        "invariants": invariants,
        "revert_bit_identical": revert_identical,
        "wall_time_s": summary["wall_time_s"],
        "cli_verify": summary["cli_verify"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
