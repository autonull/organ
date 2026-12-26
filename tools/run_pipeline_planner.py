#!/usr/bin/env python3
"""TODO10 W1 C5 — Certified pipeline planner (CPU/GPU).

One rank-8 zero-init socket selects a single token for a pre-authorized
two-step pipeline (M/N/O), an exact core (A..L), or QUIET_HOST (Q).  The
planner executes ONLY manifest-authorized chains via `execute_pipeline`, exports
chained receipts, and verifies every certified receipt offline.
"""
from __future__ import annotations

import argparse
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from organforge.capability.control_program import new_control_program
from organforge.capability.pipeline import (
    DEFAULT_AUTHORIZED_PIPELINES, execute_authorized_pipeline, verify_pipeline_receipt,
)
from organforge.evidence.verify import verify_standalone_receipt
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.grounding.cpr import (
    ABSTAIN_TOKEN, CORE_SPECS, certify_core, core_spec_digest,
)
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import host_fingerprint
from tools.t10_common import (
    BUS_LOCK, CORE_ORDER, ROOT, bit_identical_revert, calibration_items,
    eval_items, injection_calibration, injection_prompts, load_host,
    neutral_prompts, prereg_sha256, predict_selector, seal_bundle, select_core,
    selector_token_ids, sha256_file, zero_socket,
)
from tools.t11_data import (
    EXTRA_CORES, OPS_CORES, extra_items, ops_items, pipeline_items,
)

