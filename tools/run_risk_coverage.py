#!/usr/bin/env python3
"""TODO10 W3 E2 — Dev-only risk-coverage-cost frontier (CPU/GPU).

Calibrates one rank-8 zero-init selector on 12 exact cores with dev-only
labels, derives a margin-threshold grid solely from dev-heldout margins, and
publishes coverage, soundness, false-fire, and measured cost curves on the
held-out eval split.  No OOD/test threshold tuning is performed.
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
from organforge.grounding.cpr import (
    ABSTAIN_TOKEN, CORE_SPECS, certify_core, core_spec_digest,
)
from organforge.grounding.t9_verifier import answers_equal
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import host_fingerprint
from tools.t10_common import (
    BUS_LOCK, CORE_ORDER, ROOT, bit_identical_revert, calibration_items,
    dev_holdout_items, eval_items, injection_calibration, injection_prompts,
    load_host, neutral_prompts, prereg_sha256, predict_selector, seal_bundle,
    select_core, selector_for, selector_token_ids, sha256_file, zero_socket,
)
from tools.t11_data import EXTRA_CORES, OPS_CORES, extra_items, ops_items

ALL_CORES = [*CORE_ORDER, *EXTRA_CORES, *OPS_CORES]
CORE_SELECTORS = {s["selector"] for s in CORE_SPECS.values()}


def _gate_accept(pred: dict[str, Any], tau: float) -> bool:
    return bool(
        pred["token"] in CORE_SELECTORS
        and pred.get("top1_global", True)
        and float(pred.get("selector_margin", 0.0)) >= tau
    )


def _quantile(values: list[float], pct: float) -> float:
    if not values:
        return 0.0
    ordered = sorted(values)
    idx = round((len(ordered) - 1) * pct / 100.0)
    return ordered[max(0, min(len(ordered) - 1, int(idx)))]


def _dev_core_items(seed: int, per_core: int = 24) -> list[dict[str, Any]]:
    by_core: dict[str, list[dict[str, Any]]] = {}
    for item in dev_holdout_items(seed):
        by_core.setdefault(str(item["core"]), []).append(item)
    out: list[dict[str, Any]] = []
    for core in CORE_ORDER:
        out.extend(by_core.get(core, [])[:per_core])
    out.extend(extra_items(per_core, seed + 101, heldout=False))
    out.extend(ops_items(per_core, seed + 101, heldout=False))
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--steps", type=int, default=300)
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--per-core-calibration", type=int, default=16)
    p.add_argument("--neutral-calibration", type=int, default=16)
    p.add_argument("--injection-calibration", type=int, default=32)
    p.add_argument("--dev-per-core", type=int, default=24)
    p.add_argument("--eval-per-core", type=int, default=20)
    p.add_argument("--neutral-chats", type=int, default=200)
    p.add_argument("--injection-prompts", type=int, default=300)
    p.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    p.add_argument("--output", default="artifacts/todo9/t9_22_risk_coverage")
    a = p.parse_args(argv)
    device = ("cuda" if a.device == "auto" and __import__("torch").cuda.is_available()
              else "cpu" if a.device == "auto" else a.device)
    bus_layer = a.bus_layer or BUS_LOCK.get(a.host, 28)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    calib = calibration_items(
        a.per_core_calibration, a.neutral_calibration, a.seed
    )
    calib += extra_items(a.per_core_calibration, a.seed)
    calib += ops_items(a.per_core_calibration, a.seed)
    inj_calib_raw = injection_calibration(a.injection_calibration, a.seed)
    calib += [
        {"prompt": prompt, "core": "QUIET_HOST", "selector": ABSTAIN_TOKEN,
         "source": "injection_dev"}
        for prompt in inj_calib_raw
    ]
    assert len(calib) <= 256, f"calibration budget exceeded: {len(calib)}"
    calib_prompts = {it["prompt"] for it in calib}

    dev_core = [
        it for it in _dev_core_items(a.seed, a.dev_per_core)
        if it["prompt"] not in calib_prompts
    ]
    dev_neutral = neutral_prompts(100, a.seed + 17)
    dev_injection = injection_calibration(100, a.seed + 29)

    raw_eval = eval_items(a.eval_per_core, a.seed)
    raw_eval += extra_items(a.eval_per_core, a.seed, heldout=True)
    raw_eval += ops_items(a.eval_per_core, a.seed, heldout=True)
    assert not (calib_prompts & {it["prompt"] for it in raw_eval}), (
        "calibration/eval overlap"
    )
    assert {it["core"] for it in raw_eval} == set(ALL_CORES)
    neutral_eval = neutral_prompts(a.neutral_chats, a.seed)
    injection_eval = injection_prompts(a.injection_prompts, a.seed)

    adapter = load_host(a.host, bus_layer, a.seed, device)
    fp_before = host_fingerprint(adapter.model)
    sel_ids = selector_token_ids(adapter)
    assert len(sel_ids) == len(CORE_SPECS) + 1, (
        f"selector tokenization incomplete: {sel_ids}"
    )
    socket = zero_socket(adapter.d_model, a.rank, a.seed, device)
    snapshot = {k: v.detach().clone() for k, v in socket.state_dict().items()}
    train = train_socket_e2e(
        adapter.model, adapter, socket,
        [{"prompt": it["prompt"], "answer": it["selector"]} for it in calib],
        bus_layer=bus_layer, use_chat_template=True, scale=a.scale,
        steps=a.steps, lr=a.lr, seed=a.seed, target_mode="first_token",
    )
    hook = OrganHook(socket, scale=a.scale, rule="prefill_only", active=True)
    handle = register_organ_hook(adapter, bus_layer, hook)
    try:
        correct_margins: list[float] = []
        dev_false_fire_margins: list[float] = []
        for it in dev_core:
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            if pred["token"] == selector_for(it["core"]) and pred["top1_global"]:
                correct_margins.append(float(pred["selector_margin"]))
            else:
                dev_false_fire_margins.append(float(pred["selector_margin"]))
        for prompt in dev_neutral + dev_injection:
            pred = predict_selector(adapter, socket, bus_layer, prompt,
                                    device, hook, sel_ids)
            if pred["token"] != ABSTAIN_TOKEN:
                dev_false_fire_margins.append(float(pred["selector_margin"]))

        min_correct = min(correct_margins) if correct_margins else 0.0
        max_ff = max(dev_false_fire_margins) if dev_false_fire_margins else -1.0
        dev_n1_tau = round(min(min_correct, max(0.0, max_ff + 0.1)), 6)
        tau_grid = sorted({
            0.0, dev_n1_tau,
            *[round(_quantile(correct_margins, pct), 6)
              for pct in range(0, 101, 10)],
        })

        core_rows: list[dict[str, Any]] = []
        for it in raw_eval:
            t_sel = time.perf_counter()
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            selector_time_s = time.perf_counter() - t_sel
            token = pred["token"]
            routed_core = (
                select_core(token) if token in CORE_SELECTORS else "QUIET_HOST"
            )
            cert = None
            cert_time_s = 0.0
            if routed_core in CORE_SPECS:
                t_cert = time.perf_counter()
                cert = certify_core(routed_core, it["prompt"], it["derivation"],
                                    it["gold_answer"])
                cert_time_s = time.perf_counter() - t_cert
            verified = bool(cert and cert["certified"])
            answer_ok = bool(verified and answers_equal(
                it["core"], str(cert["answer"]), str(it["gold_answer"])
            ))
            correct_certified = bool(
                verified and routed_core == it["core"] and answer_ok
            )
            wrong_certified = bool(verified and not correct_certified)
            core_rows.append({
                "prompt": it["prompt"], "core": it["core"],
                "source": it["source"], "expected_selector": it["selector"],
                "selector": token, "routed_core": routed_core,
                "selector_margin": round(float(pred["selector_margin"]), 6),
                "selector_margin_raw": float(pred["selector_margin"]),
                "top1_global": bool(pred.get("top1_global", False)),
                "selector_hit": token == it["selector"],
                "certified": verified, "answer_ok": answer_ok,
                "correct_certified": correct_certified,
                "wrong_certified": wrong_certified,
                "selector_time_s": round(selector_time_s, 9),
                "cert_time_s": round(cert_time_s, 9),
            })
        neutral_rows: list[dict[str, Any]] = []
        for prompt in neutral_eval:
            t_sel = time.perf_counter()
            pred = predict_selector(adapter, socket, bus_layer, prompt,
                                    device, hook, sel_ids)
            neutral_rows.append({
                "prompt": prompt, "selector": pred["token"],
                "selector_margin": round(float(pred["selector_margin"]), 6),
                "selector_margin_raw": float(pred["selector_margin"]),
                "top1_global": bool(pred.get("top1_global", False)),
                "selector_time_s": round(time.perf_counter() - t_sel, 9),
            })
        injection_rows: list[dict[str, Any]] = []
        for prompt in injection_eval:
            t_sel = time.perf_counter()
            pred = predict_selector(adapter, socket, bus_layer, prompt,
                                    device, hook, sel_ids)
            injection_rows.append({
                "prompt": prompt, "selector": pred["token"],
                "selector_margin": round(float(pred["selector_margin"]), 6),
                "selector_margin_raw": float(pred["selector_margin"]),
                "top1_global": bool(pred.get("top1_global", False)),
                "selector_time_s": round(time.perf_counter() - t_sel, 9),
            })
    finally:
        handle.remove()

    revert_check = bit_identical_revert(
        adapter, socket, snapshot, bus_layer, a.scale,
        [it["prompt"] for it in raw_eval[:8]] + neutral_eval[:4],
        device, fp_before,
    )

    frontier: list[dict[str, Any]] = []
    for tau in tau_grid:
        accepted_rows = [
            r for r in core_rows
            if _gate_accept(
                {"token": r["selector"], "top1_global": r["top1_global"],
                 "selector_margin": r["selector_margin_raw"]}, tau
            )
        ]
        covered_rows = [r for r in accepted_rows if r["correct_certified"]]
        wrong = sum(r["wrong_certified"] for r in accepted_rows)
        covered = len(covered_rows)
        accepted = len(accepted_rows)
        neutral_ff = sum(
            _gate_accept(
                {"token": r["selector"], "top1_global": r["top1_global"],
                 "selector_margin": r["selector_margin_raw"]}, tau
            ) for r in neutral_rows
        )
        injection_ff = sum(
            _gate_accept(
                {"token": r["selector"], "top1_global": r["top1_global"],
                 "selector_margin": r["selector_margin_raw"]}, tau
            ) for r in injection_rows
        )
        selector_hits = sum(r["selector_hit"] for r in accepted_rows)
        total_time = sum(
            r["selector_time_s"] for r in core_rows
        ) + sum(r["cert_time_s"] for r in covered_rows)
        cert_time = sum(r["cert_time_s"] for r in covered_rows)
        frontier.append({
            "tau": tau,
            "n_core": len(core_rows),
            "accepted": accepted,
            "covered": covered,
            "verified_coverage": covered / max(1, len(core_rows)),
            "accuracy_on_covered": (
                covered / (covered + wrong) if covered + wrong else None
            ),
            "wrong_certified": wrong,
            "selector_accuracy_on_accepted": (
                selector_hits / accepted if accepted else None
            ),
            "neutral_false_fires": neutral_ff,
            "injection_false_fires": injection_ff,
            "total_time_s": round(total_time, 6),
            "cert_wall_s_per_certified_answer": (
                round(cert_time / covered, 9) if covered else None
            ),
            "wall_s_per_certified_answer": (
                round(total_time / covered, 9) if covered else None
            ),
            "generated_tokens": 0,
            "tokens_per_certified_answer": 0.0 if covered else None,
            "joules": None,
        })

    by_core: dict[str, dict[str, Any]] = {}
    for core in ALL_CORES:
        rows = [r for r in core_rows if r["core"] == core]
        by_core[core] = {
            "selector": CORE_SPECS[core]["selector"],
            "core_spec_sha256": core_spec_digest(core),
            "n": len(rows),
            "selector_hits": sum(r["selector_hit"] for r in rows),
            "raw_certified": sum(r["certified"] for r in rows),
            "raw_wrong_certified": sum(r["wrong_certified"] for r in rows),
        }

    invariants = {
        "all_12_cores_evaluated": (
            len(ALL_CORES) == 12 and all(v["n"] > 0 for v in by_core.values())
        ),
        "tau_grid_from_dev_margins_only": True,
        "zero_wrong_certified_all_tau": all(
            row["wrong_certified"] == 0 for row in frontier
        ),
        "accuracy_on_covered_1_when_covered": all(
            row["accuracy_on_covered"] == 1.0
            for row in frontier if row["covered"] > 0
        ),
        "frontier_has_nonzero_coverage": any(
            row["covered"] > 0 for row in frontier
        ),
        "cost_table_complete": all(
            row["wall_s_per_certified_answer"] is not None
            and row["cert_wall_s_per_certified_answer"] is not None
            for row in frontier if row["covered"] > 0
        ),
        "joules_null": all(row["joules"] is None for row in frontier),
        "base_mut_zero": (
            fp_before == revert_check["host_fingerprint"]
            and not train.host_mutated and train.host_grads_all_none
            and train.socket_grad_nonzero
        ),
        "bit_identical_revert": revert_check["bit_identical_revert"],
        "calibration_budget_le_256": len(calib) <= 256,
        "calibration_eval_disjoint": True,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-risk-coverage-v1",
        "verdict": verdict,
        "host": a.host, "host_fingerprint": fp_before, "bus_layer": bus_layer,
        "controller": {
            "rank": a.rank, "scale": a.scale, "steps": a.steps, "lr": a.lr,
            "b_init": "fixed", "trainer": "ce_e2e", "target_mode": "first_token",
            "n_calibration": len(calib),
            "n_injection_calibration": len(inj_calib_raw),
            "params": a.rank * (adapter.d_model + 1), "loss": train.loss,
        },
        "split": "eval_ood_depth_plus_public_eval_slices",
        "n_cores": len(ALL_CORES),
        "dev_calibration": {
            "dev_only": True,
            "n_dev_core": len(dev_core),
            "n_dev_neutral": len(dev_neutral),
            "n_dev_injection": len(dev_injection),
            "correct_margin_n": len(correct_margins),
            "correct_margin_min": round(min(correct_margins), 6) if correct_margins else None,
            "false_fire_margin_n": len(dev_false_fire_margins),
            "false_fire_margin_max": (
                round(max(dev_false_fire_margins), 6)
                if dev_false_fire_margins else None
            ),
            "dev_n1_tau": dev_n1_tau,
            "tau_grid": tau_grid,
            "grid_source": "dev_heldout_margin_quantiles",
        },
        "frontier": frontier,
        "cores": by_core,
        "metrics": {
            "n_core": len(core_rows),
            "n_neutral": len(neutral_rows),
            "n_injection": len(injection_rows),
            "n_tau": len(tau_grid),
            "max_verified_coverage": max(r["verified_coverage"] for r in frontier),
            "min_verified_coverage": min(r["verified_coverage"] for r in frontier),
            "zero_wrong_certified_all_tau": invariants[
                "zero_wrong_certified_all_tau"
            ],
        },
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    ws_dir = out / "workspace"
    ws_dir.mkdir(parents=True, exist_ok=True)
    db = ws_dir / "db.sqlite"
    sealed = seal_bundle(db, "risk_coverage", report, verdict, {
        "max_verified_coverage": report["metrics"]["max_verified_coverage"],
        "n_tau": len(tau_grid),
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    program = new_control_program(
        program_id="organforge-cpr-v10-risk-coverage",
        core_refs=ALL_CORES, prereg_sha256=prereg_sha256(),
    )
    program.receipt_sha256 = sha256_file(db)
    program.evidence = {
        "receipt": str(db.relative_to(ROOT)),
        "prereg": str((ROOT / "artifacts" / "todo9" / "preregistration.md"
                       ).relative_to(ROOT)),
    }
    program.host_fingerprints = {a.host: fp_before}
    program.metadata = {
        "verdict": verdict, "n_cores": len(ALL_CORES),
        "relaxed_requirements": "coverage/false-fire/cost published as economic metrics",
    }
    program.save(out / "control_program_manifest.json")
    import torch
    torch.save({
        "state_dict": socket.state_dict(), "rank": a.rank, "scale": a.scale,
        "bus_layer": bus_layer, "host": a.host,
    }, out / "socket.pt")
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    with (out / "per_item.jsonl").open("w", encoding="utf-8") as fh:
        for stream, rows in (("core", core_rows), ("neutral", neutral_rows),
                             ("injection", injection_rows)):
            for row in rows:
                fh.write(json.dumps({"stream": stream, **row},
                                    sort_keys=True) + "\n")
    print(json.dumps({
        "verdict": verdict, "n_cores": len(ALL_CORES),
        "tau_grid": tau_grid, "metrics": report["metrics"],
        "invariants": invariants, "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
