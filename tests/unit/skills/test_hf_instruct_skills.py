"""Tests for HF instruction-tuned skill registry additions (TODO4 F5)."""

from organforge.skills.hf_instruct import (
    _arith_mcq_parser,
    get_hf_instruct_skill,
    list_hf_instruct_skills,
)


def test_arithmetic_mcq_skill_registered_and_panel_passes():
    skill = get_hf_instruct_skill("hf_arithmetic_mcq_instruct")
    assert skill is not None
    assert skill.panel().passes_nn is True
    assert skill.leakage_audit["leakage_free"] is True
    ids = {s["id"] for s in list_hf_instruct_skills()}
    assert "hf_arithmetic_mcq_instruct" in ids


def test_mcq_parser_handles_lowercase_and_uppercase_letters():
    assert _arith_mcq_parser("(a) 8").fields["answer"] == "A"
    assert _arith_mcq_parser("The correct answer is C.").fields["answer"] == "C"
    assert _arith_mcq_parser("4 - 7") is None


def test_semantic_label_skill_is_clean_and_parses_letters():
    from organforge.skills.hf_instruct import _semantic_label_parser
    skill = get_hf_instruct_skill("hf_semantic_label_instruct")
    assert skill is not None
    assert skill.panel().passes_nn is True
    assert skill.leakage_audit["leakage_free"] is True
    assert _semantic_label_parser("A").fields["answer"] == "A"
    assert _semantic_label_parser("The answer is B.").fields["answer"] == "B"
    words = (
        {it["word"] for it in skill.train_items}
        | {it["word"] for it in skill.heldout_items}
        | {it["word"] for it in skill.ood_items}
    )
    assert len(words) == 128


def test_fresh_semantic_ood_skill_uses_unused_words():
    fresh = get_hf_instruct_skill("hf_semantic_label_fresh_instruct")
    original = get_hf_instruct_skill("hf_semantic_label_instruct")
    assert fresh is not None and original is not None
    assert fresh.leakage_audit["leakage_free"] is True
    used = {
        it["word"]
        for split in (original.train_items, original.heldout_items,
                      original.ood_items)
        for it in split
    }
    fresh_ood = {it["word"] for it in fresh.ood_items}
    assert len(fresh_ood) == 32
    assert fresh_ood.isdisjoint(used)


def test_word_length_parity_skill_is_balanced_and_leakage_free():
    from collections import Counter
    skill = get_hf_instruct_skill("hf_word_length_parity_instruct")
    assert skill is not None
    assert skill.panel().passes_nn is True
    assert skill.leakage_audit["leakage_free"] is True
    splits = (skill.train_items, skill.heldout_items, skill.ood_items)
    all_words = [it["word"] for split in splits for it in split]
    assert len(all_words) == len(set(all_words)) == 128
    for split in splits:
        labels = Counter(it["answer"] for it in split)
        assert labels["A"] == labels["B"]
        for it in split:
            expected = "A" if len(it["word"]) % 2 == 0 else "B"
            assert it["answer"] == expected