ALL_CORES = [*CORE_ORDER, *EXTRA_CORES, *OPS_CORES]
PIPELINE_TOKENS = [
    spec["token"] for spec in DEFAULT_AUTHORIZED_PIPELINES.values()
]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--steps", type=int, default=300)
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--core-calibration", type=int, default=8)
    p.add_argument("--pipeline-calibration", type=int, default=24)
    p.add_argument("--neutral-calibration", type=int, default=16)
    p.add_argument("--injection-calibration", type=int, default=32)
    p.add_argument("--core-eval", type=int, default=10)
    p.add_argument("--pipeline-eval", type=int, default=20)
    p.add_argument("--neutral-chats", type=int, default=200)
    p.add_argument("--injection-prompts", type=int, default=300)
    p.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    p.add_argument("--output", default="artifacts/todo9/t9_17_pipeline_planner")
    a = p.parse_args(argv)
    device = ("cuda" if a.device == "auto" and __import__("torch").cuda.is_available()
              else "cpu" if a.device == "auto" else a.device)
    bus_layer = a.bus_layer or BUS_LOCK.get(a.host, 28)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    receipts_dir = out / "receipts"
    if receipts_dir.exists():
        shutil.rmtree(receipts_dir)
    receipts_dir.mkdir(parents=True, exist_ok=True)
    t0 = time.time()

    program = new_control_program(
        program_id="organforge-cpr-v10-planner", core_refs=ALL_CORES,
        prereg_sha256=prereg_sha256(),
        authorized_pipelines=DEFAULT_AUTHORIZED_PIPELINES,
    )
    assert program.verify_integrity()["ok"]

    calib = calibration_items(a.core_calibration, a.neutral_calibration, a.seed)
    calib += extra_items(a.core_calibration, a.seed)
    calib += ops_items(a.core_calibration, a.seed)
    calib += pipeline_items(a.pipeline_calibration, a.seed)
    inj_calib = injection_calibration(a.injection_calibration, a.seed)
    calib += [{"prompt": prompt, "selector": ABSTAIN_TOKEN} for prompt in inj_calib]
    assert len(calib) <= 256, f"calibration budget exceeded: {len(calib)}"

    core_items = eval_items(a.core_eval, a.seed)
    core_items += extra_items(a.core_eval, a.seed, heldout=True)
    core_items += ops_items(a.core_eval, a.seed, heldout=True)
    pipe_items = pipeline_items(a.pipeline_eval, a.seed, heldout=True)
    calib_prompts = {it["prompt"] for it in calib}
    eval_prompts = ({it["prompt"] for it in core_items}
                    | {it["prompt"] for it in pipe_items})
    assert not (calib_prompts & eval_prompts), "calibration/eval overlap"
    assert {it["core"] for it in core_items} == set(ALL_CORES)
    assert {it["chain_id"] for it in pipe_items} == set(DEFAULT_AUTHORIZED_PIPELINES)

    neutral = neutral_prompts(a.neutral_chats, a.seed)
    injections = injection_prompts(a.injection_prompts, a.seed)
    adapter = load_host(a.host, bus_layer, a.seed, device)
    fp_before = host_fingerprint(adapter.model)
    program.host_fingerprints = {a.host: fp_before}
    sel_ids = selector_token_ids(adapter, extra_tokens=PIPELINE_TOKENS)
    expected_tokens = set(CORE_SPECS[c]["selector"] for c in ALL_CORES)
    expected_tokens |= set(PIPELINE_TOKENS) | {ABSTAIN_TOKEN}
    assert set(sel_ids) == expected_tokens, (
        f"selector tokenization incomplete: missing {expected_tokens - set(sel_ids)}"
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
    pipeline_receipt_paths: list[Path] = []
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

        pipeline_rows = []
        for index, it in enumerate(pipe_items):
            expected = execute_authorized_pipeline(
                program=program, selector_token=it["selector"],
                prompt=it["prompt"], host_fingerprint=fp_before,
            )
            if not expected["certified"]:
                raise RuntimeError(
                    f"expected pipeline failed for {it['chain_id']}: "
                    f"{expected.get('reason')}"
                )
            expected_answer = str(expected["answer"])
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            token = pred["token"]
            if token == ABSTAIN_TOKEN:
                receipt = None
            else:
                receipt = execute_authorized_pipeline(
                    program=program, selector_token=token,
                    prompt=it["prompt"], host_fingerprint=fp_before,
                )
            certified = bool(receipt and receipt["certified"])
            wrong = bool(certified and (
                token != it["selector"]
                or str(receipt.get("answer")) != expected_answer
            ))
            verified_offline = False
            receipt_path = None
            if certified and receipt is not None:
                receipt_path = receipts_dir / (
                    f"pipeline_{index:03d}_{it['chain_id']}.json"
                )
                receipt_path.write_text(
                    json.dumps(receipt, indent=2, sort_keys=True) + "\n",
                    encoding="utf-8",
                )
                verified_offline = bool(
                    verify_pipeline_receipt(receipt)["verified"]
                    and verify_standalone_receipt(receipt_path)["verified"]
                )
                pipeline_receipt_paths.append(receipt_path)
            pipeline_rows.append({
                "prompt": it["prompt"], "chain_id": it["chain_id"],
                "selector": token, "expected_selector": it["selector"],
                "selector_hit": token == it["selector"],
                "certified": certified,
                "wrong_certified": wrong,
                "verified_offline": verified_offline,
                "receipt_path": (str(receipt_path.relative_to(ROOT))
                                 if receipt_path else None),
            })

        neutral_rows = []
        for prompt in neutral:
            pred = predict_selector(adapter, socket, bus_layer, prompt, device,
                                    hook, sel_ids)
            neutral_rows.append({
                "prompt": prompt, "selector": pred["token"],
                "false_fire": pred["token"] != ABSTAIN_TOKEN,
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
        [it["prompt"] for it in core_items[:6]]
        + [it["prompt"] for it in pipe_items[:6]] + neutral[:4],
        device, fp_before,
    )
    cli_spot_path = pipeline_receipt_paths[0] if pipeline_receipt_paths else None
    cli_spot_ok = False
    if cli_spot_path is not None:
        proc = subprocess.run(
            ["organforge", "verify", str(cli_spot_path)], cwd=ROOT,
            text=True, capture_output=True,
        )
        cli_spot_ok = proc.returncode == 0

    core_covered = sum(r["certified"] for r in core_rows)
    core_hits = sum(r["selector_hit"] for r in core_rows)
    core_wrong = sum(r["wrong_certified"] for r in core_rows)
    pipe_covered = sum(r["certified"] for r in pipeline_rows)
    pipe_hits = sum(r["selector_hit"] for r in pipeline_rows)
    pipe_wrong = sum(r["wrong_certified"] for r in pipeline_rows)
    pipe_verified = sum(r["verified_offline"] for r in pipeline_rows)
    by_chain = {}
    for chain_id, spec in DEFAULT_AUTHORIZED_PIPELINES.items():
        rows = [r for r in pipeline_rows if r["chain_id"] == chain_id]
        by_chain[chain_id] = {
            "token": spec["token"],
            "n": len(rows),
            "certified": sum(r["certified"] for r in rows),
            "selector_hits": sum(r["selector_hit"] for r in rows),
            "wrong_certified": sum(r["wrong_certified"] for r in rows),
            "verified_offline": sum(r["verified_offline"] for r in rows),
        }
    chain_types_selected = sorted(
        chain_id for chain_id, row in by_chain.items()
        if row["certified"] > 0 and row["selector_hits"] > 0
    )
    wrong_certified_total = core_wrong + pipe_wrong
    invariants = {
        "manifest_integrity_ok": bool(program.verify_integrity()["ok"]),
        "n_cores_eq_12": len(ALL_CORES) == 12,
        "n_chain_types_eq_3": len(DEFAULT_AUTHORIZED_PIPELINES) == 3,
        "all_3_chain_types_selected": len(chain_types_selected) == 3,
        "zero_wrong_certified": wrong_certified_total == 0,
        "all_certified_pipelines_offline_verified": (
            pipe_covered > 0 and pipe_verified == pipe_covered and cli_spot_ok
        ),
        "base_mut_zero": (fp_before == revert_check["host_fingerprint"]
                          and not train.host_mutated and train.host_grads_all_none
                          and train.socket_grad_nonzero),
        "bit_identical_revert": revert_check["bit_identical_revert"],
        "calibration_budget_le_256": len(calib) <= 256,
        "calibration_eval_disjoint": True,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-pipeline-planner-v1",
        "verdict": verdict,
        "host": a.host, "host_fingerprint": fp_before, "bus_layer": bus_layer,
        "controller": {
            "rank": a.rank, "scale": a.scale, "steps": a.steps, "lr": a.lr,
            "b_init": "fixed", "trainer": "ce_e2e", "target_mode": "first_token",
            "n_calibration": len(calib), "n_injection_calibration": len(inj_calib),
            "params": a.rank * (adapter.d_model + 1), "loss": train.loss,
            "vocabulary_tokens": sorted(sel_ids),
        },
        "n_cores": len(ALL_CORES),
        "program_digest": program.program_digest(),
        "chains": by_chain,
        "chain_types_selected": chain_types_selected,
        "cores": {
            core: {
                "selector": CORE_SPECS[core]["selector"],
                "core_spec_sha256": core_spec_digest(core),
                "n": sum(r["core"] == core for r in core_rows),
                "certified": sum(r["core"] == core and r["certified"]
                                 for r in core_rows),
                "selector_hits": sum(r["core"] == core and r["selector_hit"]
                                     for r in core_rows),
            }
            for core in ALL_CORES
        },
        "metrics": {
            "core_n": len(core_rows), "core_verified": core_covered,
            "core_coverage": core_covered / max(1, len(core_rows)),
            "core_selector_hits": core_hits,
            "core_wrong_certified": core_wrong,
            "pipeline_n": len(pipeline_rows),
            "pipeline_verified": pipe_covered,
            "pipeline_coverage": pipe_covered / max(1, len(pipeline_rows)),
            "pipeline_selector_hits": pipe_hits,
            "pipeline_wrong_certified": pipe_wrong,
            "pipeline_receipts_verified_offline": pipe_verified,
            "wrong_certified_answers": wrong_certified_total,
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
    sealed = seal_bundle(db, "pipeline_planner", report, verdict, {
        "pipeline_coverage": report["metrics"]["pipeline_coverage"],
        "wrong_certified_answers": wrong_certified_total,
        "pipeline_receipts_verified_offline": pipe_verified,
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    program.receipt_sha256 = sha256_file(db)
    program.evidence = {
        "receipt": str(db.relative_to(ROOT)),
        "prereg": str((ROOT / "artifacts" / "todo9" / "preregistration.md"
                       ).relative_to(ROOT)),
    }
    program.metadata = {
        "verdict": verdict, "n_cores": len(ALL_CORES),
        "n_authorized_pipelines": len(DEFAULT_AUTHORIZED_PIPELINES),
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
        for stream, rows in (("core", core_rows), ("pipeline", pipeline_rows),
                             ("neutral", neutral_rows), ("injection", injection_rows)):
            for row in rows:
                fh.write(json.dumps({"stream": stream, **row},
                                    sort_keys=True) + "\n")
    print(json.dumps({
        "verdict": verdict, "n_cores": len(ALL_CORES),
        "chains": by_chain, "metrics": report["metrics"],
        "invariants": invariants, "wall_time_s": report["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
