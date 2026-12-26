#!/usr/bin/env python3
"""Dev-only learned error-probe selection (TODO8 T1/T3).

Trains a LinearErrorProbe on frozen base-host dev hidden states at the bus
layer, and picks the firing threshold on dev only to preserve base-right items
while firing on likely base-wrong items. Never touches confirmation/OOD/full
splits.
"""
from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

import torch

from organforge.adapters.hf import HFAdapter
from organforge.experiments.abstention import (
    extract_last_hidden_features,
    train_linear_error_probe,
)
from organforge.experiments.runner import (
    _split_items_for,
    get_skill,
    ordered_items,
    resolve_hf_model_path,
)


def _ok(skill, item, text: str) -> bool:
    parsed = skill.grounding.parse(text)
    ans = parsed.fields.get("answer", "") if parsed else ""
    return ans.strip().lower() == str(item["answer"]).strip().lower()


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--model-id", required=True)
    p.add_argument("--bus-layer", type=int, required=True)
    p.add_argument("--skill-id", required=True)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--pos-weight", type=float, default=1.0)
    p.add_argument("--min-wrong-recall", type=float, default=0.50)
    p.add_argument("--output", required=True)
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
    skill = get_skill(args.skill_id)
    dev_items = ordered_items(list(skill.heldout_items), args.seed)
    prompts = [it["prompt"] for it in dev_items]
    features = extract_last_hidden_features(
        adapter, prompts, use_chat_template=True, bus_layer=args.bus_layer
    )
    labels = []
    for it in dev_items:
        tokens = list(adapter.generate(
            it["prompt"],
            {"max_new": 2, "temperature": 0.0, "seed": args.seed,
             "use_chat_template": True},
        ))
        labels.append(int(not _ok(skill, it, "".join(tokens))))
    probe = train_linear_error_probe(
        features, labels, pos_weight=args.pos_weight, seed=args.seed
    )
    scores = probe.score(features).tolist()
    candidates = sorted(set(scores))
    best = None
    for thr in candidates:
        fire = [s >= thr for s in scores]
        wrong_recall = (
            sum(f for f, y in zip(fire, labels) if y == 1) / max(1, sum(labels))
        )
        right_preserved = (
            sum((not f) for f, y in zip(fire, labels) if y == 0)
            / max(1, len(labels) - sum(labels))
        )
        if wrong_recall < args.min_wrong_recall:
            continue
        key = (right_preserved, wrong_recall, -thr)
        if best is None or key > best[0]:
            best = (key, thr, right_preserved, wrong_recall, sum(fire))
    if best is None:
        thr = candidates[len(candidates) // 2] if candidates else 0.0
        fire = [s >= thr for s in scores]
        right_preserved = (
            sum((not f) for f, y in zip(fire, labels) if y == 0)
            / max(1, len(labels) - sum(labels))
        )
        wrong_recall = (
            sum(f for f, y in zip(fire, labels) if y == 1) / max(1, sum(labels))
        )
        n_fire = sum(fire)
    else:
        _, thr, right_preserved, wrong_recall, n_fire = best
    payload = probe.to_dict()
    probe_path = out / "probe.json"
    probe_path.write_text(json.dumps(payload, indent=2, sort_keys=True))
    selection = {
        "model_id": args.model_id,
        "bus_layer": args.bus_layer,
        "skill_id": skill.id,
        "split": "dev",
        "n_dev_items": len(dev_items),
        "n_base_wrong": sum(labels),
        "threshold": float(thr),
        "dev_right_preserved_at_threshold": right_preserved,
        "dev_wrong_recall_at_threshold": wrong_recall,
        "dev_n_fires": int(n_fire),
        "probe_path": str(probe_path),
        "wall_time_s": time.time() - t0,
    }
    (out / "selection.json").write_text(json.dumps(selection, indent=2, sort_keys=True))
    print(json.dumps(selection, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
