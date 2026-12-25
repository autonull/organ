"""Tests for frozen public-benchmark skills (TODO7 R2)."""

from __future__ import annotations

from organforge.skills.hf_public import (
    PUBLIC_SKILLS,
    get_hf_public_skill,
    list_hf_public_skills,
)


def test_public_skills_registered_and_leakage_free():
    ids = {s["id"] for s in list_hf_public_skills()}
    for sid in (
        "hf_public_sst2_instruct",
        "hf_public_agnews_instruct",
        "hf_public_bbh_boolean_instruct",
        "hf_public_gsm8k_instruct",
    ):
        assert sid in ids
    for skill in PUBLIC_SKILLS.values():
        assert skill.leakage_audit["leakage_free"] is True
        assert skill.leakage_audit["total_split_overlap"] == 0
        assert skill.panel().passes_nn is True


def test_public_splits_disjoint_and_nonempty():
    for sid in (
        "hf_public_sst2_instruct",
        "hf_public_agnews_instruct",
        "hf_public_bbh_boolean_instruct",
        "hf_public_gsm8k_instruct",
    ):
        skill = get_hf_public_skill(sid)
        assert skill is not None
        ids = [
            {it["id"] for it in split}
            for split in (
                skill.train_items,
                skill.heldout_items,
                skill.confirmation_items,
                skill.fresh_ood_items,
            )
        ]
        assert all(split for split in ids)
        seen: set[str] = set()
        for split in ids:
            assert seen.isdisjoint(split)
            seen |= split


def test_public_answer_formats_are_disclosed():
    sst2 = get_hf_public_skill("hf_public_sst2_instruct")
    agnews = get_hf_public_skill("hf_public_agnews_instruct")
    bbh = get_hf_public_skill("hf_public_bbh_boolean_instruct")
    gsm = get_hf_public_skill("hf_public_gsm8k_instruct")
    assert sst2.spec.to_dict()["target"]["format"].startswith("single-letter")
    assert "D=Sci/Tech" in agnews.spec.to_dict()["target"]["format"]
    assert bbh.spec.to_dict()["target"]["format"] == "single-word True/False"
    assert "single-token numeric" in gsm.spec.to_dict()["target"]["format"]


def test_public_fewshot_variants_exist():
    for base in (
        "hf_public_sst2_instruct",
        "hf_public_agnews_instruct",
        "hf_public_bbh_boolean_instruct",
        "hf_public_gsm8k_instruct",
    ):
        few = get_hf_public_skill(base.replace("_instruct", "_fewshot_instruct"))
        assert few is not None
        assert all(
            it["prompt"].startswith("Examples:")
            for it in few.heldout_items
        )
