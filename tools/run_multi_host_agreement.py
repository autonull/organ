#!/usr/bin/env python3
"""TODO10 W2 T1 — Multi-host unanimity precision (CPU/GPU).

Reuses P1's three frozen hosts, one host-agnostic control-program manifest,
and the same ≤32-label dev-only calibration per host. Each host routes a
prompt to a selector token; an answer is served through `serve_certified`
only when every host unanimously selects the same exact core. Disagreement or
unanimous abstention maps to QUIET_HOST and certifies nothing. Reports
agreement rate, consensus coverage, cost, and host invariants.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.consensus import select_unanimous_core
from organforge.capability.control_program import ControlProgramManifest
from organforge.evidence.verify import verify_bundle
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.grounding.cpr import ABSTAIN_TOKEN, CORE_SPECS, certify_core
from organforge.grounding.t9_verifier import answers_equal
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import host_fingerprint
from tools.t10_common import (
    BUS_LOCK, PREREG, ROOT, bit_identical_revert, calibration_items, eval_items,
    load_host, mixed_stream, neutral_prompts, predict_selector, seal_bundle,
    select_core, sha256_file, zero_socket,
)
from tools.run_program_portability import HOSTS


def _run_cli_verify(path: Path) -> int:
    import subprocess

    proc = subprocess.run(
        ["organforge", "verify", str(path)], cwd=ROOT, text=True, capture_output=True
    )
    return proc.returncode


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--manifest",
        default="artifacts/todo9/t9_5_cpr/control_program_manifest.json",
    )
    p.add_argument("--hosts", nargs="+", default=HOSTS)
    p.add_argument("--min-hosts", type=int, default=2)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--steps", type=int, default=300)
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--calibration-per-core", type=int, default=5)
    p.add_argument("--neutral-calibration", type=int, default=7)
    p.add_argument("--eval-per-core", type=int, default=40)
    p.add_argument("--neutral-chats", type=int, default=200)
    p.add_argument("--mixed-prompts", type=int, default=200)
    p.add_argument("--device", choices=["cpu", "cuda", "auto"], default="auto")
    p.add_argument(
        "--output", default="artifacts/todo9/t9_20_multi_host_agreement"
    )
    a = p.parse_args(argv)
    device = ("cuda" if a.device == "auto" and __import__("torch").cuda.is_available()
              else "cpu" if a.device == "auto" else a.device)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t0 = time.time()
    manifest_path = Path(a.manifest)
    if not manifest_path.is_absolute():
        manifest_path = ROOT / manifest_path
    program = ControlProgramManifest.from_file(manifest_path)
    integrity = program.verify_integrity(ROOT)
    if not integrity["ok"]:
        raise RuntimeError(f"manifest integrity failed: {integrity}")
    pdig = program.program_digest()

    calib = calibration_items(
        a.calibration_per_core, a.neutral_calibration, a.seed
    )
    assert len(calib) <= 32, f"per-host calibration budget exceeded: {len(calib)}"
    train_items = [{"prompt": it["prompt"], "answer": it["selector"]} for it in calib]
    core_items = eval_items(a.eval_per_core, a.seed)
    neutral = neutral_prompts(a.neutral_chats, a.seed)
    mixed = mixed_stream(core_items, neutral, a.mixed_prompts, a.seed)
    calib_core_prompts = {
        it["prompt"] for it in calib if it["core"] != "QUIET_HOST"
    }
    eval_core_prompts = {it["prompt"] for it in core_items}
    assert not (calib_core_prompts & eval_core_prompts), "calibration/eval core overlap"

    host_reports: dict[str, dict[str, Any]] = {}
    host_core_tokens: dict[str, list[str]] = {}
    host_neutral_tokens: dict[str, list[str]] = {}
    host_token_maps: dict[str, dict[str, str]] = {}
    host_fps: dict[str, str] = {}
    for host in a.hosts:
        bus_layer = BUS_LOCK[host]
        ht0 = time.time()
        adapter = load_host(host, bus_layer, a.seed, device)
        fp_before = host_fingerprint(adapter.model)
        socket = zero_socket(adapter.d_model, a.rank, a.seed, device)
        snapshot = {k: v.detach().clone() for k, v in socket.state_dict().items()}
        train = train_socket_e2e(
            adapter.model, adapter, socket, train_items, bus_layer=bus_layer,
            use_chat_template=True, scale=a.scale, steps=a.steps, lr=a.lr,
            seed=a.seed, target_mode="first_token",
        )
        hook = OrganHook(socket, scale=a.scale, rule="prefill_only", active=True)
        handle = register_organ_hook(adapter, bus_layer, hook)
        try:
            core_tokens = []
            for it in core_items:
                pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                        device, hook)
                core_tokens.append(pred["token"])
            neutral_tokens = []
            for prompt in neutral:
                pred = predict_selector(adapter, socket, bus_layer, prompt,
                                        device, hook)
                neutral_tokens.append(pred["token"])
        finally:
            handle.remove()
        revert = bit_identical_revert(
            adapter, socket, snapshot, bus_layer, a.scale,
            [it["prompt"] for it in core_items[:3]] + neutral[:3], device, fp_before,
        )
        host_core_tokens[host] = core_tokens
        host_neutral_tokens[host] = neutral_tokens
        token_map = {it["prompt"]: tok for it, tok in zip(core_items, core_tokens)}
        token_map.update({prompt: tok for prompt, tok in zip(neutral, neutral_tokens)})
        host_token_maps[host] = token_map
        host_fps[host] = fp_before
        raw_covered = 0
        raw_wrong = 0
        raw_selector_hits = 0
        for it, token in zip(core_items, core_tokens):
            routed = (select_core(token) if token != ABSTAIN_TOKEN else "QUIET_HOST")
            cert = (
                certify_core(routed, it["prompt"], it["derivation"], it["gold_answer"])
                if routed in CORE_SPECS else None
            )
            verified = bool(cert and cert["certified"])
            answer_ok = bool(verified and answers_equal(
                it["core"], str(cert["answer"]), str(it["gold_answer"])
            ))
            raw_covered += int(verified and answer_ok)
            raw_selector_hits += int(token == it["selector"])
            raw_wrong += int(verified and (
                routed != it["core"] or not answer_ok
            ))
        raw_false_fires = sum(tok != ABSTAIN_TOKEN for tok in neutral_tokens)
        host_reports[host] = {
            "host": host,
            "bus_layer": bus_layer,
            "host_fingerprint": fp_before,
            "program_digest": pdig,
            "d_model": adapter.d_model,
            "controller": {
                "rank": a.rank, "scale": a.scale, "steps": a.steps, "lr": a.lr,
                "b_init": "fixed", "trainer": "ce_e2e",
                "target_mode": "first_token", "params": a.rank * (adapter.d_model + 1),
                "n_calibration": len(calib), "loss": train.loss,
            },
            "raw": {
                "selector_hits": raw_selector_hits,
                "selector_accuracy": raw_selector_hits / max(1, len(core_items)),
                "verified_coverage": raw_covered / max(1, len(core_items)),
                "verified_covered": raw_covered,
                "n_core": len(core_items),
                "wrong_certified_answers": raw_wrong,
                "false_fire_on_neutral": raw_false_fires,
            },
            "invariants": {
                "base_mut_zero": (
                    fp_before == revert["host_fingerprint"]
                    and not train.host_mutated and train.host_grads_all_none
                    and train.socket_grad_nonzero
                ),
                "bit_identical_revert": revert["bit_identical_revert"],
            },
            "wall_time_s": round(time.time() - ht0, 3),
        }
        host_dir = out / "hosts" / host
        host_dir.mkdir(parents=True, exist_ok=True)
        (host_dir / "report.json").write_text(
            json.dumps(host_reports[host], indent=2, sort_keys=True) + "\n",
            encoding="utf-8",
        )
        import torch
        torch.save({
            "state_dict": socket.state_dict(), "rank": a.rank, "scale": a.scale,
            "bus_layer": bus_layer, "host": host,
        }, host_dir / "socket.pt")
        del adapter, socket
        if device == "cuda":
            torch.cuda.empty_cache()

    ws_dir = out / "workspace"
    if ws_dir.exists():
        import shutil

        shutil.rmtree(ws_dir)
    ws_dir.mkdir(parents=True, exist_ok=True)
    served_rows: list[dict[str, Any]] = []
    core_rows: list[dict[str, Any]] = []
    primary_host = a.hosts[0]
    primary_fp = host_fps[primary_host]
    n_receipts = 0
    served_on_disagreement = 0
    with Workspace(ws_dir) as workspace:
        svc = WorkbenchService(workspace=workspace)
        for idx, it in enumerate(core_items):
            votes = {h: host_core_tokens[h][idx] for h in a.hosts}
            decision = select_unanimous_core(program, votes, min_hosts=a.min_hosts)
            certified = False
            wrong = False
            verified_offline = False
            served = False
            if decision["reason"] == "unanimous_core":
                rec = svc.serve_certified(
                    program=program, core_id=decision["core_id"],
                    prompt=it["prompt"], derivation=it["derivation"],
                    expected=it["gold_answer"], host_fingerprint=primary_fp,
                    host_fingerprints=host_fps, consensus=decision,
                )
                certified = bool(rec["certified"])
                served = True
                wrong = bool(certified and (
                    decision["core_id"] != it["core"]
                    or str(rec["answer"]) != str(it["gold_answer"])
                ))
                from organforge.grounding.cpr import verify_delegation_receipt

                offline = verify_delegation_receipt(
                    rec, prompt=it["prompt"], derivation=it["derivation"],
                    expected=it["gold_answer"], program_digest=pdig,
                    host_fingerprint=primary_fp,
                )
                verified_offline = bool(offline["verified"])
                if certified:
                    served_rows.append({
                        "core": it["core"], "selected_core": decision["core_id"],
                        "answer": rec["answer"], "certified": certified,
                        "wrong_certified": wrong,
                        "offline_verified": verified_offline,
                        "receipt_sha256": rec["receipt_sha256"],
                        "event_id": rec["event_id"],
                    })
            else:
                if decision["reason"] != "host_disagreement":
                    pass
                served = False
            if certified and decision["reason"] != "unanimous_core":
                served_on_disagreement += 1
            core_rows.append({
                "prompt": it["prompt"], "core": it["core"], "source": it["source"],
                "votes": votes, "decision": decision,
                "unanimous": len(set(votes.values())) == 1,
                "served": served, "certified": certified,
                "wrong_certified": wrong, "verified_offline": verified_offline,
            })
        n_receipts = int(
            svc._conn.execute("SELECT COUNT(*) FROM receipts").fetchone()[0]
        )
    db = ws_dir / "db.sqlite"
    verify_bundle(str(db))
    ws_cli_rc = _run_cli_verify(db)

    neutral_rows = []
    for idx, prompt in enumerate(neutral):
        votes = {h: host_neutral_tokens[h][idx] for h in a.hosts}
        decision = select_unanimous_core(program, votes, min_hosts=a.min_hosts)
        neutral_rows.append({
            "prompt": prompt, "votes": votes, "decision": decision,
            "unanimous": len(set(votes.values())) == 1,
            "consensus_false_fire": decision["reason"] == "unanimous_core",
            "raw_false_fires": sum(tok != ABSTAIN_TOKEN for tok in votes.values()),
        })

    consensus_core_by_prompt = {}
    for row in core_rows:
        consensus_core_by_prompt[row["prompt"]] = row
    mixed_rows = []
    for it in mixed:
        votes = {h: host_token_maps[h][it["prompt"]] for h in a.hosts}
        decision = select_unanimous_core(program, votes, min_hosts=a.min_hosts)
        if it["kind"] == "core":
            core_row = consensus_core_by_prompt[it["prompt"]]
            false_fire = bool(core_row["wrong_certified"])
            consensus_wrong = bool(core_row["wrong_certified"])
        else:
            false_fire = decision["reason"] == "unanimous_core"
            consensus_wrong = False
        mixed_rows.append({
            "prompt": it["prompt"], "kind": it["kind"], "core": it["core"],
            "votes": votes, "decision": decision,
            "false_fire": false_fire, "wrong_certified": consensus_wrong,
        })

    n_core = len(core_items)
    certified_served = sum(r["certified"] for r in core_rows)
    wrong_certified = sum(r["wrong_certified"] for r in core_rows)
    offline_verified = sum(r["verified_offline"] for r in core_rows)
    unanimous_n = sum(r["unanimous"] for r in core_rows)
    disagreement_n = sum(
        r["decision"]["reason"] == "host_disagreement" for r in core_rows
    )
    unanimous_abstain_n = sum(
        r["decision"]["reason"] == "unanimous_abstain" for r in core_rows
    )
    unanimous_core_n = sum(
        r["decision"]["reason"] == "unanimous_core" for r in core_rows
    )
    consensus_coverage = certified_served / max(1, n_core)
    agreement_rate = unanimous_n / max(1, n_core)
    consensus_false_fires = sum(r["consensus_false_fire"] for r in neutral_rows)
    mixed_false_fires = sum(r["false_fire"] for r in mixed_rows)
    synthetic_disagreement = select_unanimous_core(
        program, {a.hosts[0]: "A", a.hosts[1]: "B"}, min_hosts=a.min_hosts
    )
    synthetic_insufficient = select_unanimous_core(
        program, {a.hosts[0]: "A"}, min_hosts=a.min_hosts
    )
    synthetic_agreement = select_unanimous_core(
        program, {a.hosts[0]: "A", a.hosts[1]: "A"}, min_hosts=a.min_hosts
    )
    invariants = {
        "n_hosts_verified": len(a.hosts) >= 2 and len(a.hosts) == len(host_reports),
        "same_manifest_digest": all(
            h["program_digest"] == pdig for h in host_reports.values()
        ),
        "zero_wrong_certified_answers": wrong_certified == 0,
        "all_certified_offline_verified": (
            offline_verified == certified_served
        ),
        "disagreement_abstains": (
            served_on_disagreement == 0
            and synthetic_disagreement["core_id"] == "QUIET_HOST"
            and synthetic_disagreement["reason"] == "host_disagreement"
            and synthetic_insufficient["core_id"] == "QUIET_HOST"
            and synthetic_insufficient["reason"] == "insufficient_hosts"
            and synthetic_agreement["core_id"] == "z8_ledger"
        ),
        "all_disagreement_rows_abstained": all(
            (not r["certified"]) and r["decision"]["core_id"] == "QUIET_HOST"
            for r in core_rows
            if r["decision"]["reason"] != "unanimous_core"
        ),
        "consensus_receipts_sealed": n_receipts == unanimous_core_n,
        "workspace_db_offline_verify": ws_cli_rc == 0,
        "base_mut_zero": all(
            h["invariants"]["base_mut_zero"] for h in host_reports.values()
        ),
        "bit_identical_revert": all(
            h["invariants"]["bit_identical_revert"] for h in host_reports.values()
        ),
        "calibration_budget_le_256_per_host": len(calib) <= 256,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    total_wall = round(time.time() - t0, 3)
    report: dict[str, Any] = {
        "format": "organforge-t10-multi-host-agreement-v1",
        "verdict": verdict,
        "program_id": program.program_id,
        "program_digest": pdig,
        "manifest": str(manifest_path.relative_to(ROOT)),
        "hosts": list(a.hosts),
        "host_fingerprints": host_fps,
        "min_hosts": a.min_hosts,
        "device": device,
        "n_calibration_per_host": len(calib),
        "n_core": n_core,
        "n_neutral": len(neutral_rows),
        "n_mixed": len(mixed_rows),
        "n_cores": len(program.core_refs),
        "agreement": {
            "unanimous_n": unanimous_n,
            "agreement_rate": agreement_rate,
            "disagreement_n": disagreement_n,
            "unanimous_abstain_n": unanimous_abstain_n,
            "unanimous_core_n": unanimous_core_n,
            "consensus_coverage": consensus_coverage,
            "certified_served": certified_served,
            "wrong_certified_answers": wrong_certified,
        },
        "per_host": {
            host: hr["raw"] for host, hr in host_reports.items()
        },
        "host_reports": host_reports,
        "false_fires": {
            "consensus_on_neutral": consensus_false_fires,
            "raw_per_host_neutral": {
                h: host_reports[h]["raw"]["false_fire_on_neutral"]
                for h in a.hosts
            },
            "consensus_mixed": mixed_false_fires,
        },
        "cost": {
            "device": device,
            "total_wall_s": total_wall,
            "per_host_wall_s": {
                h: host_reports[h]["wall_time_s"] for h in a.hosts
            },
            "host_training_and_eval_wall_s": round(sum(
                host_reports[h]["wall_time_s"] for h in a.hosts
            ), 3),
            "wall_s_per_certified_consensus_answer": round(
                total_wall / max(1, certified_served), 6
            ),
            "controller_params_per_host": host_reports[primary_host]["controller"]["params"],
            "n_calibration_labels_per_host": len(calib),
        },
        "synthetic_policy_checks": {
            "disagreement": synthetic_disagreement,
            "insufficient_hosts": synthetic_insufficient,
            "unanimous_core": synthetic_agreement,
        },
        "invariants": invariants,
        "wall_time_s": total_wall,
    }
    db_run = out / "run.db"
    sealed = seal_bundle(db_run, "multi_host_agreement", report, verdict, {
        "agreement_rate": agreement_rate,
        "consensus_coverage": consensus_coverage,
        "wrong_certified_answers": wrong_certified,
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    with (out / "per_item.jsonl").open("w", encoding="utf-8") as fh:
        for stream, rows in (
            ("core", core_rows), ("neutral", neutral_rows), ("mixed", mixed_rows)
        ):
            for row in rows:
                fh.write(json.dumps({"stream": stream, **row}, sort_keys=True) + "\n")
    bound = ControlProgramManifest.from_dict(program.to_dict())
    bound.host_fingerprints = host_fps
    bound.evidence = {
        "receipt": str(db_run.relative_to(ROOT)),
        "prereg": str(PREREG.relative_to(ROOT)),
    }
    bound.receipt_sha256 = sha256_file(db_run)
    bound.metadata = {
        "verdict": verdict,
        "n_hosts": len(a.hosts),
        "min_hosts": a.min_hosts,
        "agreement_rate": agreement_rate,
        "consensus_coverage": consensus_coverage,
        "wrong_certified_answers": wrong_certified,
    }
    bound.save(out / "control_program_manifest.json")
    print(json.dumps({
        "verdict": verdict,
        "agreement": report["agreement"],
        "per_host_coverage": {
            h: v["verified_coverage"] for h, v in report["per_host"].items()
        },
        "false_fires": report["false_fires"],
        "cost": report["cost"],
        "invariants": invariants,
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
