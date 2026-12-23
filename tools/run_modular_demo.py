#!/usr/bin/env python3
"""Conservative multi-organ composition demo (TODO5 milestone).

Trains two skills on one frozen host, mounts both hooks, routes at most one
per request, and verifies bit-identical revert after unmounting.
"""
from __future__ import annotations
import argparse, hashlib, json, sqlite3, sys, time
from dataclasses import asdict
from pathlib import Path
from types import SimpleNamespace
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import torch

from organforge.adapters.hf import HFAdapter
from organforge.bus.schemas import Receipt, canonical
from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import store_receipt
from organforge.evidence.stats import paired_binary_stats
from organforge.evidence.verify import verify_bundle
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.experiments.runner import (
    ExperimentConfig, SeedConfig, build_training_dataset, evaluate_condition,
    get_skill, manifest_hash, ordered_items, resolve_hf_model_path, _item_hash,
)
from organforge.eval.panel import PerItemDiagnostic, categorize_failure
from organforge.grounding.exact_parser import CoreInput, ExactParserGrounding
from organforge.train.socket_train import TorchSocket, host_fingerprint, train_socket, zero_init_socket_is_noop


def _parser(text: str):
    import re
    m = re.search(r"(?<![A-Za-z])([AB])(?![A-Za-z])", text)
    return CoreInput(fields={"answer": m.group(1)}) if m else None


def make_skills(base_skill):
    ground = ExactParserGrounding(mode="exact_parser", parser_ref=_parser,
        fixtures=[("A", CoreInput(fields={"answer": "A"})), ("B", CoreInput(fields={"answer": "B"}))], floor=0.9)
    def build(prefix, reverse):
        def label(cat):
            return ("B" if cat == "animal" else "A") if reverse else ("A" if cat == "animal" else "B")
        def prompt(w, cat):
            a, b = ("B", "A") if reverse else ("A", "B")
            return f"{prefix} Word: {w}. If it is an animal answer {a}; if it is an object answer {b}. Answer with one letter."
        train = [{"id": f"{prefix}-tr-{i}", "word": it["word"], "category": it["category"],
                  "prompt": prompt(it["word"], it["category"]), "answer": label(it["category"])}
                 for i, it in enumerate(base_skill.train_items)]
        held = [{"id": f"{prefix}-held-{i}", "word": it["word"], "category": it["category"],
                 "prompt": prompt(it["word"], it["category"]), "answer": label(it["category"])}
                for i, it in enumerate(base_skill.heldout_items)]
        ood = [{"id": f"{prefix}-ood-{i}", "word": it["word"], "category": it["category"],
                "prompt": prompt(it["word"], it["category"]), "answer": label(it["category"])}
               for i, it in enumerate(base_skill.ood_items)]
        return SimpleNamespace(id=prefix, train_items=train, heldout_items=held, ood_items=ood, grounding=ground)
    return build("Task ALPHA.", False), build("Task BETA.", True)


def _make_record(item, skill, raw, ok, cfg, condition, fp, cfg_hash, tokens_n):
    prompt = item["prompt"]
    parsed = skill.grounding.parse(raw)
    parsed_answer = parsed.fields.get("answer", "") if parsed else ""
    expected = str(item["answer"])
    return PerItemDiagnostic(
        item_id=item["id"], item_hash=_item_hash(skill.id, item)[:16], family=skill.id,
        category=item.get("category", skill.id), seed=cfg.seeds.generation_seed,
        condition=condition, model_fingerprint=fp,
        prompt_hash=hashlib.sha256(prompt.encode()).hexdigest()[:16],
        config_hash=cfg_hash, raw_completion=raw, parsed_answer=parsed_answer,
        grader_result=ok, grader_name="exact_match",
        failure_category=categorize_failure(raw, parsed_answer, ok, expected),
        token_counts={"input": len(adapter_ids(prompt, cfg)), "output": tokens_n},
        latency_s=0.0, cost={"demo": True},
    )


def adapter_ids(prompt, cfg):
    return list(range(len(prompt.split())))


