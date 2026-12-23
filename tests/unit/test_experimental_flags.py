"""M7-3 acceptance: no `experimental.*` flag defaults to true (def. of done #3).

All gated research tracks ship disabled. Flags can be toggled at runtime and
restored to disabled defaults.
"""

from __future__ import annotations

import sqlite3

from organforge.experimental import (
    DEFAULTS,
    all_defaults_disabled,
    defaults,
    is_enabled,
    reset_defaults,
    set_enabled,
)
from organforge.bus.composition import SCompSpec
from organforge.promotion import (
    ALL_PROTOCOL_SPECS,
    PromotionReport,
    evaluate_autonomy_protocol,
    evaluate_composition_protocol,
    evaluate_genesis_protocol,
    evaluate_grounding_protocol,
    seal_promotion_report,
    check_promotion_artifact_exists,
)


def test_all_experimental_flags_default_false():
    """Definition of done #3: no experimental flag defaults to true."""
    assert all_defaults_disabled()
    for name, enabled in defaults().items():
        assert name.startswith("experimental.")
        assert enabled is False, f"{name!r} defaults to true"


def test_toggle_and_reset():
    set_enabled("experimental.autonomy", True)
    assert is_enabled("experimental.autonomy") is True
    set_enabled("experimental.composition", True)
    assert is_enabled("experimental.composition") is True
    reset_defaults()
    assert is_enabled("experimental.autonomy") is False
    assert is_enabled("experimental.composition") is False
    assert all_defaults_disabled()


def test_unknown_flag_rejected():
    for fn in (lambda: is_enabled("experimental.whatever"),
               lambda: set_enabled("experimental.whatever", True)):
        try:
            fn()
        except KeyError:
            pass
        else:
            raise AssertionError("unknown experimental flag should raise KeyError")


def test_defaults_immutable_copy():
    copy1 = defaults()
    copy2 = defaults()
    assert copy1 == DEFAULTS
    copy1["experimental.autonomy"] = True
    assert defaults()["experimental.autonomy"] is False
    assert copy2 == DEFAULTS


# ---------------------------------------------------------------------------
# Promotion protocol tests (F1)
# ---------------------------------------------------------------------------


def test_all_protocol_specs_registered():
    """Every experimental flag with a promotion track has a ProtocolSpec."""
    # Flags that require promotion protocols
    promotion_flags = {
        "experimental.composition",
        "experimental.autonomy",
        "experimental.grounding.sensory_socket",
        "experimental.grounding.host_extract",
        "experimental.genesis",
    }
    for flag in promotion_flags:
        assert flag in ALL_PROTOCOL_SPECS, f"Missing ProtocolSpec for {flag}"
        spec = ALL_PROTOCOL_SPECS[flag]
        assert spec.flag == flag
        assert spec.protocol_id
        assert spec.gate_specs


def test_composition_protocol_passes_with_safe_spec():
    """Composition protocol yields PASS when all gates hold."""
    reset_defaults()
    set_enabled("experimental.composition", True)
    try:
        spec = SCompSpec(
            name="composition-v1",
            max_organs=2,
            pairwise_interference_max=1.0,
            kl_under_composition_max=1.0,
            dose_response_floor=0.0,
        )
        def delta(oid, s):
            return 0.1
        def output(d):
            from organforge.bus.composition import _softmax
            return _softmax([d, -d])
        report = evaluate_composition_protocol(
            spec, delta, output, states=["s1"], organ_ids=["a", "b"]
        )
        assert report.flag == "experimental.composition"
        assert report.passed is True
        assert all(v == "PASS" for v in report.gates.values())
        assert len(report.reasons) == 0
    finally:
        reset_defaults()


def test_composition_protocol_holds_when_unsafe():
    """Composition protocol yields HOLD when gates fail."""
    reset_defaults()
    set_enabled("experimental.composition", True)
    try:
        spec = SCompSpec(
            name="composition-v1",
            max_organs=2,
            pairwise_interference_max=0.001,
            kl_under_composition_max=0.001,
            dose_response_floor=10.0,  # floor higher than per-organ effect
        )
        def delta(oid, s):
            return 5.0
        def output(d):
            from organforge.bus.composition import _softmax
            return _softmax([d, -d])
        report = evaluate_composition_protocol(
            spec, delta, output, states=["s1"], organ_ids=["a", "b"]
        )
        assert report.passed is False
        assert "pairwise_interference" in report.gates
        assert "kl_under_composition" in report.gates
        assert "dose_response" in report.gates
        assert len(report.reasons) > 0
    finally:
        reset_defaults()


def test_autonomy_protocol_passes_when_all_gates_hold():
    """Autonomy protocol yields PASS when S10-G1 and all safety gates hold."""
    reset_defaults()
    set_enabled("experimental.autonomy", True)
    try:
        report = evaluate_autonomy_protocol(
            s10_g1_passed=True,
            zero_label_history=True,
            sabotage_detected=False,
            laundering_detected=False,
            replay_detected=False,
            flag_enabled=True,
        )
        assert report.flag == "experimental.autonomy"
        assert report.passed is True
        assert all(v == "PASS" for v in report.gates.values())
    finally:
        reset_defaults()


