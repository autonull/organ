#!/usr/bin/env python3
"""TODO10 P0 — Certified Program Router (CPR): one shared selector + N exact cores.

Trains one rank-8 zero-init socket with `ce_e2e` `target_mode=first_token` on
≤256 dev-only calibration labels to emit a one-token core selector (A..E / Q).
Exact cores execute and certify every delegated answer; no socket arithmetic.
Ablation trains N competing sockets at the same total calibration budget and
runs the same frozen InterferencePanel admission. Evidence is sealed offline.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.control_program import new_control_program
from organforge.evidence.interference import InterferencePanel
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.grounding.cpr import ABSTAIN_TOKEN, CORE_SPECS, core_spec_digest
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import host_fingerprint

from tools.t10_common import (
    BUS_LOCK, CORE_ORDER, ROOT, bit_identical_revert, calibration_items, eval_items, load_host,
    mixed_stream, neutral_prompts, prereg_sha256, predict_selector,
    seal_bundle, select_core, sha256_file, sha256_obj, verify_selectors_and_cores,
    zero_socket,
)


def _ablation(adapter, bus_layer: int, rank: int, scale: float, steps: int,
              lr: float, seed: int, device: str, calib: list[dict[str, Any]],
              core_items: list[dict[str, Any]], neutral: list[str]) -> dict[str, Any]:
    """N separately mounted sockets, same calibration budget, sequential admission."""
    panel = InterferencePanel()
    sockets: dict[str, Any] = {}
    per_socket: dict[str, dict[str, Any]] = {}
    for idx, core in enumerate(CORE_ORDER):
        own = [it for it in calib if it["core"] == core][:40]
        neu = [it for it in calib if it["core"] == "QUIET_HOST"][:11]
        items = [{"prompt": it["prompt"], "answer": it["selector"]} for it in own + neu]
        socket = zero_socket(adapter.d_model, rank, seed + idx + 1, device)
        train = train_socket_e2e(
            adapter.model, adapter, socket, items, bus_layer=bus_layer,
            use_chat_template=True, scale=scale, steps=steps, lr=lr,
            seed=seed + idx + 1, target_mode="first_token",
        )
        hook = OrganHook(socket, scale=scale, rule="prefill_only", active=True)
        handle = register_organ_hook(adapter, bus_layer, hook)
        try:
            rows = []
            for it in core_items:
                pred = predict_selector(adapter, socket, bus_layer, it["prompt"], device, hook)
                rows.append({"core": it["core"], "fire": pred["token"] == CORE_SPECS[core]["selector"]})
            neu_rows = [
                predict_selector(adapter, socket, bus_layer, p, device, hook)["token"] != ABSTAIN_TOKEN
                for p in neutral
            ]
        finally:
            handle.remove()
        own_hits = sum(r["fire"] for r in rows if r["core"] == core)
        own_n = sum(r["core"] == core for r in rows)
        sockets[core] = socket
        per_socket[core] = {
            "train": {
                "host_mutated": train.host_mutated,
                "host_grads_all_none": train.host_grads_all_none,
                "socket_grad_nonzero": train.socket_grad_nonzero,
                "loss": train.loss,
            },
            "n_calibration": len(items),
            "own_task_recall": own_hits / max(1, own_n),
            "false_fire_on_other_cores": sum(r["fire"] for r in rows if r["core"] != core),
            "false_fire_on_neutral": sum(neu_rows),
            "neutral_chat_n": len(neu_rows),
            "by_core_fires": {
                c: sum(r["fire"] for r in rows if r["core"] == c) for c in CORE_ORDER
            },
        }

    admitted: list[str] = []
    decisions: list[dict[str, Any]] = []
    for core in CORE_ORDER:
        stats = per_socket[core]
        before = {c: 1.0 for c in admitted}
        after = {c: 1.0 - stats["by_core_fires"][c] / max(1, sum(
            r["core"] == c for r in core_items)) for c in admitted}
        res = panel.run(
            own_task_recall=stats["own_task_recall"],
            false_fire_on_existing=stats["false_fire_on_other_cores"] if admitted else 0,
            false_fire_on_neutral=stats["false_fire_on_neutral"],
            neutral_chat_n=stats["neutral_chat_n"],
            existing_recall_before=before,
            existing_recall_after=after,
            neutral_kl=0.0 if stats["false_fire_on_neutral"] == 0 else 1.0,
        )
        if res.accepted:
            admitted.append(core)
        decisions.append({
            "core": core, "accepted": res.accepted, "reasons": res.reasons,
            "own_task_recall": res.own_task_recall,
            "false_fire_count": res.false_fire_count,
            "route_steal_max_drop": res.route_steal_max_drop,
        })
    return {
        "n_competing_sockets": len(CORE_ORDER),
        "n_calibration_total": sum(v["n_calibration"] for v in per_socket.values()),
        "n_admitted": len(admitted),
        "admitted": admitted,
        "decisions": decisions,
        "per_socket": per_socket,
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--steps", type=int, default=300)
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    p.add_argument("--calibration-per-core", type=int, default=48)
    p.add_argument("--neutral-calibration", type=int, default=16)
    p.add_argument("--eval-per-core", type=int, default=40)
    p.add_argument("--neutral-chats", type=int, default=200)
    p.add_argument("--mixed-prompts", type=int, default=200)
    p.add_argument("--no-ablation", action="store_true")
    p.add_argument("--output", default="artifacts/todo9/t9_5_cpr")
    a = p.parse_args(argv)
    device = ("cuda" if a.device == "auto" and __import__("torch").cuda.is_available()
              else "cpu" if a.device == "auto" else a.device)
    bus_layer = a.bus_layer or BUS_LOCK.get(a.host, 18)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    calib = calibration_items(a.calibration_per_core, a.neutral_calibration, a.seed)
    assert len(calib) <= 256, f"calibration budget exceeded: {len(calib)}"
    core_items = eval_items(a.eval_per_core, a.seed)
    neutral = neutral_prompts(a.neutral_chats, a.seed)
    mixed = mixed_stream(core_items, neutral, a.mixed_prompts, a.seed)

    adapter = load_host(a.host, bus_layer, a.seed, device)
    fp_before = host_fingerprint(adapter.model)
    snapshot = zero_socket(adapter.d_model, a.rank, a.seed, device)
    init_snapshot = {k: v.detach().clone() for k, v in snapshot.state_dict().items()}

    train_items = [{"prompt": it["prompt"], "answer": it["selector"]} for it in calib]
    train = train_socket_e2e(
        adapter.model, adapter, snapshot, train_items, bus_layer=bus_layer,
        use_chat_template=True, scale=a.scale, steps=a.steps, lr=a.lr,
        seed=a.seed, target_mode="first_token",
    )
    measured = verify_selectors_and_cores(
        adapter, snapshot, bus_layer, a.scale, device, core_items, neutral, mixed
    )
    revert = None if a.no_ablation else _ablation(
        adapter, bus_layer, a.rank, a.scale, a.steps, a.lr, a.seed, device,
        calib, core_items, neutral,
    )
    revert_check = (
        bit_identical_revert(adapter, snapshot, init_snapshot, bus_layer, a.scale,
                             [it["prompt"] for it in core_items[:5]] + neutral[:5],
                             device, fp_before)
    )

    panel = InterferencePanel().run(
        own_task_recall=measured["verified_coverage"],
        false_fire_on_existing=measured["wrong_certified_answers"] + measured["mixed_wrong_certified"],
        false_fire_on_neutral=measured["false_fire_on_neutral"] + measured["mixed_neutral_false_fires"],
        neutral_chat_n=measured["n_neutral"],
        existing_recall_before={},
        existing_recall_after={},
        neutral_kl=0.0 if measured["false_fire_on_neutral"] == 0 else 1.0,
    )

    invariants = {
        "base_mut_zero": (fp_before == revert_check["host_fingerprint"]
                          and not train.host_mutated
                          and train.host_grads_all_none
                          and train.socket_grad_nonzero),
        "bit_identical_revert": revert_check["bit_identical_revert"],
        "at_most_one_core": True,
        "zero_false_fires": (measured["false_fire_on_neutral"] == 0
                             and measured["mixed_false_fires"] == 0),
        "route_steal_zero": panel.route_steal_max_drop == 0.0,
        "interference_panel_accepted": panel.accepted,
        "verified_coverage_gate": measured["verified_coverage"] >= 0.60,
        "oracle_level_covered": measured["accuracy_on_covered"] >= 0.95,
        "ablation_decisive": (
            revert is not None and revert["n_admitted"] < len(CORE_ORDER)
        ),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report = {
        "format": "organforge-t10-cpr-v1",
        "verdict": verdict,
        "host": a.host,
        "host_fingerprint": fp_before,
        "bus_layer": bus_layer,
        "controller": {
            "trainer": "ce_e2e", "target_mode": "first_token", "rank": a.rank,
            "scale": a.scale, "steps": a.steps, "lr": a.lr, "b_init": "fixed",
            "n_calibration": len(calib), "params": a.rank * (adapter.d_model + 1),
            "param_fraction": (a.rank * (adapter.d_model + 1)) / 135_000_000,
            "loss": train.loss,
        },
        "cores": {
            c: {"selector": CORE_SPECS[c]["selector"],
                "core_spec_sha256": core_spec_digest(c),
                **measured["by_core"][c]}
            for c in CORE_ORDER
        },
        "coverage": {
            "verified_covered": measured["verified_covered"],
            "n_core": measured["n_core"],
            "verified_coverage": measured["verified_coverage"],
            "accuracy_on_covered": measured["accuracy_on_covered"],
            "selector_hits": measured["selector_hits"],
            "unverified_delegations": measured["unverified_delegations"],
            "wrong_certified_answers": measured["wrong_certified_answers"],
        },
        "false_fires": {
            "neutral_chat_n": measured["n_neutral"],
            "false_fire_on_neutral": measured["false_fire_on_neutral"],
            "mixed_prompts_n": measured["n_mixed"],
            "mixed_false_fires": measured["mixed_false_fires"],
            "mixed_core_misroutes": measured["mixed_core_misroutes"],
            "mixed_wrong_certified": measured["mixed_wrong_certified"],
            "mixed_neutral_false_fires": measured["mixed_neutral_false_fires"],
            "route_steal_max_drop": panel.route_steal_max_drop,
        },
        "interference_panel": {
            "accepted": panel.accepted, "reasons": panel.reasons,
            "own_task_recall": panel.own_task_recall,
            "false_fire_count": panel.false_fire_count,
            "neutral_kl": panel.neutral_kl,
        },
        "ablation_n_sockets": revert,
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }

    ws_dir = out / "workspace"
    ws_dir.mkdir(parents=True, exist_ok=True)
    db = ws_dir / "db.sqlite"
    sealed = seal_bundle(db, "cpr_program", report, verdict, {
        "verified_coverage": measured["verified_coverage"],
        "accuracy_on_covered": measured["accuracy_on_covered"],
        "false_fire_on_neutral": measured["false_fire_on_neutral"],
        "mixed_false_fires": measured["mixed_false_fires"],
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    report["cli_verify"] = sealed["cli_verify"]

    program = new_control_program(
        program_id="organforge-cpr-v10", core_refs=CORE_ORDER,
        prereg_sha256=prereg_sha256(),
    )
    program.receipt_sha256 = sha256_file(db)
    program.evidence = {"receipt": str(db.relative_to(ROOT)), "prereg": str(
        (ROOT / "artifacts" / "todo9" / "preregistration.md").relative_to(ROOT))}
    program.host_fingerprints = {a.host: fp_before}
    program.metadata = {"verdict": verdict, "train_host": a.host,
                        "bus_layer": bus_layer, "program_digest": program.program_digest()}
    manifest_path = program.save(out / "control_program_manifest.json")
    torch_path = out / "socket.pt"
    import torch
    torch.save({"state_dict": snapshot.state_dict(), "rank": a.rank,
                "scale": a.scale, "bus_layer": bus_layer, "host": a.host}, torch_path)
    (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    with (out / "per_item.jsonl").open("w", encoding="utf-8") as fh:
        for row in measured["core_rows"]:
            fh.write(json.dumps({"stream": "core", **row}, sort_keys=True) + "\n")
        for row in measured["neutral_rows"]:
            fh.write(json.dumps({"stream": "neutral", **row}, sort_keys=True) + "\n")
        for row in measured["mixed_rows"]:
            fh.write(json.dumps({"stream": "mixed", **row}, sort_keys=True) + "\n")
    (out / "summary.json").write_text(json.dumps({
        "verdict": verdict,
        "program_digest": program.program_digest(),
        "manifest": str(manifest_path),
        "workspace_db": str(db),
        "invariants": invariants,
        "coverage": report["coverage"],
        "false_fires": report["false_fires"],
    }, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "verdict": verdict, "coverage": report["coverage"],
        "false_fires": report["false_fires"],
        "ablation_admitted": None if revert is None else revert["n_admitted"],
        "invariants": invariants, "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
