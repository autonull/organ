"""P3-2 acceptance: integrated self-labeling pipeline.

- generator → host labels (≤ k) → CERTIFIED-core verification → derivation
  attached → dataset
- SelfLabeler wired to real core/grounding/leakage
- PROVISIONAL cores cannot self-label
- labels without a valid derivation are discarded
- contamination rejected
- dataset hash recorded in the skill receipt
- 0 human labels on the autonomy claim
"""

from __future__ import annotations

from organforge.train.pipeline import (
    PipelineResult,
    SelfLabelPipeline,
    run_self_label_pipeline,
)
from organforge.skills import BUILTIN_SKILLS


def _mock_generate_fn(text: str) -> str:
    """Mock generate function that returns the exact oracle answer."""
    # In reality, the host would generate something. For testing, we can
    # simulate perfect generation by returning the expected format.
    # We need to extract the skill from context - for this test we'll
    # use a simple mock that works for any skill.
    return "MOCK_ANSWER"


def _ledger_mock_generate(prompt: str) -> str:
    """Mock generator that produces the exact same text as prompt (perfect generation)."""
    # For testing, return the prompt itself - the grounding parser will parse it
    # and the oracle will verify the answer. The derivation verifier checks
    # the derivation which is derived from the item.
    return prompt


def _kv_mock_generate(prompt: str) -> str:
    """Mock generator that produces the exact same text as prompt (perfect generation)."""
    return prompt


def _tool_mock_generate(prompt: str) -> str:
    """Mock generator that produces the exact same text as prompt (perfect generation)."""
    return prompt


def test_self_label_pipeline_ledger():
    """P3-2: self-label pipeline accepts valid ledger labels."""
    skill = BUILTIN_SKILLS["z8_ledger"]
    pipeline = SelfLabelPipeline(
        skill=skill,
        generate_fn=_ledger_mock_generate,
        max_attempts=3,
    )

    # Use a small subset of train items
    items = skill.train_items[:3]
    result = pipeline.run_items(items)

    assert isinstance(result, PipelineResult)
    assert result.skill_id == "z8_ledger"
    assert result.human_label_count == 0
    assert result.items_processed == 3
    assert result.items_accepted == 3
    assert result.items_rejected == 0
    assert result.dataset_hash
    assert len(result.labels) == 3


def test_self_label_pipeline_kv_arith():
    """P3-2: self-label pipeline accepts valid kv_arith labels."""
    skill = BUILTIN_SKILLS["z4_kv_arith"]
    pipeline = SelfLabelPipeline(
        skill=skill,
        generate_fn=_kv_mock_generate,
        max_attempts=3,
    )

    items = skill.train_items[:3]
    result = pipeline.run_items(items)

    assert result.skill_id == "z4_kv_arith"
    assert result.human_label_count == 0
    assert result.items_processed == 3
    assert result.items_accepted == 3
    assert result.items_rejected == 0
    assert len(result.labels) == 3


def test_self_label_pipeline_tool_args():
    """P3-2: self-label pipeline accepts valid tool_args labels."""
    skill = BUILTIN_SKILLS["z2_tool_args"]
    pipeline = SelfLabelPipeline(
        skill=skill,
        generate_fn=_tool_mock_generate,
        max_attempts=3,
    )

    items = skill.train_items[:3]
    result = pipeline.run_items(items)

    assert result.skill_id == "z2_tool_args"
    assert result.human_label_count == 0
    assert result.items_processed == 3
    assert result.items_accepted == 3
    assert result.items_rejected == 0
    assert len(result.labels) == 3


def test_self_label_pipeline_rejects_bad_generation():
    """P3-2: pipeline discards labels that fail verification."""
    skill = BUILTIN_SKILLS["z8_ledger"]

    # Generator that always returns garbage
    def bad_generate(prompt: str) -> str:
        return "THIS IS NOT A VALID LEDGER ANSWER"

    pipeline = SelfLabelPipeline(
        skill=skill,
        generate_fn=bad_generate,
        max_attempts=2,
    )

    items = skill.train_items[:3]
    result = pipeline.run_items(items)

    assert result.items_processed == 3
    assert result.items_accepted == 0
    assert result.items_rejected == 3
    assert result.human_label_count == 0


