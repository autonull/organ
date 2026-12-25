#!/usr/bin/env python3
"""Eight-skill frozen-host library demo: additive skills, zero forgetting, revert."""
from __future__ import annotations
import argparse, hashlib, json, re, sqlite3, sys, time
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch
from organforge.adapters.hf import HFAdapter
from organforge.bus.schemas import Receipt, canonical
from organforge.eval.panel import PerItemDiagnostic, categorize_failure
from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import store_receipt
from organforge.evidence.stats import paired_binary_stats
from organforge.evidence.verify import verify_bundle
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.experiments.runner import (
    ExperimentConfig, SeedConfig, build_training_dataset, get_skill, manifest_hash,
    ordered_items, resolve_hf_model_path, _item_hash,
)
from organforge.grounding.exact_parser import CoreInput, ExactParserGrounding
from organforge.train.socket_train import TorchSocket, train_socket, zero_init_socket_is_noop

PAIRS = [
    ("A", "B"), ("B", "A"), ("C", "D"), ("D", "C"),
    ("E", "F"), ("F", "E"), ("G", "H"), ("H", "G"),
    ("I", "J"), ("J", "I"), ("K", "L"), ("L", "K"),
    ("M", "N"), ("N", "M"), ("O", "P"), ("P", "O"),
]


def _make_parser(labels):
    pat = f"(?<![A-Za-z])([{''.join(labels)}])(?![A-Za-z])"
    def parse(text):
        m = re.search(pat, text)
        return CoreInput(fields={"answer": m.group(1)}) if m else None
    return parse


