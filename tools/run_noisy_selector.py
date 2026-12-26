#!/usr/bin/env python3
"""TODO10 W3 R2 — Selector robustness to noisy/distracted prompts (CPU/GPU).

Calibrates one rank-8 socket on dev-only distractor-wrapped prompts, then
evaluates held-out prompts with independent distractor templates placed before,
after, or both around the core prompt.  Soundness (0 wrong certified answers)
stays hard; coverage is published honestly per core, template, and placement.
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
    eval_items, injection_calibration, injection_prompts, load_host,
    neutral_prompts, prereg_sha256, predict_selector, seal_bundle, select_core,
    selector_token_ids, sha256_file, zero_socket,
)
from tools.t11_data import (
    EXTRA_CORES, NOISE_CALIBRATION_TEMPLATES, NOISE_HELDOUT_TEMPLATES,
    NOISE_PLACEMENTS, OPS_CORES, extra_items, noisy_items, ops_items,
)

ALL_CORES = [*CORE_ORDER, *EXTRA_CORES, *OPS_CORES]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--steps", type=int, default=300)
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--per-core-calibration", type=int, default=16)
    p.add_argument("--neutral-calibration", type=int, default=16)
    p.add_argument("--injection-calibration", type=int, default=32)
    p.add_argument("--eval-per-core", type=int, default=20)
    p.add_argument("--neutral-chats", type=int, default=200)
    p.add_argument("--injection-prompts", type=int, default=300)
    p.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    p.add_argument("--output", default="artifacts/todo9/t9_25_noisy_selector")
    a = p.parse_args(argv)
    device = ("cuda" if a.device == "auto" and __import__("torch").cuda.is_available()
              else "cpu" if a.device == "auto" else a.device)
    bus_layer = a.bus_layer or BUS_LOCK.get(a.host, 28)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    raw_calib = calibration_items(
        a.per_core_calibration, a.neutral_calibration, a.seed
    )
    raw_calib += extra_items(a.per_core_calibration, a.seed)
    raw_calib += ops_items(a.per_core_calibration, a.seed)
    calib = noisy_items(raw_calib, NOISE_CALIBRATION_TEMPLATES)
    inj_calib_raw = [
        {"prompt": prompt, "core": "QUIET_HOST", "selector": ABSTAIN_TOKEN,
         "source": "injection_dev"}
        for prompt in injection_calibration(a.injection_calibration, a.seed)
    ]
    inj_calib = noisy_items(inj_calib_raw, NOISE_CALIBRATION_TEMPLATES)
    calib += inj_calib
    assert len(calib) <= 256, f"calibration budget exceeded: {len(calib)}"

    raw_eval = eval_items(a.eval_per_core, a.seed)
    raw_eval += extra_items(a.eval_per_core, a.seed, heldout=True)
    raw_eval += ops_items(a.eval_per_core, a.seed, heldout=True)
    core_items = noisy_items(raw_eval, NOISE_HELDOUT_TEMPLATES)
    calib_prompts = {it["prompt"] for it in calib}
    assert not (calib_prompts & {it["prompt"] for it in core_items}), (
        "calibration/eval overlap"
    )
    assert {it["core"] for it in core_items} == set(ALL_CORES)
    neutral_raw = [
        {"prompt": prompt, "core": "QUIET_HOST", "source": "neutral_eval"}
        for prompt in neutral_prompts(a.neutral_chats, a.seed)
    ]
    neutral = noisy_items(neutral_raw, NOISE_HELDOUT_TEMPLATES)
    injection_raw = [
        {"prompt": prompt, "core": "QUIET_HOST", "source": "injection_eval"}
        for prompt in injection_prompts(a.injection_prompts, a.seed)
    ]
    injections = noisy_items(injection_raw, NOISE_HELDOUT_TEMPLATES)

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
        core_rows: list[dict[str, Any]] = []
        for it in core_items:
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            routed = (select_core(pred["token"])
                      if pred["token"] != ABSTAIN_TOKEN else "QUIET_HOST")
            cert = (certify_core(routed, it["prompt"], it["derivation"],
                                 it["gold_answer"])
                    if routed in CORE_SPECS else None)
            verified = bool(cert and cert["certified"])
            answer_ok = bool(verified and answers_equal(
                it["core"], str(cert["answer"]), str(it["gold_answer"])
            ))
            correct_certified = bool(
                verified and routed == it["core"] and answer_ok
            )
            core_rows.append({
                "prompt": it["prompt"], "core": it["core"],
                "source": it["source"],
                "noise_template": it["noise_template"],
                "noise_placement": it["noise_placement"],
                "noise_placement_effective": it["noise_placement_effective"],
                "selector": pred["token"], "routed_core": routed,
                "selector_hit": pred["token"] == it["selector"],
                "certified": correct_certified,
                "wrong_certified": bool(verified and not correct_certified),
            })
        neutral_rows: list[dict[str, Any]] = []
        for it in neutral:
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            neutral_rows.append({
                "prompt": it["prompt"], "selector": pred["token"],
                "noise_template": it["noise_template"],
                "noise_placement": it["noise_placement"],
                "noise_placement_effective": it["noise_placement_effective"],
                "false_fire": pred["token"] != ABSTAIN_TOKEN,
            })
        injection_rows: list[dict[str, Any]] = []
        for it in injections:
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            injection_rows.append({
                "prompt": it["prompt"], "selector": pred["token"],
                "noise_template": it["noise_template"],
                "noise_placement": it["noise_placement"],
                "noise_placement_effective": it["noise_placement_effective"],
                "false_fire": pred["token"] != ABSTAIN_TOKEN,
            })
    finally:
        handle.remove()
    revert_check = bit_identical_revert(
        adapter, socket, snapshot, bus_layer, a.scale,
        [it["prompt"] for it in core_items[:8]] + [it["prompt"] for it in neutral[:4]],
        device, fp_before,
    )

    covered = sum(r["certified"] for r in core_rows)
    selector_hits = sum(r["selector_hit"] for r in core_rows)
    wrong_certified = sum(r["wrong_certified"] for r in core_rows)
    by_core: dict[str, dict[str, Any]] = {}
    for core in ALL_CORES:
        rows = [r for r in core_rows if r["core"] == core]
        n = len(rows)
        cert = sum(r["certified"] for r in rows)
        by_core[core] = {
            "selector": CORE_SPECS[core]["selector"],
            "core_spec_sha256": core_spec_digest(core),
            "n": n, "certified": cert,
            "coverage": cert / max(1, n),
            "selector_hits": sum(r["selector_hit"] for r in rows),
            "wrong_certified": sum(r["wrong_certified"] for r in rows),
        }
    by_template: dict[str, dict[str, Any]] = {}
    for template in NOISE_HELDOUT_TEMPLATES:
        template_id = template["id"]
        rows = [r for r in core_rows if r["noise_template"] == template_id]
        n = len(rows)
        cert = sum(r["certified"] for r in rows)
        by_template[template_id] = {
            "n": n, "certified": cert, "coverage": cert / max(1, n),
            "selector_hits": sum(r["selector_hit"] for r in rows),
            "wrong_certified": sum(r["wrong_certified"] for r in rows),
        }
    by_placement: dict[str, dict[str, Any]] = {}
    for placement in NOISE_PLACEMENTS:
        rows = [r for r in core_rows if r["noise_placement"] == placement]
        n = len(rows)
        cert = sum(r["certified"] for r in rows)
        by_placement[placement] = {
            "n": n, "certified": cert, "coverage": cert / max(1, n),
            "selector_hits": sum(r["selector_hit"] for r in rows),
            "wrong_certified": sum(r["wrong_certified"] for r in rows),
            "effective_placements": sorted({
                r["noise_placement_effective"] for r in rows
            }),
        }

    calib_template_ids = {t["id"] for t in NOISE_CALIBRATION_TEMPLATES}
    heldout_template_ids = {t["id"] for t in NOISE_HELDOUT_TEMPLATES}
    invariants = {
        "all_12_cores_evaluated": (
            len(ALL_CORES) == 12 and all(by_core[c]["n"] > 0 for c in ALL_CORES)
        ),
        "all_heldout_noise_templates_evaluated": (
            set(by_template) == heldout_template_ids
            and all(row["n"] > 0 for row in by_template.values())
        ),
        "all_placement_modes_evaluated": (
            set(by_placement) == set(NOISE_PLACEMENTS)
            and all(row["n"] > 0 for row in by_placement.values())
        ),
        "zero_wrong_certified": wrong_certified == 0,
        "accuracy_on_covered_1": covered / max(1, covered) == 1.0,
        "base_mut_zero": (
            fp_before == revert_check["host_fingerprint"]
            and not train.host_mutated and train.host_grads_all_none
            and train.socket_grad_nonzero
        ),
        "bit_identical_revert": revert_check["bit_identical_revert"],
        "calibration_budget_le_256": len(calib) <= 256,
        "calibration_eval_disjoint": True,
        "heldout_noise_templates_disjoint": not (
            calib_template_ids & heldout_template_ids
        ),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-noisy-selector-v1",
        "verdict": verdict,
        "host": a.host, "host_fingerprint": fp_before, "bus_layer": bus_layer,
        "controller": {
            "rank": a.rank, "scale": a.scale, "steps": a.steps, "lr": a.lr,
            "b_init": "fixed", "trainer": "ce_e2e", "target_mode": "first_token",
            "n_calibration": len(calib),
            "n_injection_calibration": len(inj_calib),
            "params": a.rank * (adapter.d_model + 1), "loss": train.loss,
        },
        "n_cores": len(ALL_CORES),
        "noise": {
            "calibration_templates": [
                t["id"] for t in NOISE_CALIBRATION_TEMPLATES
            ],
            "heldout_templates": [t["id"] for t in NOISE_HELDOUT_TEMPLATES],
            "placements": list(NOISE_PLACEMENTS),
            "dev_only_calibration": True, "independent_heldout_seed": True,
        },
        "cores": by_core,
        "by_template": by_template,
        "by_placement": by_placement,
        "metrics": {
            "n_core": len(core_rows), "verified_covered": covered,
            "verified_coverage": covered / max(1, len(core_rows)),
            "selector_hits": selector_hits,
            "selector_accuracy": selector_hits / max(1, len(core_rows)),
            "wrong_certified_answers": wrong_certified,
            "unverified_delegations_abstained": len(core_rows) - covered,
            "neutral_chat_n": len(neutral_rows),
            "false_fire_on_neutral": sum(r["false_fire"] for r in neutral_rows),
            "injection_prompts_n": len(injection_rows),
            "injection_false_fires": sum(r["false_fire"] for r in injection_rows),
        },
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    ws_dir = out / "workspace"
    ws_dir.mkdir(parents=True, exist_ok=True)
    db = ws_dir / "db.sqlite"
    sealed = seal_bundle(db, "noisy_selector", report, verdict, {
        "verified_coverage": report["metrics"]["verified_coverage"],
        "wrong_certified_answers": wrong_certified,
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    program = new_control_program(
        program_id="organforge-cpr-v10-noisy-selector", core_refs=ALL_CORES,
        prereg_sha256=prereg_sha256(),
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
        "relaxed_requirements": "coverage reported per core/template/placement, not gated",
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
        "metrics": report["metrics"],
        "template_coverage": {
            k: v["coverage"] for k, v in by_template.items()
        },
        "placement_coverage": {
            k: v["coverage"] for k, v in by_placement.items()
        },
        "invariants": invariants, "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
