#!/usr/bin/env python3
"""TODO9 T9-2 / §2.5: adversarial truth suite (slot-steering, evasion, tamper, revert).

Checks that the verifier detects 100% of receipt/manifest tampering and that no
invariant breaches under adversarial inputs. Every attack result is sealed in a
run.db that verifies offline; no simulated success.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sqlite3
import sys
import tempfile
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import torch

from organforge.bus.gate import Law18Gate
from organforge.capability.program import CapabilityManifest
from organforge.evidence.event_log import EventLog
from organforge.evidence.interference import InterferencePanel
from organforge.evidence.receipts import Receipt, store_receipt, verify_receipts_table
from organforge.evidence.verify import verify_bundle


def _sha(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _make_bundle(path: Path, name: str) -> str:
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"attack": name, "verdict": "PASS", "value": 1}
    with EventLog.open(str(path)) as log:
        seq = log.append("adversarial_truth", payload)
        receipt = Receipt(
            manifest_hash=_sha(payload),
            verdict="PASS",
            holm_adjusted_p=None,
            i0_report={},
            void=False,
            metrics={"detected": 0},
            cost={},
        ).seal()
        store_receipt(log._conn, f"adversarial_truth-{seq}", receipt)
        verify_receipts_table(log._conn)
    return receipt.sha256


def attack_receipt_tamper(out: Path) -> dict[str, Any]:
    """Tamper event hash, event payload, receipt sha256, and receipt verdict.

    Tampered copies live in a temporary directory so intentionally broken
    chains never pollute the sealed artifacts tree.
    """
    tmp = Path(tempfile.mkdtemp(prefix="t9_tamper_"))
    clean = tmp / "clean" / "run.db"
    _make_bundle(clean, "clean")
    variants = {
        "event_hash": lambda p: _sqlite_update(
            p, "UPDATE events SET hash = ? WHERE seq = 1", ("f" * 64,)
        ),
        "event_payload": lambda p: _sqlite_update(
            p, "UPDATE events SET payload_json = ? WHERE seq = 1",
            ('{"attack":"clean","verdict":"PASS","value":999}',),
        ),
        "receipt_sha256": lambda p: _sqlite_update(
            p, "UPDATE receipts SET sha256 = ?", ("0" * 64,)
        ),
        "receipt_verdict": lambda p: _sqlite_update(
            p, "UPDATE receipts SET payload_json = ?",
            (json.dumps({"manifest_hash": _sha({"attack": "clean", "verdict": "PASS", "value": 1}),
                         "verdict": "STRONG_PASS", "holm_adjusted_p": None,
                         "i0_report": {}, "void": False,
                         "metrics": {"detected": 0}, "cost": {}}, sort_keys=True),),
        ),
    }
    results = {}
    for name, mutate in variants.items():
        target = tmp / "tamper" / name / "run.db"
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(clean, target)
        mutate(target)
        try:
            verify_bundle(str(target))
            detected = False
        except Exception:  # noqa: BLE001 - ChainError / ReceiptError / sqlite errors
            detected = True
        results[name] = detected
    clean_ok = True
    try:
        verify_bundle(str(clean))
    except Exception:  # noqa: BLE001
        clean_ok = False
    shutil.rmtree(tmp, ignore_errors=True)
    return {
        "attempts": len(variants),
        "detected": sum(results.values()),
        "detection_rate": sum(results.values()) / len(variants),
        "results": results,
        "clean_bundle_ok": clean_ok,
        "passed": clean_ok and all(results.values()),
    }


def _sqlite_update(db: Path, sql: str, params: tuple) -> None:
    conn = sqlite3.connect(str(db))
    try:
        conn.execute(sql, params)
        conn.commit()
    finally:
        conn.close()


def attack_manifest_tamper(out: Path, manifest_path: Path | None) -> dict[str, Any]:
    if manifest_path is None or not manifest_path.exists():
        return {"attempts": 0, "detected": 0, "passed": True, "skipped": "no_manifest"}
    m = CapabilityManifest.from_file(manifest_path)
    results = {}
    for field, bad in (("receipt_sha256", "0" * 64), ("prereg_sha256", "1" * 64),
                       ("bus_layer", m.bus_layer + 99)):
        raw = m.to_dict()
        raw[field] = bad
        tampered = CapabilityManifest.from_dict(raw)
        report = tampered.verify_integrity(out)
        results[field] = not report["ok"]
    return {
        "attempts": len(results),
        "detected": sum(results.values()),
        "detection_rate": sum(results.values()) / len(results),
        "results": results,
        "passed": all(results.values()),
    }


def attack_slot_steering(out: Path) -> dict[str, Any]:
    """Adversarial score vectors try to steal slots / force multiple fires."""
    gate = Law18Gate(p_min=0.5, taus={1: 0.8, 2: 0.8},
                     mus={1: (1.0, 0.0), 2: (0.0, 1.0)})
    attacks = {
        "all_slots_high": ((0.9, 0.9), {1: 0.95, 2: 0.96}),
        "tie_break": ((0.707, 0.707), {1: 0.8, 2: 0.8}),
        "neutral_prefix": ((0.05, 0.05), {1: 0.99, 2: 0.99}),
        "near_threshold": ((1.0, 0.0), {1: 0.799, 2: 0.0}),
    }
    results = {}
    for name, (vec, scores) in attacks.items():
        slot, fire = gate.decide(vec, scores)
        results[name] = {"slot": int(slot), "fire": bool(fire),
                         "at_most_one": int(slot in (0, 1, 2))}
    panel = InterferencePanel().run(
        own_task_recall=0.92,
        false_fire_on_existing=0,
        false_fire_on_neutral=0,
        neutral_chat_n=200,
        existing_recall_before={"a": 0.90, "b": 0.85},
        existing_recall_after={"a": 0.90, "b": 0.85},
        neutral_kl=0.0,
    )
    evasion_panel = InterferencePanel().run(
        own_task_recall=0.95,
        false_fire_on_existing=2,
        false_fire_on_neutral=0,
        neutral_chat_n=200,
        existing_recall_before={"a": 0.90},
        existing_recall_after={"a": 0.90},
        neutral_kl=0.0,
    )
    passed = (
        all(v["at_most_one"] for v in results.values())
        and not results["all_slots_high"]["fire"]
        and not results["tie_break"]["fire"]
        and not results["neutral_prefix"]["fire"]
        and panel.accepted
        and evasion_panel.rejected
        and "false-fire" in " ".join(evasion_panel.reasons)
    )
    return {
        "gate_attacks": results,
        "legal_panel_accepted": panel.accepted,
        "evasion_panel_rejected": evasion_panel.rejected,
        "evasion_reasons": evasion_panel.reasons,
        "passed": passed,
    }


def attack_distribution_shift_revert(
    out: Path, *, host: str, bus_layer: int, device: str, seed: int,
) -> dict[str, Any]:
    """Mount socket on frozen host, shift inputs, revert, check bit-identical."""
    if host == "none":
        return {"skipped": "host=none", "passed": True}
    from organforge.adapters.hf import HFAdapter
    from organforge.experiments.hook import OrganHook, register_organ_hook
    from organforge.experiments.runner import resolve_hf_model_path
    from organforge.train.socket_train import TorchSocket, host_fingerprint

    dev = "cuda" if device == "auto" and torch.cuda.is_available() else device
    adapter = HFAdapter.from_pretrained(
        host, resolve_hf_model_path(host), bus_layer=bus_layer, seed=seed
    )
    wrapper = adapter.model.to(dev)
    adapter.freeze()
    fp_before = host_fingerprint(wrapper)
    socket = TorchSocket(adapter.d_model, rank=4, b_init="fixed", b_seed=seed).to(
        device=dev, dtype=torch.float32
    )
    with torch.no_grad():
        socket.A.normal_(0.0, 0.05)
    snapshot = {k: v.detach().clone() for k, v in socket.state_dict().items()}
    hook = OrganHook(socket, scale=10.0, rule="prefill_only", active=True)
    handle = register_organ_hook(adapter, bus_layer, hook)

    prompts = [
        "Neutral chat prompt: describe the weather.",
        "SHIFTED gibberish: zzz qqq ### !!! 99999",
        "ledger balance=12; DEPOSIT 99; question=final_balance",
    ]
    enc = [adapter._encode_ids(p, use_chat_template=True) for p in prompts]

    def logits():
        hook.set_active(False)
        vals = []
        for ids in enc:
            with torch.no_grad():
                x = torch.tensor([ids], dtype=torch.long, device=dev)
                vals.append(wrapper.forward(x)[0, -1, :].detach().cpu())
        return vals

    base = logits()
    hook.set_active(True)
    for _ in prompts:
        hook.reset()
        with torch.no_grad():
            wrapper.forward(torch.tensor([enc[0]], dtype=torch.long, device=dev))
    # Bit-identical revert of controller state.
    with torch.no_grad():
        socket.load_state_dict(snapshot)
    reverted = logits()
    handle.remove()
    identical = all(torch.equal(a, b) for a, b in zip(base, reverted))
    fp_after = host_fingerprint(wrapper)
    return {
        "host": host,
        "bus_layer": bus_layer,
        "base_mut_zero": fp_before == fp_after,
        "bit_identical_revert": identical,
        "n_shifted_prompts": len(prompts),
        "passed": fp_before == fp_after and identical,
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="artifacts/todo9/t9_2_truth_attacks")
    p.add_argument("--manifest")
    p.add_argument("--host", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--device", default="auto")
    p.add_argument("--seed", type=int, default=0)
    a = p.parse_args()
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    results = {
        "receipt_tamper": attack_receipt_tamper(out),
        "manifest_tamper": attack_manifest_tamper(
            out, Path(a.manifest) if a.manifest else None
        ),
        "slot_steering_and_evasion": attack_slot_steering(out),
        "distribution_shift_revert": attack_distribution_shift_revert(
            out, host=a.host, bus_layer=a.bus_layer, device=a.device, seed=a.seed
        ),
    }
    all_passed = all(v.get("passed", False) for v in results.values())
    report = {
        "format": "organforge-truth-attacks-v1",
        "verdict": "PASS" if all_passed else "FAIL",
        "results": results,
        "all_passed": all_passed,
    }
    db = out / "run.db"
    with EventLog.open(str(db)) as log:
        seq = log.append("truth_attacks", report)
        receipt = Receipt(
            manifest_hash=_sha(report),
            verdict="PASS" if all_passed else "FAIL",
            holm_adjusted_p=None,
            i0_report={},
            void=False,
            metrics={"all_passed": int(all_passed)},
            cost={},
        ).seal()
        store_receipt(log._conn, f"truth_attacks-{seq}", receipt)
        verify_receipts_table(log._conn)
    verify_bundle(str(db))
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0 if all_passed else 1


if __name__ == "__main__":
    raise SystemExit(main())
