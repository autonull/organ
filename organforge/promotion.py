"""Promotion protocols for experimental flags (README §20; TODO2 F1).

Each experimental flag requires a pre-registered promotion protocol — a sealed
artifact that demonstrates the track meets its gate criteria. A flag is
promoted (enabled) only when its protocol artifact exists and verifies PASS.

This module defines the protocol evaluators. They are pure stdlib functions
that produce a PromotionReport which can be sealed as a receipt.

Flag promotion rule (def. of done #3):
- No experimental.* flag defaults to true
- Promotion requires a sealed bundle artifact
- Every claim in the protocol must match a verifiable artifact
- Honest HOLD is the default outcome if any gate criterion is not met
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from hashlib import sha256
from typing import Any

from organforge.bus.composition import CompositionGate, SCompSpec
from organforge.experimental import is_enabled

# Lazy imports to avoid circular import chain that loads torch:
# organforge.evidence -> organforge.evidence.bundle -> organforge.runtime.workspace
# -> organforge.runtime -> organforge.runtime.service -> organforge.adapters.torch_host -> torch
def _get_event_log():
    from organforge.evidence.event_log import EventLog
    return EventLog

def _get_receipt():
    from organforge.evidence.receipts import Receipt, store_receipt, get_receipt
    return Receipt, store_receipt, get_receipt


@dataclass(frozen=True)
class PromotionReport:
    """Outcome of a promotion protocol evaluation.

    Attributes:
        flag: the experimental flag being evaluated (e.g., "experimental.composition")
        protocol_id: unique identifier for this protocol version
        passed: whether all gates passed
        gates: dict of gate_name -> gate_result (PASS/HOLD)
        reasons: list of human-readable reasons for HOLD
        artifact_hash: SHA-256 of the sealed artifact (if passed)
        sealed_at: ISO timestamp when the report was sealed
    """
    flag: str
    protocol_id: str
    passed: bool
    gates: dict[str, str]  # gate_name -> "PASS" | "HOLD"
    reasons: list[str] = field(default_factory=list)
    artifact_hash: str | None = None
    sealed_at: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())

    def to_dict(self) -> dict[str, Any]:
        return {
            "flag": self.flag,
            "protocol_id": self.protocol_id,
            "passed": self.passed,
            "gates": self.gates,
            "reasons": self.reasons,
            "artifact_hash": self.artifact_hash,
            "sealed_at": self.sealed_at,
        }


@dataclass(frozen=True)
class ProtocolSpec:
    """Pre-registered protocol specification.

    Immutable once registered. Contains all gate criteria and their thresholds.
    """
    flag: str
    protocol_id: str
    description: str
    gate_specs: dict[str, dict[str, Any]]


# ---------------------------------------------------------------------------
# Protocol evaluators
# ---------------------------------------------------------------------------


def evaluate_composition_protocol(
    spec: SCompSpec,
    delta_fn,
    output_fn,
    states: list,
    organ_ids: list[str],
) -> PromotionReport:
    """Evaluate the experimental.composition promotion protocol.

    Gates (from README §6.3):
      1. pairwise_interference: max pairwise KL ≤ pairwise_interference_max
      2. kl_under_composition: aggregate KL ≤ kl_under_composition_max
      3. dose_response: per-organ effect ≥ dose_response_floor at max dose
      4. det_gates: all DET gates hold (e.g., false_fire_zero)
      5. max_organs: requested organs ≤ max_organs

    Returns a PromotionReport. Does not seal; caller must seal the artifact.
    """
    gate = CompositionGate(spec, delta_fn, output_fn, states)
    report = gate.evaluate(organ_ids)

    gates = {
        "pairwise_interference": "PASS"
        if report.max_pairwise_interference <= spec.pairwise_interference_max + 1e-9
        else "HOLD",
        "kl_under_composition": "PASS"
        if report.kl_under_composition <= spec.kl_under_composition_max + 1e-9
        else "HOLD",
        "dose_response": "PASS"
        if (report.dose_response[-1][1] / len(organ_ids) if report.dose_response else 0.0)
           >= spec.dose_response_floor
        else "HOLD",
        "det_gates": "PASS" if all(
            _det_gate_holds(g, report.pairwise, report.kl_under_composition)
            for g, req in spec.det_gates.items() if req
        ) else "HOLD",
        "max_organs": "PASS" if len(organ_ids) <= spec.max_organs else "HOLD",
    }

    reasons = []
    for gate_name, result in gates.items():
        if result == "HOLD":
            reasons.append(f"Gate {gate_name} failed")

    passed = all(v == "PASS" for v in gates.values())

    return PromotionReport(
        flag="experimental.composition",
        protocol_id=spec.name,
        passed=passed,
        gates=gates,
        reasons=reasons,
    )


def evaluate_autonomy_protocol(
    s10_g1_passed: bool,
    zero_label_history: bool,
    sabotage_detected: bool,
    laundering_detected: bool,
    replay_detected: bool,
    flag_enabled: bool,
) -> PromotionReport:
    """Evaluate the experimental.autonomy promotion protocol.

    Gates (from README §9.1, §10.6):
      1. s10_g1: S10-G1 gate must pass (pre-registered on 0-label history)
      2. zero_label_history: induction must be 0-label (no human labels)
      3. sabotage: no sabotage patterns detected in autonomous growth
      4. laundering: no data laundering (organ knowledge -> host weights)
      5. replay: no replay attacks on mount approvals
      6. flag_enabled: experimental.autonomy flag must be enabled

    Returns a PromotionReport.
    """
    gates = {
        "s10_g1": "PASS" if s10_g1_passed else "HOLD",
        "zero_label_history": "PASS" if zero_label_history else "HOLD",
        "sabotage_detection": "PASS" if not sabotage_detected else "HOLD",
        "laundering_detection": "PASS" if not laundering_detected else "HOLD",
        "replay_detection": "PASS" if not replay_detected else "HOLD",
        "flag_enabled": "PASS" if flag_enabled else "HOLD",
    }

    reasons = []
    for gate_name, result in gates.items():
        if result == "HOLD":
            reasons.append(f"Gate {gate_name} failed")

    passed = all(v == "PASS" for v in gates.values())

    return PromotionReport(
        flag="experimental.autonomy",
        protocol_id="autonomy-v1",
        passed=passed,
        gates=gates,
        reasons=reasons,
    )


def evaluate_grounding_protocol(
    mode: str,  # "sensory_socket" or "host_extract"
    wild_floor_met: bool,
    panel_passes: bool,
    leakage_audit_clean: bool,
    flag_enabled: bool,
) -> PromotionReport:
    """Evaluate the experimental.grounding.* promotion protocol.

    Gates (from README §4.2):
      1. wild_floor: held-out wild data meets minimum floor
      2. panel_passes: grounding panel N/N passes
      3. leakage_audit: no leakage in held-out data
      4. flag_enabled: corresponding flag is enabled

    Returns a PromotionReport.
    """
    gates = {
        "wild_floor": "PASS" if wild_floor_met else "HOLD",
        "panel_passes": "PASS" if panel_passes else "HOLD",
        "leakage_audit": "PASS" if leakage_audit_clean else "HOLD",
        "flag_enabled": "PASS" if flag_enabled else "HOLD",
    }

    reasons = []
    for gate_name, result in gates.items():
        if result == "HOLD":
            reasons.append(f"Gate {gate_name} failed")

    passed = all(v == "PASS" for v in gates.values())

    return PromotionReport(
        flag=f"experimental.grounding.{mode}",
        protocol_id=f"grounding-{mode}-v1",
        passed=passed,
        gates=gates,
        reasons=reasons,
    )


def evaluate_genesis_protocol(
    steps_completed: int,
    steps_target: int,
    note_contains_research: bool,
    flag_enabled: bool,
) -> PromotionReport:
    """Evaluate the experimental.genesis promotion protocol.

    Gates (from README §7.6):
      1. steps_completed: training reached target steps
      2. note_contains_research: result note states "research/educational"
      3. flag_enabled: experimental.genesis flag is enabled

    Genesis is educational only, never a capability route.
    """
    gates = {
        "training_steps": "PASS" if steps_completed >= steps_target else "HOLD",
        "research_scope": "PASS" if note_contains_research else "HOLD",
        "flag_enabled": "PASS" if flag_enabled else "HOLD",
    }

    reasons = []
    for gate_name, result in gates.items():
        if result == "HOLD":
            reasons.append(f"Gate {gate_name} failed")

    passed = all(v == "PASS" for v in gates.values())

    return PromotionReport(
        flag="experimental.genesis",
        protocol_id="genesis-v1",
        passed=passed,
        gates=gates,
        reasons=reasons,
    )


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _det_gate_holds(
    gate: str,
    pairwise: dict,
    max_kl: float,
) -> bool:
    if gate == "false_fire_zero":
        return all(m.interference <= 1.0 for m in pairwise.values())
    return True


def seal_promotion_report(
    conn,
    report: PromotionReport,
) -> Receipt:
    """Seal a PromotionReport as a receipt in the event log.

    Args:
        conn: SQLite connection (caller owns the connection lifecycle)
        report: PromotionReport to seal

    Returns:
        The sealed Receipt.
    """
    EventLog = _get_event_log()
    Receipt, store_receipt, _ = _get_receipt()
    log = EventLog(conn)
    seq = log.append("promotion.evaluate", report.to_dict())
    manifest_hash = sha256(
        str(report.to_dict()).encode("utf-8")
    ).hexdigest()[:16]
    # Use consistent event_id format for lookup
    event_id = f"promotion-{report.flag.replace('.', '-')}-{report.protocol_id}"
    receipt = Receipt(
        manifest_hash=manifest_hash,
        verdict="PASS" if report.passed else "HOLD",
        holm_adjusted_p=None,
        i0_report={},
        void=False,
        metrics={},
        cost={},
        event_id=event_id,
    ).seal()
    store_receipt(conn, event_id=event_id, receipt=receipt)
    # Don't close the log - caller owns the connection
    return receipt


def check_promotion_artifact_exists(
    conn,
    flag: str,
    protocol_id: str,
) -> tuple[bool, str | None]:
    """Check if a sealed promotion artifact exists for a flag.

    Returns:
        (exists, receipt_hash): exists=True if artifact found and verifies PASS
    """
    _, _, get_receipt = _get_receipt()
    event_id = f"promotion-{flag.replace('.', '-')}-{protocol_id}"
    try:
        receipt = get_receipt(conn, event_id)
        if receipt and receipt.verdict == "PASS":
            return True, receipt.sha256
    except Exception:
        pass
    return False, None


# ---------------------------------------------------------------------------
# Pre-registered protocol specifications
# ---------------------------------------------------------------------------

COMPOSITION_PROTOCOL_SPEC = ProtocolSpec(
    flag="experimental.composition",
    protocol_id="composition-v1",
    description="Simultaneous multi-organ composition safety (README §6.3)",
    gate_specs={
        "pairwise_interference": {"type": "float", "max": 0.05},
        "kl_under_composition": {"type": "float", "max": 0.01},
        "dose_response": {"type": "float", "floor": 0.0},
        "det_gates": {"type": "bool", "required": ["false_fire_zero"]},
        "max_organs": {"type": "int", "max": 2},
    },
)

AUTONOMY_PROTOCOL_SPEC = ProtocolSpec(
    flag="experimental.autonomy",
    protocol_id="autonomy-v1",
    description="Unattended induction with S10-G1 gate (README §9.1, §10.6)",
    gate_specs={
        "s10_g1": {"type": "bool", "required": True},
        "zero_label_history": {"type": "bool", "required": True},
        "sabotage_detection": {"type": "bool", "required": True},
        "laundering_detection": {"type": "bool", "required": True},
        "replay_detection": {"type": "bool", "required": True},
        "flag_enabled": {"type": "bool", "required": True},
    },
)

SENSORY_SOCKET_PROTOCOL_SPEC = ProtocolSpec(
    flag="experimental.grounding.sensory_socket",
    protocol_id="grounding-sensory_socket-v1",
    description="Sensory socket grounding on held-out wild data (README §4.2)",
    gate_specs={
        "wild_floor": {"type": "bool", "required": True},
        "panel_passes": {"type": "bool", "required": True},
        "leakage_audit": {"type": "bool", "required": True},
        "flag_enabled": {"type": "bool", "required": True},
    },
)

HOST_EXTRACT_PROTOCOL_SPEC = ProtocolSpec(
    flag="experimental.grounding.host_extract",
    protocol_id="grounding-host_extract-v1",
    description="Host extract grounding on held-out wild data (README §4.2)",
    gate_specs={
        "wild_floor": {"type": "bool", "required": True},
        "panel_passes": {"type": "bool", "required": True},
        "leakage_audit": {"type": "bool", "required": True},
        "flag_enabled": {"type": "bool", "required": True},
    },
)

GENESIS_PROTOCOL_SPEC = ProtocolSpec(
    flag="experimental.genesis",
    protocol_id="genesis-v1",
    description="From-scratch transformer training, educational scope (README §7.6)",
    gate_specs={
        "training_steps": {"type": "int", "min": 1000},
        "research_scope": {"type": "bool", "required": True},
        "flag_enabled": {"type": "bool", "required": True},
    },
)

ALL_PROTOCOL_SPECS = {
    "experimental.composition": COMPOSITION_PROTOCOL_SPEC,
    "experimental.autonomy": AUTONOMY_PROTOCOL_SPEC,
    "experimental.grounding.sensory_socket": SENSORY_SOCKET_PROTOCOL_SPEC,
    "experimental.grounding.host_extract": HOST_EXTRACT_PROTOCOL_SPEC,
    "experimental.genesis": GENESIS_PROTOCOL_SPEC,
}

__all__ = [
    "PromotionReport",
    "ProtocolSpec",
    "evaluate_composition_protocol",
    "evaluate_autonomy_protocol",
    "evaluate_grounding_protocol",
    "evaluate_genesis_protocol",
    "seal_promotion_report",
    "check_promotion_artifact_exists",
    "COMPOSITION_PROTOCOL_SPEC",
    "AUTONOMY_PROTOCOL_SPEC",
    "SENSORY_SOCKET_PROTOCOL_SPEC",
    "HOST_EXTRACT_PROTOCOL_SPEC",
    "GENESIS_PROTOCOL_SPEC",
    "ALL_PROTOCOL_SPECS",
]