def make_task(base_skill, idx, n_train=64, n_eval=8):
    a_lbl, o_lbl = PAIRS[idx]
    prefix = f"Task {idx + 1}."
    labels = (a_lbl, o_lbl)
    parse = _make_parser(labels)
    ground = ExactParserGrounding(mode="exact_parser", parser_ref=parse,
        fixtures=[(a_lbl, CoreInput(fields={"answer": a_lbl}))], floor=0.9)
    def prompt(w):
        return (f"{prefix} Word: {w}. If it is an animal answer {a_lbl}; "
                f"if it is an object answer {o_lbl}. Answer with one letter.")
    train_pool = base_skill.train_items[:n_train]
    animals = [it for it in base_skill.heldout_items if it["category"] == "animal"][:n_eval//2]
    objects = [it for it in base_skill.heldout_items if it["category"] == "object"][:n_eval//2]
    train = [{"id": f"task{idx}-tr-{i}", "word": it["word"], "category": it["category"],
              "prompt": prompt(it["word"]),
              "answer": a_lbl if it["category"] == "animal" else o_lbl}
             for i, it in enumerate(train_pool)]
    ev = [{"id": f"task{idx}-ev-{i}", "word": it["word"], "category": it["category"],
           "prompt": prompt(it["word"]),
           "answer": a_lbl if it["category"] == "animal" else o_lbl}
          for i, it in enumerate(animals + objects)]
    return SimpleNamespace(id=f"Task {idx+1}.", labels=labels, train_items=train,
                           heldout_items=ev, grounding=ground)


def _record(item, skill, raw, ok, cfg, condition, fp, cfg_hash):
    parsed = skill.grounding.parse(raw)
    ans = parsed.fields.get("answer", "") if parsed else ""
    return PerItemDiagnostic(
        item_id=item["id"], item_hash=_item_hash(skill.id, item)[:16], family=skill.id,
        category=item["category"], seed=cfg.seeds.generation_seed, condition=condition,
        model_fingerprint=fp, prompt_hash=hashlib.sha256(item["prompt"].encode()).hexdigest()[:16],
        config_hash=cfg_hash, raw_completion=raw, parsed_answer=ans, grader_result=ok,
        grader_name="exact_match", failure_category=categorize_failure(raw, ans, ok, str(item["answer"])),
        token_counts={"input": len(item["prompt"].split()), "output": 0},
        latency_s=0.0, cost={"library_demo": True})


def eval_mixed(adapter, cfg, entries, fp, cfg_hash, hooks=None, condition="base"):
    recs = []
    for item, skill, sid in entries:
        if hooks is not None:
            for h in hooks.values():
                h.set_active(False); h.reset()
            hooks[sid].set_active(True)
        toks = list(adapter.generate(item["prompt"], {
            "max_new": cfg.max_new, "temperature": 0.0,
            "seed": cfg.seeds.generation_seed, "use_chat_template": cfg.use_chat_template}))
        raw = "".join(toks)
        parsed = skill.grounding.parse(raw)
        ans = parsed.fields.get("answer", "") if parsed else ""
        ok = ans.strip().lower() == str(item["answer"]).strip().lower()
        rec = _record(item, skill, raw, ok, cfg, condition, fp, cfg_hash)
        rec = PerItemDiagnostic(**{**rec.to_dict(), "token_counts": {"input": len(item["prompt"].split()), "output": len(toks)}})
        recs.append(rec)
    return recs


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--num-skills", type=int, default=8)
    p.add_argument("--train-steps", type=int, default=50)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--scale", type=float, default=1000.0)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--per-task-items", type=int, default=8)
    p.add_argument("--max-new", type=int, default=2)
    p.add_argument("--config-version", default="v1")
    p.add_argument("--output", required=True)
    args = p.parse_args(argv)
    cfg = ExperimentConfig(model_id=args.model_id, model_path=args.model_id, skill_id="skill_library",
        bus_layer=args.bus_layer, train_steps=args.train_steps, lr=0.01, rank=args.rank,
        max_new=args.max_new, use_chat_template=True, parse_completion_only=True,
        inference_delta_scale=args.scale, trainer="batched", seeds=SeedConfig(
            model_init_seed=args.seed, socket_init_seed=args.seed,
            dataset_order_seed=args.seed, generation_seed=args.seed, sham_seed=args.seed+1),
        conditions=("base", "organ"))
    t0 = time.time()
    torch.manual_seed(args.seed)
    adapter = HFAdapter.from_pretrained(args.model_id, resolve_hf_model_path(args.model_id),
                                        bus_layer=args.bus_layer, seed=args.seed)
    adapter.set_chat_template(True); adapter.freeze(); wrapper = adapter.model; fp = adapter.fingerprint()
    base_skill = get_skill("hf_semantic_label_instruct")
    tasks = [make_task(base_skill, i, n_eval=args.per_task_items) for i in range(args.num_skills)]
    sockets, train = {}, {}
    for task in tasks:
        ds, _ = build_training_dataset(wrapper, adapter, task, args.bus_layer, True, 2.0, args.seed, None)
        torch.manual_seed(args.seed)
        sock = TorchSocket(adapter.d_model, args.rank)
        zero_ok = zero_init_socket_is_noop(sock, ds[0][0])
        tr = train_socket(wrapper, sock, ds, steps=args.train_steps, lr=0.01, seed=args.seed)
        sockets[task.id] = sock
        train[task.id] = {"host_mutated": tr.host_mutated, "host_grads_all_none": tr.host_grads_all_none,
                          "socket_grad_nonzero": tr.socket_grad_nonzero, "loss": tr.loss,
                          "zero_init_noop": zero_ok, "fingerprint_ok": adapter.fingerprint() == fp}
    fp_after = adapter.fingerprint()
    cfg_hash = hashlib.sha256(canonical(cfg.to_dict()).encode()).hexdigest()[:16]
    entries = [(it, task, task.id) for task in tasks for it in ordered_items(task.heldout_items, args.seed)]
    base_recs = eval_mixed(adapter, cfg, entries, fp, cfg_hash, None, "base")
    hooks = {t.id: OrganHook(sockets[t.id], scale=args.scale, rule="prefill_only", active=False) for t in tasks}
    handles = [register_organ_hook(adapter, args.bus_layer, h) for h in hooks.values()]
    try:
        routed_recs = eval_mixed(adapter, cfg, entries, fp, cfg_hash, hooks, "routed")
    finally:
        for h in handles: h.remove()
    revert_recs = eval_mixed(adapter, cfg, entries, fp, cfg_hash, None, "revert")
    revert_identical = all(b.raw_completion == r.raw_completion for b, r in zip(base_recs, revert_recs))
    def acc(recs, fam=None):
        rr = [r for r in recs if fam is None or r.family == fam]
        return sum(r.grader_result for r in rr) / len(rr) if rr else 0.0
    base_map = {r.item_id: r.grader_result for r in base_recs}
    per_task = {}
    for t in tasks:
        rr = [r for r in routed_recs if r.family == t.id]
        per_task[t.id] = {"base": acc(base_recs, t.id), "routed": acc(routed_recs, t.id),
            "paired": paired_binary_stats([base_map[r.item_id] for r in rr], [r.grader_result for r in rr], alpha=0.05)}
    inj = {sid: asdict(h.stats) for sid, h in hooks.items()}
    total_inj = sum(v["injections"] for v in inj.values())
    per_hook_ok = all(v["injections"] == args.per_task_items for v in inj.values())
    params_per = 2 * adapter.d_model * args.rank
    total_params = params_per * len(tasks)
    invariants = {
        "base_mut_zero": all(t["host_mutated"] is False and t["host_grads_all_none"] and t["fingerprint_ok"] for t in train.values())
                           and fp_after == fp and adapter.fingerprint() == fp,
        "gradient_isolation": all(t["socket_grad_nonzero"] for t in train.values()),
        "zero_init_noop": all(t["zero_init_noop"] for t in train.values()),
        "at_most_one_fires_per_request": total_inj == len(entries) and per_hook_ok,
        "bit_identical_revert": revert_identical,
    }
    inv_ok = all(invariants.values())
    overall_lift = acc(routed_recs) - acc(base_recs)
    no_degradation = all(per_task[t.id]["routed"] >= per_task[t.id]["base"] for t in tasks)
    lifted = overall_lift >= 0.25 and no_degradation
    verdict = "PASS" if inv_ok and lifted else ("HOLD" if inv_ok else "FAIL")
    out = Path(args.output); out.mkdir(parents=True, exist_ok=True)
    manifest = {"format": "organforge-skill-library-v1",
        "config_version": args.config_version, "model_id": args.model_id,
        "model_fingerprint": fp, "bus_layer": args.bus_layer, "seed": args.seed,
        "seeds": cfg.seeds.to_dict(), "config": cfg.to_dict(),
        "skills": [t.id for t in tasks],
        "labels": {t.id: list(t.labels) for t in tasks},
        "items": [{"id": it["id"], "task": task.id, "hash": _item_hash(task.id, it)} for it, task, _ in entries],
        "injection": "prefill_only_at_most_one_active_hook_per_request"}
    mhash = manifest_hash(manifest)
    summary = {"manifest_hash": mhash, "config_version": args.config_version,
        "verdict": verdict, "num_skills": len(tasks),
        "base_accuracy": acc(base_recs), "routed_accuracy": acc(routed_recs),
        "per_task": per_task, "injection_stats": inj, "invariants": invariants,
        "train": train, "params_per_socket": params_per, "total_socket_params": total_params,
        "host_params": adapter.n_params, "socket_param_fraction": round(total_params / adapter.n_params, 8),
        "revert_bit_identical": revert_identical, "wall_time_s": time.time() - t0}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    with (out / "per_item.jsonl").open("w") as f:
        for rec in base_recs + routed_recs + revert_recs:
            f.write(json.dumps(rec.to_dict(), sort_keys=True) + "\n")
    db = out / "run.db"
    with EventLog.open(str(db), recover=True) as log:
        seq = log.append("skill_library", {"manifest_hash": mhash, "verdict": verdict,
                                           "routed_accuracy": acc(routed_recs), "num_skills": len(tasks)})
    receipt = Receipt(manifest_hash=mhash, verdict=verdict, holm_adjusted_p=None,
        i0_report=invariants, void=False,
        metrics={"base_accuracy": acc(base_recs), "routed_accuracy": acc(routed_recs),
                 "num_skills": len(tasks), "per_task": per_task},
        cost={"wall_time_s": summary["wall_time_s"], "total_socket_params": total_params},
        event_id=f"library-{seq}").seal()
    conn = sqlite3.connect(str(db))
    try: store_receipt(conn, f"library-{seq}", receipt)
    finally: conn.close()
    verify_bundle(str(db))
    summary["receipt_sha256"] = receipt.sha256; summary["receipt_verified"] = True
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True))
    print(json.dumps({k: summary[k] for k in ("verdict","num_skills","base_accuracy","routed_accuracy",
        "socket_param_fraction","revert_bit_identical","invariants","wall_time_s","receipt_verified")}, indent=2))
    for t in tasks:
        print(t.id, per_task[t.id]["base"], "->", per_task[t.id]["routed"],
              "p", per_task[t.id]["paired"]["mcnemar_exact_p"])
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
