"""P3-1 acceptance: builtin certified skills.

- parser exactness N/N on the grounding panel
- oracle == independent implementation (pure function of the item)
- every answer carries a verifying derivation
- leakage item/name overlap with eval panels == 0
- invalid specs rejected
"""

from __future__ import annotations

import json

from organforge.bus.schemas import SkillSpec
from organforge.skills import BUILTIN_SKILLS, get_skill, list_skills

_EXPECTED_IDS = {"z8_ledger", "z4_kv_arith", "z2_tool_args"}


def test_three_builtin_skills_registered():
    assert set(BUILTIN_SKILLS) == _EXPECTED_IDS
    for skill in BUILTIN_SKILLS.values():
        assert skill.id in _EXPECTED_IDS
        assert skill.domain
        assert callable(skill.oracle)
        assert callable(skill.verify_derivation)
        assert callable(skill.derive)
        assert skill.curriculum
        assert skill.train_items
        assert skill.heldout_items
        assert skill.ood_items
        assert skill.leakage_audit


def test_get_skill_roundtrip():
    for skill_id in _EXPECTED_IDS:
        assert get_skill(skill_id) is BUILTIN_SKILLS[skill_id]
    assert get_skill("no-such-skill") is None


def test_list_skills_returns_all_three():
    skills = list_skills()
    assert {s["id"] for s in skills} == _EXPECTED_IDS
    assert len(skills) == 3


def test_grounding_panel_passes_nn():
    """P3-1: parser exactness N/N on the grounding panel."""
    for skill in BUILTIN_SKILLS.values():
        panel = skill.panel()
        assert panel.total > 0
        assert panel.passes_nn, f"{skill.id}: panel {panel.passed}/{panel.total}"
        assert panel.meets_floor


def test_oracle_deterministic_and_independent():
    """P3-1: oracle is a pure function of the item (independent impl)."""
    for skill in BUILTIN_SKILLS.values():
        for item in skill.train_items + skill.heldout_items + skill.ood_items:
            a1 = skill.oracle(item)
            a2 = skill.oracle(item)
            assert a1 == a2
            assert a1 == item.get("answer")


def test_every_answer_carries_verifying_derivation():
    """P3-1: derive + verify_derification agree with the oracle on all items."""
    for skill in BUILTIN_SKILLS.values():
        for item in skill.train_items + skill.heldout_items + skill.ood_items:
            assert skill.derivation_verifies(item), f"{skill.id}: {item['id']}"


def test_no_split_overlap_and_no_eval_panel_overlap():
    """P3-1: leakage item/name overlap with eval panels == 0."""
    for skill in BUILTIN_SKILLS.values():
        audit = skill.leakage_audit
        assert audit["leakage_free"] is True
        assert audit["total_split_overlap"] == 0
        assert audit["item_name_overlap_with_eval_panels"] == 0
        assert audit["item_id_overlap_with_eval_panels"] == 0
        for key in (
            "train_heldout_id_overlap",
            "train_ood_id_overlap",
            "heldout_ood_id_overlap",
        ):
            assert audit["split_overlaps"][key] == []


def test_invalid_specs_rejected():
    """P3-1: SkillSpec.from_dict rejects invalid specs."""
    valid = BUILTIN_SKILLS["z8_ledger"].spec.to_dict()
    # Missing required id.
    bad = dict(valid)
    del bad["id"]
    try:
        SkillSpec.from_dict(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("SkillSpec accepted a spec missing `id`")
    # Missing required domain.
    bad = dict(valid)
    del bad["domain"]
    try:
        SkillSpec.from_dict(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("SkillSpec accepted a spec missing `domain`")
    # A spec whose grounding is missing required `mode` is rejected.
    bad = dict(valid)
    bad["grounding"] = {}
    try:
        SkillSpec.from_dict(bad)
    except ValueError:
        pass
    else:
        raise AssertionError("SkillSpec accepted a grounding missing `mode`")


def test_tool_args_bound_to_answercheck():
    """Skill 3's answer must be valid JSON (P1 AnswerCheck.code_output)."""
    skill = BUILTIN_SKILLS["z2_tool_args"]
    from organforge.infer.verifier import AnswerCheck

    for item in skill.train_items + skill.heldout_items + skill.ood_items:
        answer = skill.oracle(item)
        assert AnswerCheck.code_output(answer).passed, item["id"]
        # Round-trip parse.
        json.loads(answer)
