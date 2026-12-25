"""Tests for the length-extrapolation parity family (TODO7 R4)."""

from __future__ import annotations

from collections import Counter

from organforge.experiments.runner import get_skill
from organforge.skills.hf_parity_length import parity_length_extrapolate_skill as s


def test_parity_length_skill_registered_clean_and_balanced():
    assert get_skill(s.id) is s
    assert s.leakage_audit["leakage_free"] is True
    assert s.leakage_audit["total_split_overlap"] == 0
    assert s.panel().passes_nn is True
    assert len(s.train_items) == 64
    assert len(s.heldout_items) == 32
    assert len(s.fresh_ood_8) == 64
    assert len(s.fresh_ood_16) == 64
    assert len(s.ood_items) == 128


def test_parity_length_bands_and_labels():
    for items, lo, hi in (
        (s.train_items, 3, 4), (s.heldout_items, 3, 4),
        (s.fresh_ood_8, 7, 9), (s.fresh_ood_16, 15, 17),
    ):
        assert all(lo <= len(it["word"]) <= hi for it in items)
        assert all(
            it["answer"] == ("A" if len(it["word"]) % 2 == 0 else "B")
            for it in items
        )
        counts = Counter(it["answer"] for it in items)
        assert counts["A"] == counts["B"]
