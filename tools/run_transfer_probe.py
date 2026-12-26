#!/usr/bin/env python3
"""Zero-shot cross-task socket transfer probe (TODO8 strategic Bet B).

Trains one canonical `ce_e2e` socket on a source public skill, then evaluates
that exact socket (no target-task training) on unrelated target skills with
base/organ/sham/null controls. Every arm seals an offline-verifiable `run.db`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import torch

from organforge.adapters.hf import HFAdapter
from organforge.bus.schemas import Receipt, canonical
from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import store_receipt
from organforge.evidence.stats import paired_binary_stats
from organforge.evidence.verify import verify_bundle
from organforge.experiments.runner import (
    ExperimentConfig,
    SeedConfig,
    _item_hash,
    _split_items_for,
    evaluate_condition,
    get_skill,
    make_sham_socket,
    ordered_items,
    resolve_hf_model_path,
)
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import TorchSocket, zero_init_socket_is_noop


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--source", default="hf_public_agnews_instruct")
    p.add_argument(
        "--targets", nargs="+",
        default=["hf_public_trec_instruct", "hf_public_dbpedia_instruct",
                 "hf_public_sst2_instruct", "hf_public_agnews_instruct"],
    )
    p.add_argument("--eval-split", default="confirmation")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--output", default="artifacts/todo8/bet_b_transfer")
    p.add_argument("--prereg-path")
    p.add_argument("--effect-floor", type=float, default=0.0)
    p.add_argument("--mcnemar-alpha", type=float)
    args = p.parse_args(argv)
    out = Path(args.output)
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    torch.manual_seed(args.seed)
    adapter = HFAdapter.from_pretrained(
        id=args.model_id, model_path=resolve_hf_model_path(args.model_id),
        bus_layer=args.bus_layer, seed=args.seed,
    )
    adapter.set_chat_template(True)
    adapter.freeze()
    adapter.model.to("cuda")
    fp = adapter.fingerprint()

    source = get_skill(args.source)
    source_items = ordered_items(list(source.train_items), args.seed)[:512]
    socket = TorchSocket(adapter.d_model, rank=8, b_init="fixed").to(
        device=next(adapter.model.parameters()).device, dtype=torch.float32
    )
    zero = TorchSocket(adapter.d_model, rank=8, b_init="fixed").to(
        device=next(adapter.model.parameters()).device
    )
    train_result = train_socket_e2e(
        wrapper=adapter.model, adapter=adapter, socket=socket,
        items=source_items, bus_layer=args.bus_layer,
        use_chat_template=True, scale=10.0, steps=300, lr=0.02,
        seed=args.seed,
    )
    sham = make_sham_socket(socket, args.seed + 1, "fixed").to(
        device=next(adapter.model.parameters()).device
    )
    if torch.cuda.is_available():
        torch.cuda.empty_cache()

    cfg = ExperimentConfig(
        model_id=args.model_id, model_path=args.model_id,
        skill_id=args.source, bus_layer=args.bus_layer,
        seeds=SeedConfig(model_init_seed=args.seed, socket_init_seed=args.seed,
                         dataset_order_seed=args.seed, generation_seed=args.seed,
                         sham_seed=args.seed + 1),
        max_new=2, use_chat_template=True, inference_delta_scale=10.0,
        eval_split=args.eval_split, parse_completion_only=True,
        trainer="ce_e2e", device="cuda", b_init="fixed",
    )
    report = {"source": args.source, "model_id": args.model_id,
              "eval_split": args.eval_split, "seed": args.seed, "targets": {}}
    for target_id in args.targets:
        target = get_skill(target_id)
        items = ordered_items(list(_split_items_for(target, args.eval_split)), args.seed)
        cfg_hash = hashlib.sha256(canonical(cfg.to_dict()).encode()).hexdigest()[:16]
        conds = {"base": None, "organ": socket, "sham": sham, "null": zero}
        records = {}
        accuracy = {}
        for cond, sock in conds.items():
            recs, acc, _ = evaluate_condition(
                adapter, target, items, cfg, cond, sock, fp, cfg_hash
            )
            records[cond] = recs
            accuracy[cond] = acc
        base_map = {r.item_id: r.grader_result for r in records["base"]}
        paired = {
            c: paired_binary_stats(
                [base_map[r.item_id] for r in records[c]],
                [r.grader_result for r in records[c]], alpha=0.01,
            )
            for c in conds if c != "base"
        }
        invariants = {
            "base_mut_zero": (
                not train_result.host_mutated
                and train_result.host_fingerprint_before == train_result.host_fingerprint_after
                and adapter.fingerprint() == fp
            ),
            "gradient_isolation": (
                train_result.host_grads_all_none and train_result.socket_grad_nonzero
            ),
            "zero_init_noop": zero_init_socket_is_noop(
                zero, torch.randn(adapter.d_model, device=zero.A.device)
            ),
            "null_equals_base": accuracy["null"] == accuracy["base"],
        }
        arm_dir = out / f"{target_id.replace('/', '_')}"
        arm_dir.mkdir(parents=True, exist_ok=True)
        manifest = {
            "format": "organforge-transfer-probe-v1",
            "source": args.source, "target": target_id,
            "model_id": args.model_id, "model_fingerprint": fp,
            "bus_layer": args.bus_layer, "eval_split": args.eval_split,
            "seed": args.seed,
            "items": [{"id": str(it["id"]), "hash": _item_hash(target_id, it)}
                      for it in items],
        }
        prereg_info = None
        if args.prereg_path:
            prereg = Path(args.prereg_path)
            prereg_info = {
                "path": str(prereg),
                "sha256": hashlib.sha256(prereg.read_bytes()).hexdigest(),
            }
        manifest["preregistration"] = prereg_info
        m_hash = hashlib.sha256(canonical(manifest).encode("utf-8")).hexdigest()[:16]
        db_path = arm_dir / "run.db"
        with EventLog.open(str(db_path), recover=True) as log:
            seq = log.append("transfer_probe", {"manifest_hash": m_hash})
        event_id = f"transfer_probe-{seq}"
        summary = {
            "accuracy": accuracy,
            "lift": {c: accuracy[c] - max(accuracy["base"], accuracy["sham"])
                     for c in ("organ", "sham", "null")},
            "paired": paired, "invariants": invariants,
            "invariants_ok": all(invariants.values()),
        }
        organ_acc = accuracy["organ"]
        gate_ok = (
            summary["invariants_ok"]
            and organ_acc - max(accuracy["base"], accuracy["sham"]) >= args.effect_floor
            and abs(accuracy["null"] - accuracy["base"]) <= 1e-9
            and accuracy["sham"] <= accuracy["base"] + 0.05
            and (
                args.mcnemar_alpha is None
                or (
                    paired["organ"]["mcnemar_exact_p"] < args.mcnemar_alpha
                    and paired["organ"]["net_corrected_items"] > 0
                )
            )
        )
        verdict = "PASS" if gate_ok else "HOLD"
        receipt = Receipt(
            manifest_hash=m_hash, verdict=verdict, holm_adjusted_p=None,
            i0_report=invariants, void=False,
            metrics={k: v for k, v in accuracy.items()},
            cost={"wall_time_s": time.time() - t0}, event_id=event_id,
        ).seal()
        conn = sqlite3.connect(str(db_path))
        try:
            store_receipt(conn, event_id, receipt)
        finally:
            conn.close()
        verify_bundle(str(db_path))
        (arm_dir / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
        with (arm_dir / "per_item.jsonl").open("w") as fh:
            for cond, recs in records.items():
                for r in recs:
                    fh.write(json.dumps({"condition": cond, **r.to_dict()}, sort_keys=True) + "\n")
        (arm_dir / "summary.json").write_text(
            json.dumps({**summary, "verdict": verdict, "manifest_hash": m_hash,
                        "preregistration": prereg_info,
                        "receipt_sha256": receipt.sha256,
                        "receipt_verified": True}, indent=2, sort_keys=True)
        )
        report["targets"][target_id] = {**summary, "verdict": verdict}
        print(target_id, {k: round(v, 4) for k, v in accuracy.items()},
              "p=", paired["organ"]["mcnemar_exact_p"], flush=True)
    report["wall_time_s"] = time.time() - t0
    (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True))
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
