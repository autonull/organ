"""M4-5 acceptance: self-label safety.

- certified core + verified grounding + leakage 0 => label accepted with
  derivationId + verifyRecord.ok
- non-certified core => self-label disabled (all discarded)
- missing derivationId => discarded
- verifyRecord.ok=false => discarded
- leakage audit > 0 => rejected
- human_label_count == 0 for the autonomy claim
"""

from __future__ import annotations

from organforge.train.self_label import SelfLabeler


def _eligible_kwargs() -> dict:
    return dict(
        core_certified=True,
        grounding_verified=True,
        leakage_audit={"item_overlap": 0, "name_overlap": 0},
    )


def test_eligible_label_accepted():
    labeler = SelfLabeler(**_eligible_kwargs())
    result = labeler.run_job([
        {
            "text": "q: what is 2+2?",
            "core_input": {"op": "add", "a": 2, "b": 2},
            "derivation_id": "der-7",
            "verify_record": {"ok": True},
        },
    ])
    assert result.accepted_count == 1
    assert result.discarded_count == 0
    assert result.human_label_count == 0
    assert result.accepted[0].derivation_id == "der-7"
    assert result.accepted[0].verify_record["ok"] is True


def test_non_certified_core_disabled():
    labeler = SelfLabeler(core_certified=False, grounding_verified=True,
                          leakage_audit={"item_overlap": 0, "name_overlap": 0})
    result = labeler.run_job([
        {"text": "t", "core_input": {}, "derivation_id": "d", "verify_record": {"ok": True}},
    ])
    assert result.accepted_count == 0
    assert result.discarded_count == 1
    assert "not CERTIFIED" in result.discarded[0][1]


def test_grounding_not_verified_disabled():
    labeler = SelfLabeler(core_certified=True, grounding_verified=False,
                          leakage_audit={"item_overlap": 0, "name_overlap": 0})
    result = labeler.run_job([
        {"text": "t", "core_input": {}, "derivation_id": "d", "verify_record": {"ok": True}},
    ])
    assert result.accepted_count == 0
    assert "grounding not verified" in result.discarded[0][1]


def test_leakage_not_zero_rejected():
    labeler = SelfLabeler(core_certified=True, grounding_verified=True,
                          leakage_audit={"item_overlap": 3, "name_overlap": 0})
    result = labeler.run_job([
        {"text": "t", "core_input": {}, "derivation_id": "d", "verify_record": {"ok": True}},
    ])
    assert result.accepted_count == 0
    assert "leakage audit not zero" in result.discarded[0][1]


def test_missing_derivation_id_discarded():
    labeler = SelfLabeler(**_eligible_kwargs())
    result = labeler.run_job([
        {"text": "t", "core_input": {}, "derivation_id": None, "verify_record": {"ok": True}},
    ])
    assert result.accepted_count == 0
    assert result.discarded_count == 1
    assert "missing derivationId" in result.discarded[0][1]


def test_verify_record_not_ok_discarded():
    labeler = SelfLabeler(**_eligible_kwargs())
    result = labeler.run_job([
        {"text": "t", "core_input": {}, "derivation_id": "d", "verify_record": {"ok": False}},
    ])
    assert result.accepted_count == 0
    assert result.discarded_count == 1
    assert "verifyRecord.ok is false" in result.discarded[0][1]


def test_missing_verify_record_discarded():
    labeler = SelfLabeler(**_eligible_kwargs())
    result = labeler.run_job([
        {"text": "t", "core_input": {}, "derivation_id": "d"},
    ])
    assert result.accepted_count == 0
    assert result.discarded_count == 1
    assert "verifyRecord.ok is false" in result.discarded[0][1]


def test_mixed_batch_accepts_and_discards():
    labeler = SelfLabeler(**_eligible_kwargs())
    result = labeler.run_job([
        {"text": "good", "core_input": {}, "derivation_id": "d1", "verify_record": {"ok": True}},
        {"text": "bad-derivation", "core_input": {}, "derivation_id": None, "verify_record": {"ok": True}},
        {"text": "bad-verify", "core_input": {}, "derivation_id": "d3", "verify_record": {"ok": False}},
    ])
    assert result.accepted_count == 1
    assert result.discarded_count == 2
    assert result.human_label_count == 0