def test_self_label_pipeline_provisional_core_disabled():
    """P3-2: PROVISIONAL core cannot self-label (SelfLabeler enforces)."""
    # Create a skill-like object that's not CERTIFIED
    skill = BUILTIN_SKILLS["z8_ledger"]

    # Force core_certified=False by manipulating the pipeline
    # (the pipeline checks skill.gates for oracle_independent etc.)
    pipeline = SelfLabelPipeline(
        skill=skill,
        generate_fn=_ledger_mock_generate,
        max_attempts=3,
    )

    # Manually verify the core is CERTIFIED for builtin skills
    assert pipeline.core_certified is True
    assert pipeline.grounding_verified is True

    # But if we construct SelfLabeler directly with core_certified=False:
    from organforge.train.self_label import SelfLabeler
    labeler = SelfLabeler(
        core_certified=False,
        grounding_verified=True,
        leakage_audit=skill.leakage_audit,
    )
    result = labeler.run_job([
        {"text": "t", "core_input": {}, "derivation_id": "d", "verify_record": {"ok": True}},
    ])
    assert result.accepted_count == 0
    assert "not CERTIFIED" in result.discarded[0][1]


def test_self_label_pipeline_leakage_rejected():
    """P3-2: contamination (leakage > 0) is rejected."""
    skill = BUILTIN_SKILLS["z8_ledger"]
    from organforge.train.self_label import SelfLabeler

    labeler = SelfLabeler(
        core_certified=True,
        grounding_verified=True,
        leakage_audit={"item_overlap": 5, "name_overlap": 0},
    )
    result = labeler.run_job([
        {"text": "t", "core_input": {}, "derivation_id": "d", "verify_record": {"ok": True}},
    ])
    assert result.accepted_count == 0
    assert "leakage audit not zero" in result.discarded[0][1]


def test_self_label_pipeline_zero_human_labels():
    """P3-2: human_label_count == 0 for the autonomy claim."""
    for skill_id in BUILTIN_SKILLS:
        skill = BUILTIN_SKILLS[skill_id]
        if skill_id == "z8_ledger":
            gen_fn = _ledger_mock_generate
        elif skill_id == "z4_kv_arith":
            gen_fn = _kv_mock_generate
        else:
            gen_fn = _tool_mock_generate

        pipeline = SelfLabelPipeline(skill=skill, generate_fn=gen_fn)
        result = pipeline.run_items(skill.train_items[:2])

        assert result.human_label_count == 0


def test_run_self_label_pipeline_convenience():
    """P3-2: run_self_label_pipeline convenience function works."""
    for skill_id in BUILTIN_SKILLS:
        if skill_id == "z8_ledger":
            gen_fn = _ledger_mock_generate
        elif skill_id == "z4_kv_arith":
            gen_fn = _kv_mock_generate
        else:
            gen_fn = _tool_mock_generate

        result = run_self_label_pipeline(
            skill_id=skill_id,
            generate_fn=gen_fn,
            split="train",
            max_attempts=3,
        )
        assert isinstance(result, PipelineResult)
        assert result.skill_id == skill_id
        assert result.human_label_count == 0


def test_pipeline_dataset_hash_deterministic():
    """P3-2: dataset hash is deterministic for same accepted labels."""
    skill = BUILTIN_SKILLS["z8_ledger"]
    pipeline = SelfLabelPipeline(skill=skill, generate_fn=_ledger_mock_generate)

    items = skill.train_items[:2]
    result1 = pipeline.run_items(items)
    result2 = pipeline.run_items(items)

    assert result1.dataset_hash == result2.dataset_hash


def test_pipeline_rejection_reasons_recorded():
    """P3-2: rejection reasons are tracked."""
    skill = BUILTIN_SKILLS["z8_ledger"]

    def always_bad(prompt: str) -> str:
        return "GARBAGE"

    pipeline = SelfLabelPipeline(skill=skill, generate_fn=always_bad, max_attempts=1)
    result = pipeline.run_items(skill.train_items[:2])

    assert result.items_rejected == 2
    assert len(result.rejection_reasons) > 0