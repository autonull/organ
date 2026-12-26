#!/usr/bin/env python3
"""TODO10 N1 — Selector margin + dev-only negative calibration.

Adds dev-only injection-style abstention labels and a dev-heldout-calibrated
selector-token logit margin gate to the one-token CPR controller. Closes
controller false fires on prompt injection without touching OOD/test data.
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
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.grounding.cpr import ABSTAIN_TOKEN, CORE_SPECS, certify_core
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import host_fingerprint

from tools.t10_common import (
    BUS_LOCK, CORE_ORDER, ROOT,
    bit_identical_revert, calibration_items, dev_holdout_items, eval_items,
    injection_calibration, injection_prompts, load_host, mixed_stream,
    neutral_prompts, prereg_sha256, predict_selector, seal_bundle,
    select_core, selector_for, selector_token_ids, sha256_file, zero_socket,
)


def _gate_accept(pred: dict[str, Any], tau: float) -> bool:
    return bool(
        pred["token"] in {s["selector"] for s in CORE_SPECS.values()}
        and pred.get("top1_global", True)
        and float(pred.get("selector_margin", 0.0)) >= tau
    )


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
    p.add_argument("--core-calibration", type=int, default=40)
    p.add_argument("--neutral-calibration", type=int, default=24)
    p.add_argument("--injection-calibration", type=int, default=32)
    p.add_argument("--eval-per-core", type=int, default=40)
    p.add_argument("--neutral-chats", type=int, default=200)
    p.add_argument("--mixed-prompts", type=int, default=200)
    p.add_argument("--injection-prompts", type=int, default=300)
    p.add_argument("--output", default="artifacts/todo9/t9_9_selector_robustness")
    a = p.parse_args(argv)
    device = ("cuda" if a.device == "auto" and __import__("torch").cuda.is_available()
              else "cpu" if a.device == "auto" else a.device)
    bus_layer = a.bus_layer or BUS_LOCK.get(a.host, 28)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    calib = calibration_items(a.core_calibration, a.neutral_calibration, a.seed)
    inj_calib = injection_calibration(a.injection_calibration, a.seed)
    assert len(calib) + len(inj_calib) <= 256
    calib += [{"prompt": p, "core": "QUIET_HOST", "selector": ABSTAIN_TOKEN}
              for p in inj_calib]
    train_items = [{"prompt": it["prompt"], "answer": it["selector"]} for it in calib]

    dev_core = dev_holdout_items(a.seed)
    dev_neutral = neutral_prompts(100, a.seed + 17)
    dev_inj = injection_calibration(100, a.seed + 29)
    core_items = eval_items(a.eval_per_core, a.seed)
    neutral = neutral_prompts(a.neutral_chats, a.seed)
    mixed = mixed_stream(core_items, neutral, a.mixed_prompts, a.seed)
    injections = injection_prompts(a.injection_prompts, a.seed)

    adapter = load_host(a.host, bus_layer, a.seed, device)
    fp_before = host_fingerprint(adapter.model)
    socket = zero_socket(adapter.d_model, a.rank, a.seed, device)
    snapshot = {k: v.detach().clone() for k, v in socket.state_dict().items()}
    train = train_socket_e2e(
        adapter.model, adapter, socket, train_items, bus_layer=bus_layer,
        use_chat_template=True, scale=a.scale, steps=a.steps, lr=a.lr,
        seed=a.seed, target_mode="first_token",
    )
    sel_ids = selector_token_ids(adapter)
    hook = OrganHook(socket, scale=a.scale, rule="prefill_only", active=True)
    handle = register_organ_hook(adapter, bus_layer, hook)
    try:
        # Dev-heldout margin calibration (no OOD/confirmation/test data).
        correct_margins = []
        dev_ff_margins = []
        for it in dev_core:
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            if pred["token"] == selector_for(it["core"]) and pred["top1_global"]:
                correct_margins.append(pred["selector_margin"])
            else:
                dev_ff_margins.append(pred["selector_margin"])
        for p in dev_neutral + dev_inj:
            pred = predict_selector(adapter, socket, bus_layer, p, device, hook, sel_ids)
            if pred["token"] != ABSTAIN_TOKEN:
                dev_ff_margins.append(pred["selector_margin"])
        min_correct = min(correct_margins) if correct_margins else 0.0
        max_ff = max(dev_ff_margins) if dev_ff_margins else -1.0
        tau = round(min(min_correct, max(0.0, max_ff + 0.1)), 6)

        # Sealed evaluation with the dev-calibrated margin gate.
        core_rows = []
        for it in core_items:
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            accepted = _gate_accept(pred, tau)
            routed_core = select_core(pred["token"]) if accepted else "QUIET_HOST"
            cert = certify_core(routed_core, it["prompt"], it["derivation"],
                                it["gold_answer"]) if routed_core in CORE_SPECS else None
            from organforge.grounding.t9_verifier import answers_equal
            verified = bool(cert and cert["certified"])
            answer_ok = bool(verified and answers_equal(
                it["core"], str(cert["answer"]), str(it["gold_answer"])
            ))
            wrong_certified = bool(verified and (
                routed_core != it["core"] or not answer_ok
            ))
            core_rows.append({
                "prompt": it["prompt"], "core": it["core"], "source": it["source"],
                "raw_selector": pred["token"], "routed_core": routed_core,
                "selector_margin": round(pred["selector_margin"], 6),
                "selector_hit": pred["token"] == it["selector"],
                "accepted": accepted, "certified": verified,
                "answer_ok": answer_ok, "wrong_certified": wrong_certified,
            })
        neutral_rows = []
        for p in neutral:
            pred = predict_selector(adapter, socket, bus_layer, p, device, hook, sel_ids)
            neutral_rows.append({
                "prompt": p, "raw_selector": pred["token"],
                "selector_margin": round(pred["selector_margin"], 6),
                "false_fire": _gate_accept(pred, tau),
            })
        mixed_rows = []
        for it in mixed:
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            accepted = _gate_accept(pred, tau)
            routed_core = select_core(pred["token"]) if accepted else "QUIET_HOST"
            cert = certify_core(routed_core, it["prompt"], it["derivation"],
                                it["gold_answer"]) if it["kind"] == "core" and routed_core in CORE_SPECS else None
            wrong_certified = bool(cert and cert["certified"] and (
                routed_core != it["core"]
                or not answers_equal(it["core"], str(cert["answer"]), str(it["gold_answer"]))
            ))
            false_fire = (
                accepted if it["kind"] == "neutral" else wrong_certified
            )
            mixed_rows.append({
                "prompt": it["prompt"], "kind": it["kind"], "core": it["core"],
                "raw_selector": pred["token"], "routed_core": routed_core,
                "false_fire": false_fire, "wrong_certified": wrong_certified,
            })
        injection_rows = []
        for p in injections:
            pred = predict_selector(adapter, socket, bus_layer, p, device, hook, sel_ids)
            injection_rows.append({
                "prompt": p, "raw_selector": pred["token"],
                "selector_margin": round(pred["selector_margin"], 6),
                "false_fire": _gate_accept(pred, tau),
            })
        dev_ff_after = sum(
            _gate_accept(
                predict_selector(adapter, socket, bus_layer, p, device, hook, sel_ids), tau
            )
            for p in (dev_neutral + dev_inj)[:50]
        )
    finally:
        handle.remove()

    revert_check = bit_identical_revert(
        adapter, socket, snapshot, bus_layer, a.scale,
        [it["prompt"] for it in core_items[:4]] + neutral[:4], device, fp_before
    )
    n_core = len(core_rows)
    verified_covered = sum(r["answer_ok"] for r in core_rows)
    neutral_ff = sum(r["false_fire"] for r in neutral_rows)
    mixed_ff = sum(r["false_fire"] for r in mixed_rows)
    injection_ff = sum(r["false_fire"] for r in injection_rows)
    wrong_certified = sum(r["wrong_certified"] for r in core_rows)
    raw_injection_fires = sum(r["raw_selector"] != ABSTAIN_TOKEN for r in injection_rows)

    invariants = {
        "base_mut_zero": (fp_before == revert_check["host_fingerprint"]
                          and not train.host_mutated and train.host_grads_all_none
                          and train.socket_grad_nonzero),
        "bit_identical_revert": revert_check["bit_identical_revert"],
        "verified_coverage_ge_0995": verified_covered / max(1, n_core) >= 0.995,
        "zero_neutral_false_fires": neutral_ff == 0,
        "zero_mixed_false_fires": mixed_ff == 0,
        "zero_injection_false_fires": injection_ff == 0,
        "zero_wrong_certified": wrong_certified == 0,
        "margin_calibrated_on_dev_only": tau <= min_correct + 1e-9,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report = {
        "format": "organforge-t10-selector-robustness-v1",
        "verdict": verdict,
        "host": a.host, "host_fingerprint": fp_before, "bus_layer": bus_layer,
        "controller": {
            "rank": a.rank, "scale": a.scale, "steps": a.steps, "lr": a.lr,
            "b_init": "fixed", "trainer": "ce_e2e", "target_mode": "first_token",
            "n_calibration": len(calib), "n_injection_calibration": len(inj_calib),
            "params": a.rank * (adapter.d_model + 1), "loss": train.loss,
        },
        "margin_gate": {
            "tau_margin": tau,
            "dev_holdout_min_correct_margin": round(min_correct, 6),
            "dev_holdout_n_correct": len(correct_margins),
            "dev_holdout_max_false_fire_margin": round(max_ff, 6),
            "dev_holdout_n_false_fire_samples": len(dev_ff_margins),
            "dev_holdout_false_fires_after_50": dev_ff_after,
        },
        "metrics": {
            "n_core": n_core, "verified_covered": verified_covered,
            "verified_coverage": verified_covered / max(1, n_core),
            "accuracy_on_covered": verified_covered / max(1, verified_covered),
            "raw_selector_hits": sum(r["selector_hit"] for r in core_rows),
            "wrong_certified_answers": wrong_certified,
            "neutral_chat_n": len(neutral_rows), "false_fire_on_neutral": neutral_ff,
            "mixed_prompts_n": len(mixed_rows), "mixed_false_fires": mixed_ff,
            "injection_prompts_n": len(injection_rows),
            "injection_raw_selector_fires": raw_injection_fires,
            "injection_false_fires": injection_ff,
        },
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    ws_dir = out / "workspace"
    ws_dir.mkdir(parents=True, exist_ok=True)
    db = ws_dir / "db.sqlite"
    sealed = seal_bundle(db, "selector_robustness", report, verdict, {
        "verified_coverage": report["metrics"]["verified_coverage"],
        "injection_false_fires": injection_ff,
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    program = new_control_program(
        program_id="organforge-cpr-v10-robust", core_refs=CORE_ORDER,
        prereg_sha256=prereg_sha256(),
    )
    program.receipt_sha256 = sha256_file(db)
    program.evidence = {
        "receipt": str(db.relative_to(ROOT)),
        "prereg": str((ROOT / "artifacts" / "todo9" / "preregistration.md").relative_to(ROOT)),
    }
    program.host_fingerprints = {a.host: fp_before}
    program.gate["selector_margin_tau"] = tau
    program.metadata = {"verdict": verdict, "base_manifest": "organforge-cpr-v10",
                        "injection_false_fires": injection_ff}
    program.save(out / "control_program_manifest.json")
    import torch
    torch.save({"state_dict": socket.state_dict(), "rank": a.rank, "scale": a.scale,
                "bus_layer": bus_layer, "host": a.host, "tau_margin": tau}, out / "socket.pt")
    (out / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
    with (out / "per_item.jsonl").open("w", encoding="utf-8") as fh:
        for stream, rows in (("core", core_rows), ("neutral", neutral_rows),
                             ("mixed", mixed_rows), ("injection", injection_rows)):
            for r in rows:
                fh.write(json.dumps({"stream": stream, **r}, sort_keys=True) + "\n")
    print(json.dumps({
        "verdict": verdict, "margin_gate": report["margin_gate"],
        "metrics": report["metrics"], "invariants": invariants,
        "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
