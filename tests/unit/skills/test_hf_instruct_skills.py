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


def test_fresh3_semantic_ood_uses_new_disjoint_words():
    fresh3 = get_hf_instruct_skill("hf_semantic_label_fresh3_instruct")
    assert fresh3 is not None and fresh3.leakage_audit["leakage_free"] is True
    used = set()
    for sid in (
        "hf_semantic_label_instruct", "hf_semantic_label_fresh_instruct",
        "hf_semantic_label_large_instruct", "hf_semantic_label_fresh2_instruct",
        "hf_word_length_parity_instruct",
        "hf_word_length_parity_fresh_instruct",
    ):
        skill = get_hf_instruct_skill(sid)
        for split in (skill.train_items, skill.heldout_items, skill.ood_items):
            used |= {it["word"] for it in split}
    words = {it["word"] for it in fresh3.ood_items}
    assert len(words) == 64 and words.isdisjoint(used)


def test_fresh2_semantic_ood_uses_new_disjoint_words():
    fresh2 = get_hf_instruct_skill("hf_semantic_label_fresh2_instruct")
    assert fresh2 is not None and fresh2.leakage_audit["leakage_free"] is True
    prior = (
        "hf_semantic_label_instruct",
        "hf_semantic_label_fresh_instruct",
        "hf_semantic_label_large_instruct",
        "hf_word_length_parity_instruct",
        "hf_word_length_parity_fresh_instruct",
    )
    used = set()
    for sid in prior:
        skill = get_hf_instruct_skill(sid)
        for split in (skill.train_items, skill.heldout_items, skill.ood_items):
            used |= {it["word"] for it in split}
    words = {it["word"] for it in fresh2.ood_items}
    assert len(words) == 64
    assert words.isdisjoint(used)
    for it in fresh2.ood_items:
        assert it["answer"] == ("A" if it["category"] == "animal" else "B")


def test_large_semantic_ood_skill_uses_64_unused_words():
    large = get_hf_instruct_skill("hf_semantic_label_large_instruct")
    v1 = get_hf_instruct_skill("hf_semantic_label_instruct")
    fresh = get_hf_instruct_skill("hf_semantic_label_fresh_instruct")
    assert large is not None and large.leakage_audit["leakage_free"] is True
    used = {
        it["word"]
        for skill in (v1, fresh)
        for split in (skill.train_items, skill.heldout_items, skill.ood_items)
        for it in split
    }
    ood_words = {it["word"] for it in large.ood_items}
    assert len(ood_words) == 64
    assert len(ood_words & used) == 0  # train/heldout shared v1 words not in OOD
    for it in large.ood_items:
        expected = "A" if it["category"] == "animal" else "B"
        assert it["answer"] == expected


def test_fresh_parity_ood_skill_uses_disjoint_new_words():
    v1 = get_hf_instruct_skill("hf_word_length_parity_instruct")
    fresh = get_hf_instruct_skill("hf_word_length_parity_fresh_instruct")
    assert fresh is not None and fresh.leakage_audit["leakage_free"] is True
    old_words = {
        it["word"]
        for split in (v1.train_items, v1.heldout_items, v1.ood_items)
        for it in split
    }
    fresh_words = {it["word"] for it in fresh.ood_items}
    assert len(fresh_words) == 64
    assert fresh_words.isdisjoint(old_words)
    for it in fresh.ood_items:
        assert it["answer"] == ("A" if len(it["word"]) % 2 == 0 else "B")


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


def test_fresh3_fewshot_skill_is_frozen_variant():
    from organforge.skills.hf_instruct import get_hf_instruct_skill

    base = get_hf_instruct_skill("hf_semantic_label_fresh3_instruct")
    few = get_hf_instruct_skill("hf_semantic_label_fresh3_fewshot_instruct")
    assert few is not None
    assert len(few.ood_items) == len(base.ood_items)
    assert all(
        it["answer"] == base_it["answer"]
        and it["prompt"].startswith("Examples:")
        and it["prompt"].endswith(base_it["prompt"])
        for it, base_it in zip(few.ood_items, base.ood_items)
    )


def test_fresh4_semantic_ood_uses_new_disjoint_words():
    from organforge.skills.hf_instruct import get_hf_instruct_skill

    fresh4 = get_hf_instruct_skill("hf_semantic_label_fresh4_instruct")
    assert fresh4 is not None and fresh4.leakage_audit["leakage_free"] is True
    used = set()
    for sid in (
        "hf_semantic_label_instruct", "hf_semantic_label_fresh_instruct",
        "hf_semantic_label_large_instruct", "hf_semantic_label_fresh2_instruct",
        "hf_semantic_label_fresh3_instruct",
        "hf_word_length_parity_instruct",
        "hf_word_length_parity_fresh_instruct",
    ):
        skill = get_hf_instruct_skill(sid)
        for split in (skill.train_items, skill.heldout_items, skill.ood_items):
            used |= {it["word"] for it in split}
    words = {it["word"] for it in fresh4.ood_items}
    assert len(words) == 64 and words.isdisjoint(used)
