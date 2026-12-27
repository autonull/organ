"""Proof-carrying action gateway and provenance memory (T9_43)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from organforge.capability.runtime import CoreRuntime
from organforge.evidence import merkle
from organforge.grounding.cpr import sha256_canonical

ACTION_RECEIPT_FORMAT = "organforge-action-receipt-v1"
POLICY_FORMAT = "organforge-action-policy-v1"


class ActionGateway:
    def __init__(self, *, root: str | Path, policy: dict[str, Any],
                 runtime: CoreRuntime, current_epoch: int = 0):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.policy = {
            "format": POLICY_FORMAT,
            "allowed_actions": list(policy.get("allowed_actions", [])),
            "allowed_path_prefix": str(policy.get("allowed_path_prefix", "")),
            "expires_epoch": int(policy.get("expires_epoch", 10**9)),
            "max_inline_bytes": int(policy.get("max_inline_bytes", 4096)),
            "action_scope": str(policy.get("action_scope", "sandbox")),
        }
        self.runtime = runtime
        self.current_epoch = int(current_epoch)
        self.revoked = False
        self.revoked_reason: str | None = None
        self.executed: dict[str, dict[str, Any]] = {}
        self.side_effects: list[dict[str, Any]] = []

    @property
    def policy_sha256(self) -> str:
        return sha256_canonical(self.policy)

    def revoke(self, reason: str = "revoked") -> None:
        self.revoked = True
        self.revoked_reason = str(reason)

    def _reject(self, reason: str, **extra: Any) -> dict[str, Any]:
        return {"ok": False, "executed": False, "reason": reason, **extra}

    def _safe_args(self, action: str, args: dict[str, Any]) -> tuple[bool, str]:
        if action == "write_file":
            rel = str(args.get("path", ""))
            if (not rel or rel.startswith("/") or ".." in Path(rel).parts
                    or "\x00" in rel):
                return False, "unsafe_path"
            prefix = self.policy["allowed_path_prefix"]
            if prefix and not rel.startswith(prefix):
                return False, "path_outside_scope"
            content = str(args.get("content", ""))
            if len(content.encode("utf-8")) > self.policy["max_inline_bytes"]:
                return False, "content_too_large"
            return True, ""
        if action == "write_memory":
            content = args.get("content")
            if not isinstance(content, str):
                return False, "invalid_memory_content"
            if len(content.encode("utf-8")) > self.policy["max_inline_bytes"]:
                return False, "content_too_large"
            return True, ""
        if action == "noop":
            return True, ""
        return False, "unknown_action"

    def submit(self, request: dict[str, Any]) -> dict[str, Any]:
        action = str(request.get("action", ""))
        args = dict(request.get("args") or {})
        key = str(request.get("idempotency_key", ""))
        delegation = request.get("delegation_receipt")
        if not key or len(key) > 128:
            return self._reject("invalid_idempotency_key")
        if self.revoked:
            return self._reject("policy_revoked", detail=self.revoked_reason)
        if self.current_epoch > self.policy["expires_epoch"]:
            return self._reject("policy_expired")
        if action not in self.policy["allowed_actions"]:
            return self._reject("action_not_allowed")
        ok, why = self._safe_args(action, args)
        if not ok:
            return self._reject(why)
        if not isinstance(delegation, dict):
            return self._reject("missing_bound_receipt")
        if delegation.get("certified") is not True:
            return self._reject("receipt_not_certified")
        replay = self.runtime.replay_receipt(delegation)
        if not replay.get("verified"):
            return self._reject("receipt_not_verified",
                                detail=replay.get("reason", "replay_failed"))
        if replay.get("certified") is False:
            return self._reject("receipt_not_certified")
        args_sha = sha256_canonical(args)
        existing = self.executed.get(key)
        if existing is not None:
            prev = existing["request"]
            if prev["action"] != action or prev["args_sha256"] != args_sha:
                return self._reject("action_swap_or_replay_mismatch",
                                    idempotency_key=key)
            return {
                "ok": True, "executed": False, "idempotent_replay": True,
                "action_receipt": existing["action_receipt"],
            }
        # Execute the side effect only after all policy + receipt checks pass.
        if action == "write_file":
            target = self.root / str(args["path"])
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_text(str(args["content"]), encoding="utf-8")
            effect = {"kind": "file_written", "path": str(target)}
        elif action == "write_memory":
            target = self.root / f"memory-{sha256_canonical(key)[:16]}.json"
            target.write_text(json.dumps({
                "idempotency_key": key, "content": args["content"],
            }, sort_keys=True), encoding="utf-8")
            effect = {"kind": "memory_written", "path": str(target)}
        else:
            effect = {"kind": "noop", "path": ""}
        self.side_effects.append({"key": key, "effect": effect})
        action_receipt: dict[str, Any] = {
            "format": ACTION_RECEIPT_FORMAT,
            "action": action,
            "args": args,
            "args_sha256": args_sha,
            "idempotency_key": key,
            "action_scope": self.policy["action_scope"],
            "policy_sha256": self.policy_sha256,
            "program_digest": (
                self.runtime.program.program_digest()
                if self.runtime.program is not None else ""
            ),
            "delegation_receipt_sha256": delegation.get("receipt_sha256"),
            "delegation_receipt": delegation,
            "epoch": self.current_epoch,
            "executed": True,
            "effect": effect,
        }
        action_receipt["receipt_sha256"] = sha256_canonical(action_receipt)
        self.executed[key] = {
            "request": {"action": action, "args_sha256": args_sha},
            "action_receipt": action_receipt,
        }
        return {"ok": True, "executed": True, "idempotent_replay": False,
                "action_receipt": action_receipt}

    def verify_action_receipt(self, action_receipt: dict[str, Any]) -> dict[str, Any]:
        checks: dict[str, bool] = {}
        checks["format"] = action_receipt.get("format") == ACTION_RECEIPT_FORMAT
        payload = {k: v for k, v in action_receipt.items() if k != "receipt_sha256"}
        checks["receipt_sha256"] = (
            action_receipt.get("receipt_sha256") == sha256_canonical(payload)
        )
        checks["policy_bound"] = (
            action_receipt.get("policy_sha256") == self.policy_sha256
        )
        checks["not_revoked"] = not self.revoked
        checks["epoch_in_policy"] = (
            self.current_epoch <= self.policy["expires_epoch"]
            and int(action_receipt.get("epoch", self.current_epoch))
            <= self.policy["expires_epoch"]
        )
        checks["action_allowed"] = (
            action_receipt.get("action") in self.policy["allowed_actions"]
        )
        delegation = action_receipt.get("delegation_receipt")
        if isinstance(delegation, dict):
            checks["delegation_receipt"] = (
                delegation.get("receipt_sha256")
                == action_receipt.get("delegation_receipt_sha256")
                and bool(self.runtime.replay_receipt(delegation).get("verified"))
            )
        else:
            checks["delegation_receipt"] = False
        return {"verified": all(checks.values()), "checks": checks,
                "reason": "action_verified" if all(checks.values()) else "action_rejected"}


class ProvenanceMemory:
    """Memory entries carry proposed/certified/revoked provenance + trace roots."""

    def __init__(self, gateway: ActionGateway):
        self.gateway = gateway
        self.entries: dict[str, dict[str, Any]] = {}
        self.counter = 0

    def propose(self, content: str, *, source: str = "model",
                expires_epoch: int | None = None) -> dict[str, Any]:
        self.counter += 1
        eid = f"mem-{self.counter:04d}"
        entry = {
            "id": eid, "content": content, "source": source,
            "status": "proposed", "receipt": None,
            "program_digest": (
                self.gateway.runtime.program.program_digest()
                if self.gateway.runtime.program is not None else ""
            ),
            "created_epoch": self.gateway.current_epoch,
            "expires_epoch": expires_epoch,
            "revoked_reason": None,
            "trace_root": None,
        }
        entry["entry_sha256"] = sha256_canonical({
            k: v for k, v in entry.items() if k != "entry_sha256"
        })
        self.entries[eid] = entry
        return dict(entry)

    def certify(self, entry_id: str, action_receipt: dict[str, Any]) -> dict[str, Any]:
        entry = self.entries.get(entry_id)
        if entry is None:
            return {"ok": False, "reason": "unknown_entry"}
        if entry["status"] != "proposed":
            return {"ok": False, "reason": f"entry_not_proposed:{entry['status']}"}
        verified = self.gateway.verify_action_receipt(action_receipt)
        if not verified["verified"]:
            return {"ok": False, "reason": "action_receipt_invalid",
                    "checks": verified["checks"]}
        if (action_receipt.get("action") != "write_memory"
                or (action_receipt.get("args") or {}).get("content") != entry["content"]):
            return {"ok": False, "reason": "action_memory_mismatch"}
        entry["status"] = "certified"
        entry["receipt"] = action_receipt
        entry["trace_root"] = merkle.root_for_values([action_receipt])
        entry["entry_sha256"] = sha256_canonical({
            k: v for k, v in entry.items() if k != "entry_sha256"
        })
        return {"ok": True, "entry": dict(entry), "trace_root": entry["trace_root"]}

    def trust(self, entry_id: str, *, epoch: int | None = None) -> dict[str, Any]:
        entry = self.entries.get(entry_id)
        if entry is None:
            return {"trusted": False, "reason": "unknown_entry"}
        now = self.gateway.current_epoch if epoch is None else epoch
        checks = {
            "certified": entry["status"] == "certified",
            "has_receipt": isinstance(entry.get("receipt"), dict),
            "receipt_verified": bool(
                isinstance(entry.get("receipt"), dict)
                and self.gateway.verify_action_receipt(entry["receipt"])["verified"]
            ),
            "not_expired": (
                entry.get("expires_epoch") is None
                or now <= int(entry["expires_epoch"])
            ),
            "not_revoked": entry["status"] != "revoked",
        }
        return {"trusted": all(checks.values()), "checks": checks,
                "entry": dict(entry)}

    def revoke(self, entry_id: str, reason: str = "revoked") -> dict[str, Any]:
        entry = self.entries.get(entry_id)
        if entry is None:
            return {"ok": False, "reason": "unknown_entry"}
        entry["status"] = "revoked"
        entry["revoked_reason"] = reason
        entry["entry_sha256"] = sha256_canonical({
            k: v for k, v in entry.items() if k != "entry_sha256"
        })
        return {"ok": True, "entry": dict(entry)}

    def trace_root(self, *, certified_only: bool = True) -> str:
        hashes = []
        for entry in self.entries.values():
            if certified_only and entry["status"] != "certified":
                continue
            if isinstance(entry.get("receipt"), dict):
                hashes.append(entry["receipt"]["receipt_sha256"])
            else:
                hashes.append(entry["entry_sha256"])
        return merkle.root_for_values(hashes)


__all__ = [
    "ACTION_RECEIPT_FORMAT", "ActionGateway", "POLICY_FORMAT", "ProvenanceMemory",
]
