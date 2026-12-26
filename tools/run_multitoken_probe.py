#!/usr/bin/env python3
"""Multi-token live-bus probe (TODO8 T4).

Trains the frozen `ce_e2e` socket once, then tests whether prefill-only
steering survives multi-token `generate()` on a real public slice:

- arm A: frozen prompt, max_new=8 (first-letter parse, completion-only)
- arm B: rationale-then-label prompt suffix, max_new=8 (last-letter parse)

Each arm evaluates base/organ/sham/null on the same frozen dev items, records
exact McNemar stats, and seals an offline-verifiable `run.db`.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import sqlite3
import sys
import time
from pathlib import Path
from typing import Any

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
    _item_hash,
    get_skill,
    make_sham_socket,
    ordered_items,
    resolve_hf_model_path,
)
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import TorchSocket, host_fingerprint


_RATIONALE_SUFFIX = (
    " First give a one-sentence reason, then end with the single letter answer."
)


def _first_letter(text: str) -> str:
    m = re.search(r"(?<![A-Za-z])([A-Da-d])(?![A-Za-z])", text)
    return m.group(1).upper() if m else ""


def _last_letter(text: str) -> str:
    hits = re.findall(r"(?<![A-Za-z])([A-Da-d])(?![A-Za-z])", text)
    return hits[-1].upper() if hits else ""


def _evaluate(
    adapter: HFAdapter, items: list[dict[str, Any]], socket: TorchSocket | None,
    scale: float, bus_layer: int, max_new: int, parser, seed: int,
) -> tuple[list[dict[str, Any]], float]:
    hook = OrganHook(socket, scale=scale, rule="prefill_only") if socket is not None else None
    handle = register_organ_hook(adapter, bus_layer, hook) if hook is not None else None
    records = []
    try:
        for it in items:
            if hook is not None:
                hook.set_active(True)
                hook.reset()
            tokens = list(adapter.generate(
                it["prompt"],
                {"max_new": max_new, "temperature": 0.0, "seed": seed,
                 "use_chat_template": True},
            ))
            raw = "".join(tokens)
            parsed = parser(raw)
            ok = parsed == str(it["answer"]).strip().upper()
            records.append({"item_id": str(it["id"]), "raw": raw,
                            "parsed": parsed, "ok": ok})
    finally:
        if handle is not None:
            handle.remove()
    acc = sum(int(r["ok"]) for r in records) / len(records) if records else 0.0
    return records, acc


def _seal(output: Path, name: str, manifest: dict[str, Any],
          records: list[dict[str, Any]], summary: dict[str, Any]) -> str:
    output.mkdir(parents=True, exist_ok=True)
    m_hash = hashlib.sha256(canonical(manifest).encode("utf-8")).hexdigest()[:16]
    verdict = "PASS" if (
        summary["invariants_ok"]
        and summary["lift"] >= 0.10
        and summary["paired"]["organ"]["mcnemar_exact_p"] < 0.01
        and summary["paired"]["organ"]["net_corrected_items"] > 0
    ) else "HOLD"
    db_path = output / "run.db"
    with EventLog.open(str(db_path), recover=True) as log:
        seq = log.append("multitoken_probe", {"manifest_hash": m_hash, "verdict": verdict})
    event_id = f"multitoken_probe-{seq}"
    receipt = Receipt(
        manifest_hash=m_hash,
        verdict=verdict,
        holm_adjusted_p=None,
        i0_report=summary["invariants"],
        void=False,
        metrics={"accuracy": summary["accuracy"], "lift": summary["lift"],
                 "n_eval_items": summary["n_eval_items"]},
        cost={"wall_time_s": summary["wall_time_s"]},
        event_id=event_id,
    ).seal()
    conn = sqlite3.connect(str(db_path))
    try:
        store_receipt(conn, event_id, receipt)
    finally:
        conn.close()
    verify_bundle(str(db_path))
    (output / "manifest.json").write_text(json.dumps(manifest, indent=2, sort_keys=True))
    with (output / "per_item.jsonl").open("w") as fh:
        for r in records:
            fh.write(json.dumps(r, sort_keys=True) + "\n")
    (output / "summary.json").write_text(
        json.dumps({**summary, "verdict": verdict, "manifest_hash": m_hash,
                    "receipt_sha256": receipt.sha256, "receipt_verified": True},
                   indent=2, sort_keys=True)
    )
    return verdict


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--skill-id", default="hf_public_agnews_instruct")
    p.add_argument("--eval-split", default="heldout")
    p.add_argument("--max-eval-items", type=int, default=128)
    p.add_argument("--max-new", type=int, default=8)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--output", default="artifacts/todo8/t4_multitoken")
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
    fp_before = adapter.fingerprint()
    skill = get_skill(args.skill_id)
    train_items = ordered_items(list(skill.train_items), args.seed)[:512]
    socket = TorchSocket(
        adapter.d_model, rank=8, b_init="fixed"
    ).to(device=next(adapter.model.parameters()).device, dtype=torch.float32)
    train_result = train_socket_e2e(
        wrapper=adapter.model, adapter=adapter, socket=socket, items=train_items,
        bus_layer=args.bus_layer, use_chat_template=True, scale=args.scale,
        steps=300, lr=0.02, seed=args.seed,
    )
    sham = make_sham_socket(socket, args.seed + 1, "fixed").to(
        device=next(adapter.model.parameters()).device
    )
    zero = TorchSocket(adapter.d_model, rank=8, b_init="fixed")

    items = ordered_items(list(getattr(skill, f"{args.eval_split}_items", skill.heldout_items)), args.seed)
    if args.max_eval_items is not None:
        items = items[: args.max_eval_items]
    plain_items = items
    rationale_items = [
        {**it, "prompt": it["prompt"].rstrip() + _RATIONALE_SUFFIX}
        for it in items
    ]
    sockets = {"base": None, "organ": socket, "sham": sham, "null": zero}
    arms = {}
    for arm_name, arm_items, parser in (
        ("plain_maxnew8", plain_items, _first_letter),
        ("rationale_maxnew8", rationale_items, _last_letter),
    ):
        cond_records = {}
        accuracy = {}
        for cond, sock in sockets.items():
            recs, acc = _evaluate(
                adapter, arm_items, sock, args.scale, args.bus_layer,
                args.max_new, parser, args.seed,
            )
            cond_records[cond] = recs
            accuracy[cond] = acc
        base_map = {r["item_id"]: r["ok"] for r in cond_records["base"]}
        paired = {
            c: paired_binary_stats(
                [base_map[r["item_id"]] for r in cond_records[c]],
                [r["ok"] for r in cond_records[c]], alpha=0.01,
            )
            for c in cond_records if c != "base"
        }
        invariants = {
            "base_mut_zero": (
                not train_result.host_mutated
                and train_result.host_fingerprint_before == train_result.host_fingerprint_after
                and adapter.fingerprint() == fp_before
            ),
            "gradient_isolation": (
                train_result.host_grads_all_none and train_result.socket_grad_nonzero
            ),
            "null_equals_base": accuracy["null"] == accuracy["base"],
        }
        summary = {
            "arm": arm_name, "max_new": args.max_new, "seed": args.seed,
            "n_eval_items": len(arm_items), "accuracy": accuracy,
            "lift": {
                c: accuracy[c] - max(accuracy["base"], accuracy["sham"])
                for c in ("organ", "sham", "null")
            },
            "paired": paired, "invariants": invariants,
            "invariants_ok": all(invariants.values()),
            "wall_time_s": time.time() - t0,
        }
        manifest = {
            "format": "organforge-multitoken-v1",
            "arm": arm_name, "model_id": args.model_id,
            "model_fingerprint": fp_before, "bus_layer": args.bus_layer,
            "skill_id": skill.id, "eval_split": args.eval_split,
            "config": vars(args),
            "items": [{"id": str(it["id"]), "hash": _item_hash(skill.id, it)}
                      for it in arm_items],
        }
        flat_records = [
            {"condition": c, **r} for c, recs in cond_records.items() for r in recs
        ]
        verdict = _seal(out / arm_name, arm_name, manifest, flat_records, summary)
        arms[arm_name] = {**summary, "verdict": verdict,
                          "bundle": str(out / arm_name / "run.db")}
        print(json.dumps(arms[arm_name], indent=2, sort_keys=True))
    (out / "report.json").write_text(json.dumps(arms, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
