"""Eval harness loader tests (README §13; deferred after G7).

Deterministic, synthetic fixtures — no model download, no network.
"""

from __future__ import annotations

from organforge.eval.bbh import BBHLoader
from organforge.eval.crux_eval import CRUXEvalLoader
from organforge.eval.gsm8k import GSM8KLoader
from organforge.eval.human_eval import HumanEvalLoader
from organforge.eval.loader import (
    BenchmarkItem,
    LeakageAudit,
    LoaderRegistry,
    default_loader_registry,
)


def _item(item_id: str, family: str, prompt: str, ref: str) -> BenchmarkItem:
    return BenchmarkItem(
        id=item_id, family=family, input=prompt, reference=ref,
    )


def test_benchmark_item_hash_stable():
    a = BenchmarkItem(id="x", family="bbh", input="prompt", reference="ref")
    b = BenchmarkItem(id="x", family="bbh", input="prompt", reference="ref")
    assert a.item_hash() == b.item_hash()
    assert len(a.item_hash()) == 64


def test_benchmark_item_hash_changes_with_input():
    a = BenchmarkItem(id="x", family="bbh", input="prompt A", reference="ref")
    b = BenchmarkItem(id="x", family="bbh", input="prompt B", reference="ref")
    assert a.item_hash() != b.item_hash()


def test_leakage_audit_clean():
    bench = [_item("b1", "f", "unique prompt A", "ref A")]
    train = [_item("t1", "f", "different training prompt", "ref T")]
    audit = LeakageAudit.compute(bench, train)
    assert audit.clean is True
    assert audit.item_overlap == 0
    assert audit.name_overlap == 0


def test_leakage_audit_item_overlap():
    shared = BenchmarkItem(id="s", family="f", input="shared input here", reference="r")
    bench = [shared, _item("b1", "f", "unique prompt B", "ref B")]
    train = [shared, _item("t1", "f", "other training", "ref T")]
    audit = LeakageAudit.compute(bench, train)
    assert audit.clean is False
    assert audit.item_overlap == 1


def test_leakage_audit_name_overlap():
    bench = [_item("b1", "f", "Alice went to Paris", "ref")]
    train = [_item("t1", "f", "Alice visited London", "ref")]
    audit = LeakageAudit.compute(bench, train)
    assert audit.clean is False
    assert audit.name_overlap >= 1  # "Alice" shared


def test_bbh_loader():
    loader = BBHLoader()
    assert loader.id == "bbh"
    assert loader.family == "bbh"
    items = loader.load()
    assert len(items) == 5
    assert all(it.family == "bbh" for it in items)
    assert items[0].id == "bbh_bool_001"


def test_gsm8k_loader():
    loader = GSM8KLoader()
    items = loader.load()
    assert len(items) == 5
    assert items[0].family == "gsm8k"


def test_human_eval_loader():
    loader = HumanEvalLoader()
    items = loader.load()
    assert len(items) == 3
    assert items[0].family == "human_eval"
    assert "test_cases" in items[0].metadata


def test_crux_eval_loader():
    loader = CRUXEvalLoader()
    items = loader.load()
    assert len(items) == 4
    families = {it.family for it in items}
    assert families == {"crux_eval_o", "crux_eval_i"}


def test_loader_registry_register_get_list():
    registry = LoaderRegistry()
    loader = BBHLoader()
    registry.register(loader)
    assert registry.get("bbh") is loader
    assert "bbh" in registry.list()
    assert registry.get("nope") is None


def test_default_loader_registry():
    registry = default_loader_registry()
    for expected in ("bbh", "gsm8k", "human_eval", "crux_eval"):
        assert registry.get(expected) is not None, expected
    assert set(registry.list()) == {"bbh", "crux_eval", "gsm8k", "human_eval"}


def test_loader_leakage_audit_vs_training():
    loader = BBHLoader()
    # No overlap with a disjoint training set.
    train = [_item("t1", "other", "totally different training prompt", "ref")]
    audit = loader.leakage_audit(train)
    assert audit.clean is True