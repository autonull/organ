#!/usr/bin/env python3
"""TODO10 P1 — Program portability: the manifest transfers, the tensor does not.

Mounts one host-agnostic `ControlProgramManifest` on three frozen hosts, each
with a fresh rank-8 zero-init socket trained on ≤32 dev-only calibration labels
per host. Measures certified accuracy on identical held-out core items, neutral
false fires, BaseMut=0, bit-identical revert, and host fingerprints.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from organforge.capability.control_program import ControlProgramManifest
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import host_fingerprint

from tools.t10_common import (
    BUS_LOCK, CORE_ORDER, ROOT, bit_identical_revert, calibration_items,
    eval_items, load_host, mixed_stream, neutral_prompts, predict_selector,
    seal_bundle, sha256_file, verify_selectors_and_cores, zero_socket,
)

HOSTS = ["SmolLM2-135M-Instruct", "SmolLM2-360M", "Qwen2.5-0.5B-Instruct"]


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--manifest", default="artifacts/todo9/t9_5_cpr/control_program_manifest.json")
    p.add_argument("--hosts", nargs="+", default=HOSTS)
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
    p.add_argument("--output", default="artifacts/todo9/t9_6_program_portability")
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
        raise RuntimeError(f"source program manifest integrity failed: {integrity}")

    calib = calibration_items(a.calibration_per_core, a.neutral_calibration, a.seed)
    assert len(calib) <= 32, f"per-host calibration budget exceeded: {len(calib)}"
    train_items = [{"prompt": it["prompt"], "answer": it["selector"]} for it in calib]
    core_items = eval_items(a.eval_per_core, a.seed)
    neutral = neutral_prompts(a.neutral_chats, a.seed)
    mixed = mixed_stream(core_items, neutral, a.mixed_prompts, a.seed)

    hosts: dict[str, dict[str, Any]] = {}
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
        measured = verify_selectors_and_cores(
            adapter, socket, bus_layer, a.scale, device, core_items, neutral, mixed
        )
        revert = bit_identical_revert(
            adapter, socket, snapshot, bus_layer, a.scale,
            [it["prompt"] for it in core_items[:3]] + neutral[:3], device, fp_before
        )
        host_dir = out / host
        host_dir.mkdir(parents=True, exist_ok=True)
        ws_dir = host_dir / "workspace"
        ws_dir.mkdir(parents=True, exist_ok=True)
        report = {
            "format": "organforge-t10-portability-host-v1",
            "program_digest": program.program_digest(),
            "host": host,
            "host_fingerprint": fp_before,
            "d_model": adapter.d_model,
            "bus_layer": bus_layer,
            "n_calibration": len(calib),
            "controller": {"rank": a.rank, "scale": a.scale, "steps": a.steps,
                           "lr": a.lr, "b_init": "fixed", "trainer": "ce_e2e",
                           "target_mode": "first_token", "loss": train.loss},
            "verified_covered": measured["verified_covered"],
            "n_core": measured["n_core"],
            "verified_coverage": measured["verified_coverage"],
            "accuracy_on_covered": measured["accuracy_on_covered"],
            "selector_hits": measured["selector_hits"],
            "unverified_delegations": measured["unverified_delegations"],
            "wrong_certified_answers": measured["wrong_certified_answers"],
            "false_fire_on_neutral": measured["false_fire_on_neutral"],
            "mixed_false_fires": measured["mixed_false_fires"],
            "by_core": measured["by_core"],
            "invariants": {
                "base_mut_zero": (fp_before == revert["host_fingerprint"]
                                  and not train.host_mutated
                                  and train.host_grads_all_none
                                  and train.socket_grad_nonzero),
                "bit_identical_revert": revert["bit_identical_revert"],
                "zero_false_fires": (measured["false_fire_on_neutral"] == 0
                                     and measured["mixed_false_fires"] == 0),
                "zero_wrong_certified": measured["wrong_certified_answers"] == 0,
            },
            "wall_time_s": round(time.time() - ht0, 3),
        }
        db = ws_dir / "db.sqlite"
        sealed = seal_bundle(db, "program_portability_host", report, "PASS", {
            "verified_coverage": measured["verified_coverage"],
            "false_fire_on_neutral": measured["false_fire_on_neutral"],
        })
        report["receipt_sha256"] = sealed["receipt_sha256"]
        (host_dir / "report.json").write_text(json.dumps(report, indent=2, sort_keys=True) + "\n")
        import torch
        torch.save({"state_dict": socket.state_dict(), "host": host, "rank": a.rank,
                    "bus_layer": bus_layer, "scale": a.scale}, host_dir / "socket.pt")
        hosts[host] = {
            **report,
            "workspace_db": str(db.relative_to(ROOT)),
            "receipt_sha256": sealed["receipt_sha256"],
        }
        del adapter, socket
        if device == "cuda":
            import torch
            torch.cuda.empty_cache()

    accuracies = [h["verified_coverage"] for h in hosts.values()]
    spread_pp = round((max(accuracies) - min(accuracies)) * 100.0, 6)
    invariants = {
        "n_hosts_verified": len(hosts) >= 3,
        "same_manifest_digest": all(h["program_digest"] == program.program_digest()
                                    for h in hosts.values()),
        "zero_false_fires": all(h["invariants"]["zero_false_fires"] for h in hosts.values()),
        "zero_wrong_certified": all(h["invariants"]["zero_wrong_certified"] for h in hosts.values()),
        "base_mut_zero": all(h["invariants"]["base_mut_zero"] for h in hosts.values()),
        "bit_identical_revert": all(h["invariants"]["bit_identical_revert"] for h in hosts.values()),
        "certified_accuracy_spread_zero_pp": spread_pp == 0.0,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    summary = {
        "format": "organforge-t10-program-portability-v1",
        "verdict": verdict,
        "program_id": program.program_id,
        "program_digest": program.program_digest(),
        "source_manifest": str(manifest_path.relative_to(ROOT)),
        "n_calibration_per_host": len(calib),
        "n_core_items": len(core_items),
        "accuracies": {h: v["verified_coverage"] for h, v in hosts.items()},
        "certified_accuracy_spread_pp": spread_pp,
        "host_fingerprints": {h: v["host_fingerprint"] for h, v in hosts.items()},
        "hosts": hosts,
        "invariants": invariants,
        "wall_time_s": round(time.time() - t0, 3),
    }
    main_db = out / "run.db"
    sealed_main = seal_bundle(main_db, "program_portability", summary, verdict, {
        "spread_pp": spread_pp,
        "n_hosts": len(hosts),
    })
    summary["receipt_sha256"] = sealed_main["receipt_sha256"]

    bound = ControlProgramManifest.from_dict(program.to_dict())
    bound.host_fingerprints = {h: v["host_fingerprint"] for h, v in hosts.items()}
    bound.evidence = {"receipt": str(main_db.relative_to(ROOT)),
                      "prereg": str((ROOT / "artifacts" / "todo9" / "preregistration.md").relative_to(ROOT))}
    bound.receipt_sha256 = sha256_file(main_db)
    bound.metadata = {"verdict": verdict, "n_hosts": len(hosts),
                      "spread_pp": spread_pp, "host_receipts": {
                          h: v["receipt_sha256"] for h, v in hosts.items()}}
    bound.save(out / "control_program_manifest.json")
    (out / "summary.json").write_text(json.dumps(summary, indent=2, sort_keys=True) + "\n")
    print(json.dumps({
        "verdict": verdict,
        "accuracies": summary["accuracies"],
        "spread_pp": spread_pp,
        "invariants": invariants,
        "wall_time_s": summary["wall_time_s"],
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