def evaluate_mixed(adapter, cfg, entries, fp, cfg_hash, hooks=None, condition="routed"):
    records = []
    for item, skill, hook in entries:
        if hooks is not None:
            for h in hooks.values():
                h.set_active(False)
                h.reset()
            hook.set_active(True)
        tokens = list(adapter.generate(item["prompt"], {
            "max_new": cfg.max_new, "temperature": 0.0,
            "seed": cfg.seeds.generation_seed, "use_chat_template": cfg.use_chat_template}))
        raw = "".join(tokens)
        parsed = skill.grounding.parse(raw)
        ans = parsed.fields.get("answer", "") if parsed else ""
        ok = ans.strip().lower() == str(item["answer"]).strip().lower()
        records.append(_make_record(item, skill, raw, ok, cfg, condition, fp, cfg_hash, len(tokens)))
    return records


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--max-new", type=int, default=4)
    p.add_argument("--train-steps", type=int, default=50)
    p.add_argument("--scale", type=float, default=1000.0)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--per-task-items", type=int, default=16)
    p.add_argument("--output", required=True)
    args = p.parse_args(argv)
    cfg = ExperimentConfig(
        model_id=args.model_id, model_path=args.model_id, skill_id="modular_demo",
        bus_layer=args.bus_layer, train_steps=args.train_steps, lr=0.01, rank=8,
        max_new=args.max_new, use_chat_template=True, parse_completion_only=True,
        inference_delta_scale=args.scale, trainer="batched", seeds=SeedConfig(
            model_init_seed=args.seed, socket_init_seed=args.seed,
            dataset_order_seed=args.seed, generation_seed=args.seed, sham_seed=args.seed+1),
        conditions=("base", "organ"),
    )
    t0 = time.time()
    torch.manual_seed(args.seed)
    adapter = HFAdapter.from_pretrained(args.model_id, resolve_hf_model_path(args.model_id),
                                        bus_layer=args.bus_layer, seed=args.seed)
    adapter.set_chat_template(True); adapter.freeze()
    wrapper = adapter.model; fp = adapter.fingerprint()
    base_skill = get_skill("hf_semantic_label_instruct")
    s1, s2 = make_skills(base_skill)
    skills = {s1.id: s1, s2.id: s2}

    sockets, train_summary = {}, {}
    for sid, skill in skills.items():
        ds, _ = build_training_dataset(wrapper, adapter, skill, args.bus_layer, True, 2.0, args.seed, None)
        torch.manual_seed(args.seed)
        sock = TorchSocket(adapter.d_model, 8)
        zero_ok = zero_init_socket_is_noop(sock, ds[0][0])
        tr = train_socket(wrapper, sock, ds, steps=args.train_steps, lr=0.01, seed=args.seed)
        sockets[sid] = sock
        train_summary[sid] = {"host_mutated": tr.host_mutated, "host_grads_all_none": tr.host_grads_all_none,
                              "socket_grad_nonzero": tr.socket_grad_nonzero, "loss": tr.loss,
                              "zero_init_noop": zero_ok, "fingerprint_ok": adapter.fingerprint() == fp}
    fp_after_train = adapter.fingerprint()
    cfg_hash = hashlib.sha256(canonical(cfg.to_dict()).encode()).hexdigest()[:16]
    entries = ([(it, s1, None) for it in ordered_items(s1.heldout_items, args.seed)[:args.per_task_items]]
               + [(it, s2, None) for it in ordered_items(s2.heldout_items, args.seed)[:args.per_task_items]])
    base_records = evaluate_mixed(adapter, cfg, entries, fp, cfg_hash, hooks=None, condition="base")
    hooks = {sid: OrganHook(sockets[sid], scale=args.scale, rule="prefill_only", active=False) for sid in skills}
    handles = [register_organ_hook(adapter, args.bus_layer, h) for h in hooks.values()]
    routed_entries = [(it, skill, hooks[skill.id]) for it, skill, _ in entries]
    try:
        routed_records = evaluate_mixed(adapter, cfg, routed_entries, fp, cfg_hash, hooks=hooks, condition="routed")
    finally:
        for h in handles:
            h.remove()
    revert_records = evaluate_mixed(adapter, cfg, entries, fp, cfg_hash, hooks=None, condition="revert")
    revert_identical = all(
        b.raw_completion == r.raw_completion and b.parsed_answer == r.parsed_answer and b.grader_result == r.grader_result
        for b, r in zip(base_records, revert_records)
    )
    def acc(recs, task=None):
        rr = [r for r in recs if task is None or r.family == task]
        return sum(r.grader_result for r in rr) / len(rr) if rr else 0.0
    base_by_id = {r.item_id: r.grader_result for r in base_records}
    paired = {}
    for task in skills:
        rr = [r for r in routed_records if r.family == task]
        paired[task] = paired_binary_stats(
            [base_by_id[r.item_id] for r in rr], [r.grader_result for r in rr], alpha=0.05)
    injections = {sid: asdict(h.stats) for sid, h in hooks.items()}
    total_injections = sum(v["injections"] for v in injections.values())
    expected_total = len(entries)
    per_hook_ok = all(injections[s.id]["injections"] == args.per_task_items for s in skills.values())
    invariants = {
        "base_mut_zero": all(t["host_mutated"] is False and t["host_grads_all_none"] for t in train_summary.values())
                           and fp_after_train == fp and adapter.fingerprint() == fp,
        "gradient_isolation": all(t["socket_grad_nonzero"] for t in train_summary.values()),
        "zero_init_noop": all(t["zero_init_noop"] for t in train_summary.values()),
        "at_most_one_fires_per_request": total_injections == expected_total and per_hook_ok,
        "bit_identical_revert": revert_identical,
    }
    invariants_ok = all(invariants.values())
    improves = all(acc(routed_records, s.id) > acc(base_records, s.id) for s in skills.values())
    verdict = "PASS" if invariants_ok and improves else ("HOLD" if invariants_ok else "FAIL")
    out = Path(args.output); out.mkdir(parents=True, exist_ok=True)
    manifest = {
        "format": "organforge-modular-demo-v1", "model_id": args.model_id,
        "model_fingerprint": fp, "bus_layer": args.bus_layer, "seed": args.seed,
        "seeds": cfg.seeds.to_dict(), "config": cfg.to_dict(),
        "skills": [s.id for s in skills.values()],
        "items": [{"id": it["id"], "task": skill.id, "hash": _item_hash(skill.id, it)} for it, skill, _ in entries],
        "injection": "prefill_only_at_most_one_active_hook_per_request",
    }
    mhash = manifest_hash(manifest)
    summary = {
        "manifest_hash": mhash, "verdict": verdict,
        "base_accuracy": acc(base_records), "routed_accuracy": acc(routed_records),
        "per_task": {sid: {"base": acc(base_records, sid), "routed": acc(routed_records, sid),
                            "paired": paired[sid]} for sid in skills},
        "injection_stats": injections, "invariants": invariants,
        "train": train_summary, "revert_bit_identical": revert_identical,
        "wall_time_s": time.time() - t0,
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    with (out / "per_item.jsonl").open("w") as f:
        for rec in base_records + routed_records + revert_records:
            f.write(json.dumps(rec.to_dict(), sort_keys=True) + "\n")
    db = out / "run.db"
    with EventLog.open(str(db), recover=True) as log:
        seq = log.append("modular_demo", {"manifest_hash": mhash, "verdict": verdict,
                                          "routed_accuracy": acc(routed_records)})
    receipt = Receipt(manifest_hash=mhash, verdict=verdict, holm_adjusted_p=None,
                      i0_report=invariants, void=False,
                      metrics={"base_accuracy": acc(base_records), "routed_accuracy": acc(routed_records),
                               "per_task": summary["per_task"]},
                      cost={"wall_time_s": summary["wall_time_s"]}, event_id=f"modular-{seq}").seal()
    conn = sqlite3.connect(str(db))
    try: store_receipt(conn, f"modular-{seq}", receipt)
    finally: conn.close()
    verify_bundle(str(db))
    summary["receipt_sha256"] = receipt.sha256; summary["receipt_verified"] = True
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True))
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
