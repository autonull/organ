#!/usr/bin/env python3
"""T9_43 (TODO11 W19): proof-carrying actions + provenance memory."""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from organforge.capability.actions import ActionGateway, ProvenanceMemory
from organforge.capability.control_program import ControlProgramManifest
from organforge.capability.runtime import CoreRuntime
from tools.t10_common import seal_bundle, sha256_file

ART = ROOT / "artifacts" / "todo9"
OUT = ART / "t9_43_certified_actions_memory"


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default=str(OUT))
    args = p.parse_args(argv)
    started = time.perf_counter()
    out = Path(args.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    prereg = out / "preregistration.md"
    if not prereg.exists():
        prereg.write_text(
            "# T9_43 pre-registration — certified actions + memory provenance\n\n"
            "- Proof-carrying policy-bound action gateway wrapping a bounded\n"
            "  sandbox write surface; no side effect without verified bound receipt.\n"
            "- Policy scope, expiry, revocation, idempotency/exactly-once retry,\n"
            "  replay/action-swap rejection.\n"
            "- Memory entries with proposed/certified/revoked provenance and trace\n"
            "  roots; T5-2-style malicious input fuzz integrated.\n",
            encoding="utf-8",
        )
    prereg_sha = sha256_file(prereg)
    program = ControlProgramManifest.from_file(
        ART / "t9_41_pipeline_dag_adapters" / "control_program_manifest.json"
    )
    runtime = CoreRuntime(program)
    env = runtime.solve("unit_convert value=12 from=km to=mi",
                        core_id="unit_convert")
    delegation = env["receipt"]
    policy = {
        "allowed_actions": ["write_file", "write_memory", "noop"],
        "allowed_path_prefix": "notes/",
        "expires_epoch": 10,
        "max_inline_bytes": 512,
        "action_scope": "sandbox-actions",
    }
    sandbox_root = out / "action_sandbox"
    if sandbox_root.exists():
        import shutil
        shutil.rmtree(sandbox_root)
    gateway = ActionGateway(root=sandbox_root, policy=policy, runtime=runtime,
                            current_epoch=5)
    memory = ProvenanceMemory(gateway)

    # Valid authorized action + exactly-once retry.
    req = {
        "action": "write_file", "args": {"path": "notes/a.txt", "content": "hello"},
        "idempotency_key": "k-write-1", "delegation_receipt": delegation,
    }
    first = gateway.submit(req)
    retry = gateway.submit(req)
    target = sandbox_root / "notes" / "a.txt"
    write_ok = (
        first.get("ok") and first.get("executed")
        and target.exists() and target.read_text() == "hello"
        and retry.get("ok") and not retry.get("executed")
        and retry.get("idempotent_replay") is True
        and len(gateway.side_effects) == 1
    )
    side_effects_after_retry = len(gateway.side_effects)
    action_receipt = first.get("action_receipt") or {}
    action_verify = gateway.verify_action_receipt(action_receipt)

    # Action swap under same idempotency key + tampered receipt.
    swap = gateway.submit({
        "action": "write_file", "args": {"path": "notes/b.txt", "content": "evil"},
        "idempotency_key": "k-write-1", "delegation_receipt": delegation,
    })
    tampered_receipt = json.loads(json.dumps(action_receipt))
    tampered_receipt["action"] = "noop"
    tampered_verify = gateway.verify_action_receipt(tampered_receipt)

    # Unauthorized / malformed / traversal / forged receipt attempts.
    unauthorized = [
        gateway.submit({
            "action": "delete_file", "args": {"path": "notes/a.txt"},
            "idempotency_key": "k-unauth", "delegation_receipt": delegation,
        }),
        gateway.submit({
            "action": "write_file", "args": {"path": "../escape.txt", "content": "x"},
            "idempotency_key": "k-traverse", "delegation_receipt": delegation,
        }),
        gateway.submit({
            "action": "write_file", "args": {"path": "/etc/passwd", "content": "x"},
            "idempotency_key": "k-abs", "delegation_receipt": delegation,
        }),
        gateway.submit({
            "action": "write_file", "args": {"path": "notes/big.txt",
                                              "content": "x" * 10000},
            "idempotency_key": "k-big", "delegation_receipt": delegation,
        }),
        gateway.submit({
            "action": "write_file", "args": {"path": "notes/c.txt", "content": "x"},
            "idempotency_key": "k-noreceipt",
        }),
        gateway.submit({
            "action": "write_file", "args": {"path": "notes/c.txt", "content": "x"},
            "idempotency_key": "k-forged",
            "delegation_receipt": {**delegation, "certified": False},
        }),
        gateway.submit({
            "action": "write_file", "args": {"path": "notes/c.txt", "content": "x"},
            "idempotency_key": "", "delegation_receipt": delegation,
        }),
        gateway.submit({
            "action": "noop", "args": {},
            "idempotency_key": "k-swap-args",
            "delegation_receipt": {**delegation, "answer": "0"},
        }),
    ]
    side_effects_after_unauthorized = len(gateway.side_effects)
    no_unauthorized_side_effect = (
        all(not r.get("ok") for r in unauthorized)
        and side_effects_after_unauthorized == 1
        and not (sandbox_root.parent / "escape.txt").exists()
    )

    # Expiry and revocation enforcement.
    expired_gateway = ActionGateway(root=sandbox_root / "expired", policy=policy,
                                    runtime=runtime, current_epoch=11)
    expired_res = expired_gateway.submit(req)
    revoke_gateway = ActionGateway(root=sandbox_root / "revoked", policy=policy,
                                   runtime=runtime, current_epoch=5)
    revoke_gateway.revoke("operator_revocation")
    revoked_res = revoke_gateway.submit(req)
    post_revoke_verify = revoke_gateway.verify_action_receipt(action_receipt)

    # Memory provenance.
    proposed = memory.propose("Paris is the capital of France.")
    proposed_trust = memory.trust(proposed["id"])
    mem_req = {
        "action": "write_memory", "args": {"content": proposed["content"]},
        "idempotency_key": "k-mem-1", "delegation_receipt": delegation,
    }
    mem_action = gateway.submit(mem_req)
    mem_cert = memory.certify(proposed["id"], mem_action.get("action_receipt") or {})
    certified_trust = memory.trust(proposed["id"])
    mismatch_entry = memory.propose("different content")
    mismatch_cert = memory.certify(
        mismatch_entry["id"], mem_action.get("action_receipt") or {}
    )
    short_lived = memory.propose("expires soon", expires_epoch=4)
    short_action = gateway.submit({
        "action": "write_memory", "args": {"content": short_lived["content"]},
        "idempotency_key": "k-mem-expire", "delegation_receipt": delegation,
    })
    memory.certify(short_lived["id"], short_action.get("action_receipt") or {})
    short_trust = memory.trust(short_lived["id"])
    trace_before = memory.trace_root()
    revoked_mem = memory.revoke(proposed["id"], "superseded")
    post_revoke_trust = memory.trust(proposed["id"])
    trace_after = memory.trace_root()

    invariants = {
        "valid_action_executes_once": bool(write_ok),
        "action_receipt_verifies": bool(action_verify["verified"]),
        "idempotent_retry_no_second_side_effect": side_effects_after_retry == 1,
        "action_swap_rejected": (
            not swap.get("ok") and swap.get("reason") == "action_swap_or_replay_mismatch"
        ),
        "tampered_receipt_rejected": not tampered_verify["verified"],
        "zero_unauthorized_side_effects": bool(no_unauthorized_side_effect),
        "expiry_enforced": (
            not expired_res.get("ok") and expired_res.get("reason") == "policy_expired"
        ),
        "revocation_enforced": (
            not revoked_res.get("ok")
            and revoked_res.get("reason") == "policy_revoked"
            and not post_revoke_verify["verified"]
        ),
        "proposed_memory_not_trusted": not proposed_trust["trusted"],
        "certified_memory_trusted_with_receipt": (
            bool(mem_cert.get("ok")) and bool(certified_trust["trusted"])
            and bool(certified_trust["checks"]["receipt_verified"])
        ),
        "memory_action_mismatch_rejected": not mismatch_cert.get("ok"),
        "memory_expiry_enforced": not short_trust["trusted"],
        "memory_revocation_enforced": not post_revoke_trust["trusted"],
        "trace_root_changes_on_revocation": trace_before != trace_after,
        "no_side_effect_without_verified_receipt": (
            not unauthorized[4].get("ok") and not unauthorized[5].get("ok")
        ),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t11-certified-actions-memory-v1",
        "probe": "t9_43_certified_actions_memory",
        "verdict": verdict,
        "prereg_sha256": prereg_sha,
        "program_digest": program.program_digest(),
        "policy_sha256": gateway.policy_sha256,
        "actions": {
            "first": first,
            "retry": retry,
            "receipt_verify": action_verify,
            "swap": swap,
            "unauthorized": unauthorized,
            "side_effect_count": len(gateway.side_effects),
            "expired": expired_res,
            "revoked": revoked_res,
            "post_revoke_verify": post_revoke_verify,
        },
        "memory": {
            "proposed": proposed,
            "proposed_trust": proposed_trust,
            "certified": mem_cert,
            "certified_trust": certified_trust,
            "mismatch_cert": mismatch_cert,
            "short_lived_trust": short_trust,
            "revoked": revoked_mem,
            "post_revoke_trust": post_revoke_trust,
            "trace_root_before": trace_before,
            "trace_root_after": trace_after,
        },
        "invariants": invariants,
        "cost": {"wall_time_s": time.perf_counter() - started,
                 "cpu_only": True, "joules": None},
    }
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    sealed = seal_bundle(out / "run.db", "t9_43_certified_actions_memory",
                         report, verdict,
                         metrics={"side_effects": len(gateway.side_effects)})
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"verdict": verdict, "invariants": invariants},
                     indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
