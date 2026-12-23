"""M6-3 acceptance: guided self-bootstrap (0 human labels).

- human_label_count == 0 for the autonomy claim
- Crucible verdict ≥ PASS on induced skill ⇒ mount proposed (human approves)
- Crucible verdict < PASS ⇒ no mount proposed
- GUIDED: human rejection ⇒ no mount proposed
"""

from __future__ import annotations

from organforge.bus.schemas import Receipt
from organforge.evidence.crucible import Crucible, CrucibleSpec
from organforge.mind.autonomy import AutonomyStateMachine
from organforge.mind.self_bootstrap import GuidedSelfBootstrap, InductionResult


def _crucible_inputs_for(verdict: str) -> dict:
    """Map a desired verdict label to Crucible inputs that produce it."""
    base = dict(
        organ_id="induced-1",
        manifest_hash="mh-1",
        secondaries={
            "false_fire": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
            "route_steal": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
        },
        sham_organ=0.92,
        sham_sham=0.50,
    )
    if verdict == "STRONG_PASS":
        return {**base,
                "primary_p": 0.001, "primary_effect": 0.5,
                "det_results": {"recall_ge_090": True, "neutral_kl": True}}
    if verdict == "PASS":
        return {**base,
                "primary_p": 0.03, "primary_effect": 0.3,   # p<0.05 but not <0.01
                "det_results": {"recall_ge_090": True, "neutral_kl": True}}
    if verdict == "PARTIAL":
        return {**base,
                "primary_p": 0.001, "primary_effect": 0.5,
                "secondaries": {
                    "false_fire": {"p": 0.50, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
                    "route_steal": {"p": 0.001, "effect": 0.0, "p_threshold": 0.05, "effect_floor": 0.0},
                },
                "det_results": {"recall_ge_090": True, "neutral_kl": True}}
    if verdict == "HOLD":
        return {**base,
                "primary_p": 0.50, "primary_effect": 0.05,  # primary not met
                "det_results": {"recall_ge_090": True, "neutral_kl": True}}
    if verdict == "FAIL":
        return {**base,
                "primary_p": 0.001, "primary_effect": 0.5,
                "det_results": {"recall_ge_090": False, "neutral_kl": True}}  # DET violated
    raise ValueError(f"unknown verdict {verdict}")


def _run(
    *,
    crucible_verdict: str,
    human_approves: bool = True,
    failures: list[dict] | None = None,
    induce_result: dict | None = None,
) -> InductionResult:
    autonomy = AutonomyStateMachine()  # GUIDED default
    failures = failures or [{"prompt": "fail-1"}]
    induced = induce_result or _crucible_inputs_for(crucible_verdict)

    def failure_mine() -> list[dict]:
        return failures

    def induce(fs: list[dict]) -> dict:
        return induced

    def approve(organ_id: str) -> bool:
        return human_approves

    spec = CrucibleSpec(primary_gate="capability_lift")
    bootstrap = GuidedSelfBootstrap(
        autonomy=autonomy,
        failure_mine=failure_mine,
        induce=induce,
        crucible=Crucible(spec),
        human_approve=approve,
    )
    return bootstrap.run()


def test_guided_self_bootstrap_zero_labels_mount_proposed():
    """0 human labels + Crucible ≥ PASS + human approves ⇒ mount proposed."""
    result = _run(crucible_verdict="PASS", human_approves=True)
    assert result.human_label_count == 0
    assert result.crucible_verdict == "PASS"
    assert result.mount_proposed is True
    assert result.organ_id == "induced-1"
    assert result.receipt is not None


def test_strong_pass_mount_proposed():
    result = _run(crucible_verdict="STRONG_PASS", human_approves=True)
    assert result.mount_proposed is True
    assert result.human_label_count == 0


def test_partial_mount_proposed():
    """PARTIAL (≥ PASS) ⇒ mount proposed."""
    result = _run(crucible_verdict="PARTIAL", human_approves=True)
    assert result.mount_proposed is True
    assert result.human_label_count == 0


def test_hold_no_mount():
    """Crucible < PASS ⇒ no mount proposed."""
    result = _run(crucible_verdict="HOLD", human_approves=True)
    assert result.mount_proposed is False
    assert result.organ_id is None
    assert result.receipt is None
    assert "PASS" in (result.reason or "")


def test_fail_no_mount():
    result = _run(crucible_verdict="FAIL", human_approves=True)
    assert result.mount_proposed is False


def test_guided_human_rejection_no_mount():
    """GUIDED: human rejects ⇒ no mount even if Crucible ≥ PASS."""
    result = _run(crucible_verdict="PASS", human_approves=False)
    assert result.mount_proposed is False
    assert result.human_label_count == 0
    assert "human approval" in (result.reason or "")
