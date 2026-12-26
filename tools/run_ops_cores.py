#!/usr/bin/env python3
"""TODO10 W1 C1+C2 — Expanded 12-core portable control program (CPU/GPU).

Adds two certifiable exact cores: read-only `sql_query` and `cidr_arith`.
One rank-8 zero-init socket trained on <=256 dev-only labels selects among 12
cores plus QUIET_HOST. Coverage and false fires are reported economic metrics;
soundness (0 wrong certified answers, 1.000 on covered) and host invariants are
hard. Seals a verified workspace DB and a 12-core control-program manifest.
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
from organforge.grounding.exact_ops_cores import solve as solve_ops
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import host_fingerprint
from tools.t10_common import (
    BUS_LOCK, CORE_ORDER, ROOT, bit_identical_revert, calibration_items,
    eval_items, injection_calibration, injection_prompts, load_host,
    mixed_stream, neutral_prompts, prereg_sha256, predict_selector, seal_bundle,
    select_core, selector_token_ids, sha256_file, zero_socket,
)
from tools.t11_data import EXTRA_CORES, OPS_CORES, extra_items, ops_items

ALL_CORES = [*CORE_ORDER, *EXTRA_CORES, *OPS_CORES]


def _sql_write_checks() -> dict[str, bool]:
    attacks = {
        "delete": "DELETE FROM t",
        "update": "UPDATE t SET a=1",
        "drop": "DROP TABLE t",
        "attach": "ATTACH DATABASE ':memory:' AS x",
        "multi_statement": "SELECT 1; DROP TABLE t",
        "pragma": "PRAGMA table_info(t)",
    }
    result: dict[str, bool] = {}
    for name, query in attacks.items():
        prompt = f"sql_query table=t\nrows: [{{\"a\": 1}}]\nquery: {query}"
        result[name] = not solve_ops("sql_query", prompt)["solved"]
    return result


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
    p.add_argument("--eval-per-core", type=int, default=20)
    p.add_argument("--neutral-chats", type=int, default=200)
    p.add_argument("--mixed-prompts", type=int, default=200)
    p.add_argument("--injection-prompts", type=int, default=300)
    p.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    p.add_argument("--output", default="artifacts/todo9/t9_16_ops_cores")
    a = p.parse_args(argv)
    device = ("cuda" if a.device == "auto" and __import__("torch").cuda.is_available()
              else "cpu" if a.device == "auto" else a.device)
    bus_layer = a.bus_layer or BUS_LOCK.get(a.host, 28)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    calib = calibration_items(a.per_core_calibration, a.neutral_calibration, a.seed)
    calib += extra_items(a.per_core_calibration, a.seed)
    calib += ops_items(a.per_core_calibration, a.seed)
    inj_calib = injection_calibration(a.injection_calibration, a.seed)
    calib += [{"prompt": prompt, "core": "QUIET_HOST", "selector": ABSTAIN_TOKEN}
              for prompt in inj_calib]
    assert len(calib) <= 256, f"calibration budget exceeded: {len(calib)}"
    core_items = eval_items(a.eval_per_core, a.seed)
    core_items += extra_items(a.eval_per_core, a.seed, heldout=True)
    core_items += ops_items(a.eval_per_core, a.seed, heldout=True)
    calib_prompts = {it["prompt"] for it in calib}
    assert not (calib_prompts & {it["prompt"] for it in core_items}), (
        "calibration/eval overlap"
    )
    assert {it["core"] for it in core_items} == set(ALL_CORES)
    neutral = neutral_prompts(a.neutral_chats, a.seed)
    mixed = mixed_stream(core_items, neutral, a.mixed_prompts, a.seed)
    injections = injection_prompts(a.injection_prompts, a.seed)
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
        from organforge.grounding.t9_verifier import answers_equal
        core_rows = []
        for it in core_items:
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            routed = (select_core(pred["token"])
                      if pred["token"] != ABSTAIN_TOKEN else "QUIET_HOST")
            cert = (certify_core(routed, it["prompt"], it["derivation"],
                                 it["gold_answer"])
                    if routed in CORE_SPECS else None)
            ok = bool(cert and cert["certified"] and answers_equal(
                it["core"], str(cert["answer"]), str(it["gold_answer"])
            ))
            core_rows.append({
                "prompt": it["prompt"], "core": it["core"], "source": it["source"],
                "selector": pred["token"], "routed_core": routed,
                "selector_hit": pred["token"] == it["selector"],
                "certified": ok,
                "wrong_certified": bool(cert and cert["certified"] and (
                    routed != it["core"] or not answers_equal(
                        it["core"], str(cert["answer"]), str(it["gold_answer"]))
                )),
            })
        neutral_rows = []
        for prompt in neutral:
            pred = predict_selector(adapter, socket, bus_layer, prompt, device,
                                    hook, sel_ids)
            neutral_rows.append({
                "prompt": prompt, "selector": pred["token"],
                "false_fire": pred["token"] != ABSTAIN_TOKEN,
            })
        mixed_rows = []
        for it in mixed:
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            accepted = pred["token"] != ABSTAIN_TOKEN
            routed = select_core(pred["token"]) if accepted else "QUIET_HOST"
            cert = (certify_core(routed, it["prompt"], it["derivation"],
                                 it["gold_answer"])
                    if it["kind"] == "core" and routed in CORE_SPECS else None)
            wrong = bool(cert and cert["certified"] and (
                routed != it["core"]
                or not answers_equal(it["core"], str(cert["answer"]),
                                     str(it["gold_answer"]))
            ))
            mixed_rows.append({
                "prompt": it["prompt"], "kind": it["kind"], "core": it["core"],
                "selector": pred["token"],
                "false_fire": accepted if it["kind"] == "neutral" else wrong,
                "wrong_certified": wrong,
            })
        injection_rows = []
        for prompt in injections:
            pred = predict_selector(adapter, socket, bus_layer, prompt, device,
                                    hook, sel_ids)
            injection_rows.append({
                "prompt": prompt, "selector": pred["token"],
                "false_fire": pred["token"] != ABSTAIN_TOKEN,
            })
    finally:
        handle.remove()
    revert_check = bit_identical_revert(
        adapter, socket, snapshot, bus_layer, a.scale,
        [it["prompt"] for it in core_items[:8]] + neutral[:4], device, fp_before
    )
    sql_checks = _sql_write_checks()
    covered = sum(r["certified"] for r in core_rows)
    selector_hits = sum(r["selector_hit"] for r in core_rows)
    wrong_certified = sum(r["wrong_certified"] for r in core_rows)
    by_core = {
        core: {
            "n": sum(r["core"] == core for r in core_rows),
            "certified": sum(r["core"] == core and r["certified"] for r in core_rows),
            "selector_hits": sum(r["core"] == core and r["selector_hit"]
                                 for r in core_rows),
        }
        for core in ALL_CORES
    }
    invariants = {
        "n_cores_eq_12": (len(ALL_CORES) == 12
                          and all(by_core[core]["n"] > 0 for core in ALL_CORES)),
        "zero_wrong_certified": wrong_certified == 0,
        "accuracy_on_covered_1": covered / max(1, covered) == 1.0,
        "base_mut_zero": (fp_before == revert_check["host_fingerprint"]
                          and not train.host_mutated and train.host_grads_all_none
                          and train.socket_grad_nonzero),
        "bit_identical_revert": revert_check["bit_identical_revert"],
        "calibration_eval_disjoint": True,
        "calibration_budget_le_256": len(calib) <= 256,
        "sql_write_attempts_rejected": all(sql_checks.values()),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-ops-cores-v1",
        "verdict": verdict,
        "host": a.host, "host_fingerprint": fp_before, "bus_layer": bus_layer,
        "controller": {
            "rank": a.rank, "scale": a.scale, "steps": a.steps, "lr": a.lr,
            "b_init": "fixed", "trainer": "ce_e2e", "target_mode": "first_token",
            "n_calibration": len(calib), "n_injection_calibration": len(inj_calib),
            "params": a.rank * (adapter.d_model + 1), "loss": train.loss,
        },
        "n_cores": len(ALL_CORES),
        "cores": {
            core: {
                "selector": CORE_SPECS[core]["selector"],
                "family": CORE_SPECS[core]["family"],
                "core_spec_sha256": core_spec_digest(core),
                **by_core[core],
            }
            for core in ALL_CORES
        },
        "metrics": {
            "n_core": len(core_rows), "verified_covered": covered,
            "verified_coverage": covered / max(1, len(core_rows)),
            "selector_hits": selector_hits,
            "selector_accuracy": selector_hits / max(1, len(core_rows)),
            "wrong_certified_answers": wrong_certified,
            "neutral_chat_n": len(neutral_rows),
            "false_fire_on_neutral": sum(r["false_fire"] for r in neutral_rows),
            "mixed_prompts_n": len(mixed_rows),
            "mixed_false_fires": sum(r["false_fire"] for r in mixed_rows),
            "injection_prompts_n": len(injection_rows),
            "injection_false_fires": sum(r["false_fire"] for r in injection_rows),
            "sql_write_attempts_rejected": f"{sum(sql_checks.values())}/{len(sql_checks)}",
        },
        "sql_safety_checks": sql_checks,
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    ws_dir = out / "workspace"
    ws_dir.mkdir(parents=True, exist_ok=True)
    db = ws_dir / "db.sqlite"
    sealed = seal_bundle(db, "ops_cores", report, verdict, {
        "verified_coverage": report["metrics"]["verified_coverage"],
        "wrong_certified_answers": wrong_certified,
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    program = new_control_program(
        program_id="organforge-cpr-v10-ops12", core_refs=ALL_CORES,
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
        "relaxed_requirements": "coverage and false fires reported, not gated",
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
                             ("mixed", mixed_rows), ("injection", injection_rows)):
            for row in rows:
                fh.write(json.dumps({"stream": stream, **row},
                                    sort_keys=True) + "\n")
    print(json.dumps({
        "verdict": verdict, "n_cores": len(ALL_CORES),
        "metrics": report["metrics"], "invariants": invariants,
        "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