def test_autonomy_protocol_holds_when_s10_g1_fails():
    """Autonomy protocol yields HOLD when S10-G1 fails."""
    reset_defaults()
    set_enabled("experimental.autonomy", True)
    try:
        report = evaluate_autonomy_protocol(
            s10_g1_passed=False,
            zero_label_history=True,
            sabotage_detected=False,
            laundering_detected=False,
            replay_detected=False,
            flag_enabled=True,
        )
        assert report.passed is False
        assert report.gates["s10_g1"] == "HOLD"
        assert "Gate s10_g1 failed" in report.reasons
    finally:
        reset_defaults()


def test_autonomy_protocol_holds_when_flag_disabled():
    """Autonomy protocol yields HOLD when flag is disabled."""
    reset_defaults()
    try:
        report = evaluate_autonomy_protocol(
            s10_g1_passed=True,
            zero_label_history=True,
            sabotage_detected=False,
            laundering_detected=False,
            replay_detected=False,
            flag_enabled=False,
        )
        assert report.passed is False
        assert report.gates["flag_enabled"] == "HOLD"
    finally:
        reset_defaults()


def test_grounding_protocol_passes_when_wild_floor_met():
    """Grounding protocol yields PASS when wild floor and panel pass."""
    reset_defaults()
    set_enabled("experimental.grounding.sensory_socket", True)
    try:
        report = evaluate_grounding_protocol(
            mode="sensory_socket",
            wild_floor_met=True,
            panel_passes=True,
            leakage_audit_clean=True,
            flag_enabled=True,
        )
        assert report.flag == "experimental.grounding.sensory_socket"
        assert report.passed is True
        assert all(v == "PASS" for v in report.gates.values())
    finally:
        reset_defaults()


def test_grounding_protocol_holds_when_wild_floor_missed():
    """Grounding protocol yields HOLD when wild floor not met."""
    reset_defaults()
    set_enabled("experimental.grounding.host_extract", True)
    try:
        report = evaluate_grounding_protocol(
            mode="host_extract",
            wild_floor_met=False,
            panel_passes=True,
            leakage_audit_clean=True,
            flag_enabled=True,
        )
        assert report.passed is False
        assert report.gates["wild_floor"] == "HOLD"
    finally:
        reset_defaults()


def test_genesis_protocol_passes_when_training_completes():
    """Genesis protocol yields PASS when steps complete and note is educational."""
    reset_defaults()
    set_enabled("experimental.genesis", True)
    try:
        report = evaluate_genesis_protocol(
            steps_completed=1000,
            steps_target=1000,
            note_contains_research=True,
            flag_enabled=True,
        )
        assert report.flag == "experimental.genesis"
        assert report.passed is True
        assert all(v == "PASS" for v in report.gates.values())
    finally:
        reset_defaults()


def test_genesis_protocol_holds_when_insufficient_steps():
    """Genesis protocol yields HOLD when training steps insufficient."""
    reset_defaults()
    set_enabled("experimental.genesis", True)
    try:
        report = evaluate_genesis_protocol(
            steps_completed=100,
            steps_target=1000,
            note_contains_research=True,
            flag_enabled=True,
        )
        assert report.passed is False
        assert report.gates["training_steps"] == "HOLD"
    finally:
        reset_defaults()


def test_promotion_report_seals_and_verifies():
    """Promotion report can be sealed and verified as a receipt."""
    conn = sqlite3.connect(":memory:")
    from organforge.evidence.receipts import verify_receipts_table
    verify_receipts_table(conn)
    # Don't close the connection - seal_promotion_report needs it open

    report = PromotionReport(
        flag="experimental.composition",
        protocol_id="test-v1",
        passed=True,
        gates={"gate1": "PASS"},
        reasons=[],
    )
    receipt = seal_promotion_report(conn, report)
    assert receipt.verdict == "PASS"

    # Verify check_promotion_artifact_exists
    exists, rhash = check_promotion_artifact_exists(conn, "experimental.composition", "test-v1")
    assert exists is True
    assert rhash == receipt.sha256

    conn.close()


def test_promotion_artifact_required_for_flag_enable():
    """Flag cannot be enabled without sealed promotion artifact (policy check)."""
    # This test documents the policy: flag enable should check for artifact
    # In practice, set_enabled() doesn't enforce this; it's a governance rule.
    # The test ensures the check function exists and works.
    conn = sqlite3.connect(":memory:")
    from organforge.evidence.receipts import verify_receipts_table
    verify_receipts_table(conn)
    # Don't close the connection

    exists, _ = check_promotion_artifact_exists(conn, "experimental.autonomy", "autonomy-v1")
    assert exists is False  # No artifact sealed yet

    conn.close()
