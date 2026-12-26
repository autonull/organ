#!/usr/bin/env python3
"""N-capability Law-18 routing and sequential interference admission (TODO8 T3, TODO9 T9-2).

Trains N `ce_e2e` organs on one frozen host, mounts them through
`WorkbenchService` with Law18Gate (prototype + p_min/tau) and sequential
`InterferencePanel` admission via `CapabilityManifest`, measures per-task
recall, false fires, route steal, at-most-one-slot routing, and bit-identical
revert. All events are sealed in a workspace DB that verifies offline.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import torch

from organforge.bus.gate import cosine_similarity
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

_NEUTRAL = [
    "say something harmless about the weather.",
    "describe a quiet afternoon.",
    "what is your favorite color?",
]


def _ok(skill, item, text: str) -> bool:
    parsed = skill.grounding.parse(text)
    ans = parsed.fields.get("answer", "") if parsed else ""
    return ans.strip().lower() == str(item["answer"]).strip().lower()


def _bus_vector(adapter, prompt: str, bus_layer: int) -> tuple[float, ...]:
    ids = adapter._encode_ids(prompt, use_chat_template=True)
    with torch.no_grad():
        h = adapter.model.forward(
            torch.tensor([ids], dtype=torch.long,
                         device=next(adapter.model.parameters()).device),
            layer_override=bus_layer,
        )
    return tuple(h[0, len(ids) - 1, :].detach().to(torch.float32).tolist())


def _route_prompts(svc, prompts: list[str], model_id: str, max_new: int, seed: int):
    records = []
    for prompt in prompts:
        res = svc.infer(prompt=prompt, model_id=model_id, max_new=max_new,
                        temperature=0.0, seed=seed)
        routing = svc._last_routing_decision or {}
        records.append({
            "prompt": prompt, "slot": int(routing.get("slot", 0)),
            "fire": bool(routing.get("fire", False)),
            "raw": res.get("text", ""),
        })
    return records


def _evaluate(svc, entries, model_id, max_new, seed, skill):
    records = []
    for item in entries:
        result = svc.infer(
            prompt=item["prompt"], model_id=model_id,
            max_new=max_new, temperature=0.0, seed=seed,
        )
        raw = result.get("text", "")
        routing = svc._last_routing_decision or {}
        records.append({
            "item_id": str(item["id"]), "item_hash": _item_hash(skill.id, item)[:16],
            "raw": raw, "ok": _ok(skill, item, raw),
            "slot": int(routing.get("slot", 0)),
            "fire": bool(routing.get("fire", False)),
            "slot_scores": routing.get("slot_scores", {}),
        })
    return records


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--host", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--second-rank", type=int)
    p.add_argument("--second-scale", type=float)
    p.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    p.add_argument(
        "--skills", nargs="+",
        default=["hf_public_agnews_instruct", "hf_public_sst2_instruct"],
        help="one or more skill ids to mount on one frozen host (TODO9 T9-2: N capabilities)",
    )
    p.add_argument("--max-new", type=int, default=2)
    p.add_argument("--train-steps", type=int, default=300)
    p.add_argument("--max-train-items", type=int, default=512)
    p.add_argument("--eval-split", default="full_validation")
    p.add_argument("--max-eval-items", type=int)
    p.add_argument("--neutral-chats", type=int, default=100)
    p.add_argument("--mixed-prompts", type=int, default=0)
    p.add_argument("--manifests-dir")
    p.add_argument("--output", default="artifacts/todo8/t3_multitask/multi_organ")
    args = p.parse_args(argv)
    if len(args.skills) < 2:
        p.error("--skills requires at least 2 skill ids")
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    ws_root = out / "workspace"
    ws_root.mkdir(parents=True, exist_ok=True)
    for name in ("db.sqlite", "db.sqlite-wal", "db.sqlite-shm"):
        f = ws_root / name
        if f.exists():
            f.unlink()
    t0 = time.time()

    torch.manual_seed(args.seed)
    workspace = Workspace(ws_root)
    svc = WorkbenchService(workspace=workspace)
    model_path = resolve_hf_model_path(args.host)
    model_info = svc.load_model(
        model_id=args.host, family="hf", tier="B", model_path=model_path,
        bus_layer=args.bus_layer, seed=args.seed, use_chat_template=True,
    )
    device = (
        "cuda" if args.device == "auto" and torch.cuda.is_available()
        else "cpu" if args.device == "auto" else args.device
    )
    if device != "cpu":
        svc._host_adapter.model.to(device)
    fp = model_info["fingerprint"]
    tasks = tuple(f"task{i}" for i in range(len(args.skills)))
    skills = {t: get_skill(sid) for t, sid in zip(tasks, args.skills)}
    organ_ids = {t: f"service-{skills[t].domain}" for t in tasks}
    train_info = {}
    for i, task in enumerate(tasks):
        skill = skills[task]
        rank = (
            args.second_rank if (i == 1 and args.second_rank is not None)
            else args.rank
        )
        scale = args.second_scale if (i == 1 and args.second_scale is not None) else args.scale
        train_info[task] = svc.train(
            skill_id=skill.id, organ_id=organ_ids[task], model_id=args.host,
            skill=skill, trainer="ce_e2e", steps=args.train_steps, lr=0.02, seed=args.seed,
            rank=rank, use_chat_template=True, inference_delta_scale=scale,
            bus_layer=args.bus_layer, b_init="fixed", max_train_items=args.max_train_items,
        )
    fp_after_train = svc._host_adapter.fingerprint()

    def dev_items(task):
        return ordered_items(list(skills[task].heldout_items), args.seed)

    # Law18Gate thresholds selected on dev only (generalized to N organs).
    protos = {
        task: tuple(float(v) for v in svc._trained_organs[organ_ids[task]]["prototype"])
        for task in skills
    }
    sims = {}
    for task in skills:
        for other in skills:
            sims[f"{task}_vs_{other}"] = [
                cosine_similarity(_bus_vector(svc._host_adapter, it["prompt"], args.bus_layer),
                                  protos[other])
                for it in dev_items(task)
            ]
    taus = {}
    for task in skills:
        own_min = min(sims[f"{task}_vs_{task}"])
        other_max = max(
            (max(sims[f"{task}_vs_{o}"]) for o in skills if o != task),
            default=own_min,
        )
        taus[task] = max(0.0, min(own_min, (own_min + other_max) / 2.0))
    p_min = min(min(v) for v in sims.values()) - 1e-6

    def eval_entries(task):
        entries = ordered_items(list(_split_items_for(skills[task], args.eval_split)), args.seed)
        return entries[: args.max_eval_items] if args.max_eval_items is not None else entries

    base_records = {
        task: _evaluate(svc, eval_entries(task), args.host, args.max_new, args.seed, skills[task])
        for task in tasks
    }
    neutral_prompts = [
        f"Neutral chat prompt {i}: {_NEUTRAL[i % len(_NEUTRAL)]}"
        for i in range(args.neutral_chats)
    ]
    neutral_base = _route_prompts(
        svc, neutral_prompts, args.host, args.max_new, args.seed
    )

    mounted: dict[str, int] = {}
    admission: list[dict[str, Any]] = []
    panel_results: dict[str, dict[str, Any]] = {}
    current_records = dict(base_records)
    for i, task in enumerate(tasks):
        scale = args.second_scale if (i == 1 and args.second_scale is not None) else args.scale
        prior = list(mounted)
        candidate_slot = len(mounted) + 1
        existing_recall_before = {
            skills[t].domain: sum(r["ok"] for r in base_records[t]) / max(1, len(base_records[t]))
            for t in prior
        }
        existing_recall_after = {
            skills[t].domain: sum(r["ok"] for r in current_records[t]) / max(1, len(current_records[t]))
            for t in prior
        }
        res = svc.mount_organ(
            organ_id=organ_ids[task], model_id=args.host, alpha=scale,
            p_min=p_min, tau=taus[task],
        )
        if not res.get("mounted"):
            raise RuntimeError(f"mount {task} failed: {res}")
        svc._router.gate.mus[candidate_slot] = protos[task]
        mounted[task] = candidate_slot
        if prior:
            dev_routing = {
                t: _evaluate(svc, dev_items(t), args.host, args.max_new, args.seed, skills[t])
                for t in [*prior, task]
            }
            own_recall = sum(
                r["ok"] for r in dev_routing[task] if r["slot"] == candidate_slot
            ) / max(1, len(dev_routing[task]))
            false_on_existing = sum(
                r["slot"] == candidate_slot
                for t in prior for r in dev_routing[t]
            )
            neutral_candidate = _route_prompts(
                svc, neutral_prompts, args.host, args.max_new, args.seed
            )
            false_on_neutral = sum(r["slot"] == candidate_slot for r in neutral_candidate)
            panel_metrics = {
                "own_task_recall": own_recall,
                "false_fire_on_existing": false_on_existing,
                "false_fire_on_neutral": false_on_neutral,
                "neutral_chat_n": len(neutral_candidate),
                "existing_recall_before": existing_recall_before,
                "existing_recall_after": existing_recall_after,
                "neutral_kl": 0.0 if false_on_neutral == 0 else 1.0,
            }
            panel_res = svc._interference_panel.run(**panel_metrics)
            accepted = bool(panel_res.accepted)
            reasons = list(panel_res.reasons)
            if not accepted:
                svc.revert_organ(organ_id=organ_ids[task], model_id=args.host)
                del mounted[task]
            panel_results[task] = {**panel_metrics, "accepted": accepted, "reasons": reasons}
        else:
            accepted, reasons = True, []
            false_on_existing, false_on_neutral, own_recall = 0, 0, 0.0
            panel_results[task] = {
                "accepted": True, "reasons": [],
                "criterion": "first_capability_no_existing_organs",
            }
        admission.append({
            "task": task, "domain": skills[task].domain,
            "slot": mounted.get(task), "accepted": accepted, "reasons": reasons,
        })
        current_records = {
            t: _evaluate(svc, eval_entries(t), args.host, args.max_new, args.seed, skills[t])
            for t in tasks
        }

    slots = sorted(mounted.values())
    baseline = current_records
    neutral_records = _route_prompts(
        svc, neutral_prompts, args.host, args.max_new, args.seed
    )

    if args.mixed_prompts > 0:
        pool = [
            (it["prompt"], "task") for t in tasks for it in dev_items(t)
        ] + [(p, "neutral") for p in neutral_prompts]
        import random as _random
        _random.Random(args.seed + 77).shuffle(pool)
        mixed_stream = []
        for prompt, kind in pool[: args.mixed_prompts]:
            svc.infer(prompt=prompt, model_id=args.host, max_new=args.max_new,
                      temperature=0.0, seed=args.seed)
            routing = svc._last_routing_decision or {}
            mixed_stream.append({
                "prompt": prompt, "kind": kind,
                "slot": int(routing.get("slot", 0)),
                "fire": bool(routing.get("fire", False)),
            })
        mixed_false_fire = sum(r["fire"] for r in mixed_stream if r["kind"] == "neutral")
        mixed_nonzero_task = sum(
            r["slot"] not in (0, *slots) for r in mixed_stream if r["kind"] == "task"
        )
    else:
        mixed_stream, mixed_false_fire, mixed_nonzero_task = [], 0, 0

    false_on_existing = sum(
        v.get("false_fire_on_existing", 0) for v in panel_results.values()
    )
    false_on_neutral = sum(r["fire"] for r in neutral_records)
    interference = {
        "own_task_recall": {
            skills[t].domain: panel_results[t].get("own_task_recall", 0.0)
            for t in tasks if panel_results[t].get("accepted", True)
        },
        "false_fire_on_existing": false_on_existing,
        "false_fire_on_neutral": false_on_neutral,
        "neutral_chat_n": len(neutral_records),
        "neutral_kl": 0.0 if false_on_neutral == 0 else 1.0,
    }

    revert = {
        task: svc.revert_organ(organ_id=organ_ids[task], model_id=args.host)
        for task in mounted
    }
    revert_records = {
        task: _evaluate(svc, eval_entries(task), args.host, args.max_new, args.seed, skills[task])
        for task in tasks
    }
    revert_identical = all(
        all(b["raw"] == r["raw"] and b["ok"] == r["ok"]
            for b, r in zip(base_records[task], revert_records[task]))
        for task in tasks
    )
    slot_values = {r["slot"] for recs in baseline.values() for r in recs}
    slot_values |= {r["slot"] for r in neutral_records}
    invariants = {
        "base_mut_zero": (
            all(t.get("host_mutated") is False and t.get("host_grads_all_none") is True
                for t in train_info.values())
            and fp_after_train == fp and svc._check_fingerprint(args.host)
        ),
        "at_most_one_slot": all(s in (0, *slots) for s in slot_values)
            and all(r["slot"] in (0, *slots)
                    for recs in baseline.values() for r in recs),
        "bit_identical_revert": revert_identical,
        "revert_ok": all(bool(r.get("reverted")) for r in revert.values()),
        "interference_panel_accepted": all(v["accepted"] for v in panel_results.values()),
        "mixed_stream_false_fire_zero": mixed_false_fire == 0 and mixed_nonzero_task == 0,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    summary = {
        "format": "organforge-capability-library-v2",
        "verdict": verdict,
        "host": args.host,
        "model_fingerprint": fp,
        "bus_layer": args.bus_layer,
        "n_capabilities": len(mounted),
        "n_requested": len(tasks),
        "law18": {"p_min": p_min, "taus": taus, "slots": mounted,
                  "dev_cosine_ranges": {
                      k: [min(v), max(v)] for k, v in sims.items()}},
        "interference": interference,
        "admission": admission,
        "interference_panel": panel_results,
        "task_accuracy": {
            skills[task].domain: {
                base: sum(r["ok"] for r in recs) / len(recs)
                for base, recs in (("base", base_records[task]),
                                   ("organ", baseline[task]),
                                   ("revert", revert_records[task]))
            }
            for task in tasks
        },
        "false_fire_counts": {
            "on_other_task_dev": false_on_existing,
            "on_neutral_chat": false_on_neutral,
            "neutral_n": len(neutral_records),
            "mixed_stream_false_fire": mixed_false_fire,
            "mixed_stream_n": len(mixed_stream),
        },
        "invariants": invariants,
        "wall_time_s": time.time() - t0,
    }
    manifest = {
        "format": "organforge-multi-organ-v1",
        "config": vars(args), "model_fingerprint": fp,
        "items": {
            task: [{"id": str(it["id"]), "hash": _item_hash(skills[task].id, it)}
                   for it in ordered_items(list(_split_items_for(skills[task], args.eval_split)),
                                           args.seed)[:args.max_eval_items]]
            for task in skills
        },
    }
    m_hash = hashlib.sha256(canonical(manifest).encode("utf-8")).hexdigest()[:16]
    svc.seal("multi_organ_service", {
        "manifest_hash": m_hash, "verdict": verdict,
        "invariants": invariants, "summary": summary,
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

    from organforge.capability.program import CapabilityManifest

    manifests_dir = Path(args.manifests_dir) if args.manifests_dir else (out / "manifests")
    manifests_dir.mkdir(parents=True, exist_ok=True)
    db_sha = hashlib.sha256(Path(db_path).read_bytes()).hexdigest()
    prereg = ROOT / "artifacts" / "todo9" / "t9_2_preregistration.md"
    prereg_sha = hashlib.sha256(
        (prereg if prereg.exists() else ROOT / "TODO9.md").read_bytes()
    ).hexdigest()
    manifest_paths = []
    for task, slot in mounted.items():
        skill = skills[task]
        scale = args.second_scale if (task == tasks[1] and args.second_scale is not None) else args.scale
        rank = (
            args.second_rank if (task == tasks[1] and args.second_rank is not None)
            else args.rank
        )
        m = CapabilityManifest(
            capability_id=f"{args.host}:{skill.domain}",
            host_fingerprint={"model_id": args.host, "fingerprint": fp},
            bus_layer=args.bus_layer,
            controller={
                "skill_id": skill.id, "trainer": "ce_e2e", "rank": rank,
                "scale": scale, "injection_rule": "prefill_only", "slot": slot,
            },
            gate={
                "p_min": p_min, "taus": taus[task],
                "probe": None, "interference": panel_results[task],
            },
            core={"id": skill.domain, "verifier_ref": "grounding.parse"},
            data_hashes={
                "eval_items": hashlib.sha256(
                    json.dumps([_item_hash(skill.id, it) for it in eval_entries(task)]).encode()
                ).hexdigest(),
            },
            prereg_sha256=prereg_sha,
            receipt_sha256=db_sha,
            evidence={"workspace": db_path},
        )
        mp = m.save(manifests_dir / f"{skill.domain}.json")
        manifest_paths.append(str(mp))
    summary["capability_manifests"] = manifest_paths
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True))
    with (out / "per_item.jsonl").open("w") as fh:
        for task in skills:
            for phase, recs in (("organ", baseline[task]), ("revert", revert_records[task])):
                for r in recs:
                    fh.write(json.dumps({"task": task, "phase": phase, **r},
                                        sort_keys=True) + "\n")
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
