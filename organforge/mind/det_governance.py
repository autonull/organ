"""DET governance hooks (TODO2 C1).

Intercepts every mutation path in WorkbenchService and checks DET invariants.
On violation: auto-revert organ, halt job, seal violation receipt, emit governance.halt event.
"""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Any

from organforge.bus.schemas import Receipt
from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import store_receipt
from organforge.mind.autonomy import AutonomyStateMachine, AutonomyMode


# ---------------------------------------------------------------------------
# DET violation types
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DETViolation:
    """A DET invariant violation."""
    invariant: str  # "bit_identity", "gradient_isolation", "zero_init", "decode_no_inject", "sandbox_containment"
    detail: str
    event_id: int | None = None
    organ_id: str | None = None
    model_id: str | None = None
    timestamp: float = 0.0

    def __post_init__(self) -> None:
        if self.timestamp == 0.0:
            object.__setattr__(self, "timestamp", time.time())


class DETGovernance:
    """Checks DET invariants and enforces governance on violations."""

    def __init__(
        self,
        event_log: EventLog,
        receipts_conn,
        autonomy: AutonomyStateMachine | None = None,
        mount_manager=None,
    ) -> None:
        self.event_log = event_log
        self.receipts_conn = receipts_conn
        self.autonomy = autonomy
        self.mount_manager = mount_manager

    def check_gradient_isolation(
        self,
        train_result: dict[str, Any],
        model_id: str | None = None,
    ) -> DETViolation | None:
        """Check gradient isolation (I3): host_mutated must be False, socket_grad_nonzero True."""
        host_mutated = train_result.get("host_mutated", False)
        socket_grad_nonzero = train_result.get("socket_grad_nonzero", False)

        if host_mutated:
            return DETViolation(
                invariant="gradient_isolation",
                detail=f"Host was mutated during training (host_mutated={host_mutated})",
                model_id=model_id,
            )
        if not socket_grad_nonzero:
            return DETViolation(
                invariant="gradient_isolation",
                detail=f"Socket gradient was zero (socket_grad_nonzero={socket_grad_nonzero})",
                model_id=model_id,
            )
        return None

    def check_bit_identity(
        self,
        routing_decision: dict[str, Any],
        model_id: str | None = None,
    ) -> DETViolation | None:
        """Check bit-identity (I2): QUIET_HOST (slot 0) => input unchanged.
        
        This is verified by the router's route_hidden method, but we can check
        the routing decision to ensure slot 0 means no organ firing.
        """
        slot = routing_decision.get("slot", 0)
        fire = routing_decision.get("fire", False)
        
        # If slot 0 (QUIET_HOST) but fire is True, that's a violation
        if slot == 0 and fire:
            return DETViolation(
                invariant="bit_identity",
                detail=f"QUIET_HOST (slot 0) incorrectly reported fire=True",
                model_id=model_id,
            )
        return None

    def check_zero_init(
        self,
        organ_firing: bool,
        socket_is_zero: bool | None,
        model_id: str | None = None,
    ) -> DETViolation | None:
        """Check zero-init no-op (I4): if socket is zero/untrained, organ should not fire."""
        if organ_firing and socket_is_zero is True:
            return DETViolation(
                invariant="zero_init",
                detail=f"Organ fired but socket is zero/untrained (is_zero={socket_is_zero})",
                model_id=model_id,
            )
        return None

    def check_decode_no_inject(
        self,
        prefill_hook_len: int | None,
        decode_position: bool,
        delta_applied: bool,
        model_id: str | None = None,
    ) -> DETViolation | None:
        """Check decode-no-inject (I5): at decode positions, no delta should be applied."""
        if decode_position and delta_applied:
            return DETViolation(
                invariant="decode_no_inject",
                detail=f"Delta applied at decode position (prefill_hook_len={prefill_hook_len})",
                model_id=model_id,
            )
        return None

    def check_sandbox_containment(
        self,
        infer_result: dict[str, Any],
        model_id: str | None = None,
    ) -> DETViolation | None:
        """Check sandbox containment: inference sandbox should not escape."""
        # This would check if the sandbox properly contained the execution
        # For now, we rely on the sandbox implementation
        if infer_result.get("sandbox_escaped", False):
            return DETViolation(
                invariant="sandbox_containment",
                detail="Sandbox escape detected",
                model_id=model_id,
            )
        return None

    def check_mount_deficit_gate(
        self,
        organ_ood: float,
        host_ood: float,
        organ_id: str,
        model_id: str | None = None,
    ) -> DETViolation | None:
        """Check Law 19 deficit gate: organ must exceed host on OOD."""
        if organ_ood <= host_ood:
            return DETViolation(
                invariant="deficit_gate",
                detail=f"Organ OOD {organ_ood:.4f} not > host OOD {host_ood:.4f} (Law 19)",
                organ_id=organ_id,
                model_id=model_id,
            )
        return None

    def check_interference(
        self,
        interference: dict[str, Any] | None,
        organ_id: str,
        model_id: str | None = None,
    ) -> DETViolation | None:
        """Check interference panel results."""
        if interference is None:
            return None
        # The interference panel is run in mount_organ, we just check results
        own_task_recall = float(interference.get("own_task_recall", 1.0))
        false_fire_on_existing = int(interference.get("false_fire_on_existing", 0))
        false_fire_on_neutral = int(interference.get("false_fire_on_neutral", 0))
        neutral_chat_n = int(interference.get("neutral_chat_n", 0))
        neutral_kl = float(interference.get("neutral_kl", 0.0))
        
        if own_task_recall < 0.90:
            return DETViolation(
                invariant="interference_own_task",
                detail=f"Own-task recall {own_task_recall:.3f} < 0.90",
                organ_id=organ_id,
                model_id=model_id,
            )
        if false_fire_on_existing + false_fire_on_neutral > 0:
            return DETViolation(
                invariant="interference_false_fire",
                detail=f"False fire detected: existing={false_fire_on_existing}, neutral={false_fire_on_neutral}",
                organ_id=organ_id,
                model_id=model_id,
            )
        if neutral_chat_n < 100:
            return DETViolation(
                invariant="interference_neutral_n",
                detail=f"Neutral chat N={neutral_chat_n} < 100",
                organ_id=organ_id,
                model_id=model_id,
            )
        if neutral_kl > 0.0:
            return DETViolation(
                invariant="interference_neutral_kl",
                detail=f"Neutral KL {neutral_kl:.6f} > 0",
                organ_id=organ_id,
                model_id=model_id,
            )
        return None

    def enforce_violation(
        self,
        violation: DETViolation,
        organ_id: str | None = None,
        job_id: str | None = None,
    ) -> dict[str, Any]:
        """Enforce governance on DET violation:
        - Auto-revert organ (if applicable)
        - Halt job/autonomy
        - Seal violation receipt
        - Emit governance.halt event
        """
        result = {
            "violation": True,
            "invariant": violation.invariant,
            "detail": violation.detail,
            "auto_reverted": False,
            "job_halted": False,
            "autonomy_halted": False,
            "receipt": None,
            "event_id": None,
        }

        # 1. Auto-revert organ if applicable
        if self.mount_manager and organ_id and self.mount_manager.is_mounted(organ_id):
            reverted = self.mount_manager.revert(organ_id)
            result["auto_reverted"] = reverted

        # 2. Halt autonomy
        if self.autonomy:
            self.autonomy.on_det_violation(violation.detail)
            result["autonomy_halted"] = True

        # 3. Seal violation receipt
        receipt = Receipt(
            manifest_hash=f"det_violation_{violation.invariant}",
            verdict="FAIL",
            holm_adjusted_p=None,
            i0_report={"invariant": violation.invariant, "detail": violation.detail},
            void=True,
            metrics={},
            cost={},
            event_id=str(violation.event_id) if violation.event_id else None,
        ).seal()
        
        if violation.event_id:
            store_receipt(self.receipts_conn, str(violation.event_id), receipt)
            self.receipts_conn.commit()
        result["receipt"] = receipt.to_dict()

        # 4. Emit governance.halt event
        event_id = self.event_log.append("governance.halt", {
            "invariant": violation.invariant,
            "detail": violation.detail,
            "organ_id": organ_id,
            "model_id": violation.model_id,
            "job_id": job_id,
            "auto_reverted": result["auto_reverted"],
            "autonomy_halted": result["autonomy_halted"],
        })
        result["event_id"] = event_id

        return result


# ---------------------------------------------------------------------------
# Integration helper
# ---------------------------------------------------------------------------

def create_det_governance(
    event_log: EventLog,
    receipts_conn,
    autonomy: AutonomyStateMachine | None = None,
    mount_manager=None,
) -> DETGovernance:
    """Create a DETGovernance instance for WorkbenchService."""
    return DETGovernance(event_log, receipts_conn, autonomy, mount_manager)


__all__ = [
    "DETGovernance",
    "DETViolation",
    "create_det_governance",
]