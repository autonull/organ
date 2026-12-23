"""Optional eval loader flag-gating tests (README §13; deferred after G7).

BFCL and τ-bench loaders are disabled unless `experimental.eval.bfcl` /
`experimental.eval.tau_bench` is enabled.
"""

from __future__ import annotations

from organforge.eval.bfcl import BFCLLoader
from organforge.eval.loader import BenchmarkItem
from organforge.eval.tau_bench import TauBenchLoader
from organforge.experimental import (
    all_defaults_disabled,
    is_enabled,
    reset_defaults,
    set_enabled,
)


def test_bfcl_and_tau_bench_flags_default_false():
    assert all_defaults_disabled()
    assert is_enabled("experimental.eval.bfcl") is False
    assert is_enabled("experimental.eval.tau_bench") is False


def test_bfcl_loader_raises_when_disabled():
    try:
        BFCLLoader()
    except RuntimeError:
        pass
    else:
        raise AssertionError("BFCLLoader should raise when flag disabled")


def test_bfcl_loader_works_when_enabled():
    set_enabled("experimental.eval.bfcl", True)
    try:
        loader = BFCLLoader()
        assert loader.id == "bfcl"
        assert loader.family == "bfcl"
        items = loader.load()
        assert len(items) == 3
        assert all(it.family == "bfcl" for it in items)
    finally:
        reset_defaults()
    assert is_enabled("experimental.eval.bfcl") is False


def test_tau_bench_loader_raises_when_disabled():
    try:
        TauBenchLoader()
    except RuntimeError:
        pass
    else:
        raise AssertionError("TauBenchLoader should raise when flag disabled")


def test_tau_bench_loader_works_when_enabled():
    set_enabled("experimental.eval.tau_bench", True)
    try:
        loader = TauBenchLoader()
        assert loader.id == "tau_bench"
        assert loader.family == "tau_bench"
        items = loader.load()
        assert len(items) == 3
        assert all(it.family == "tau_bench" for it in items)
    finally:
        reset_defaults()
    assert is_enabled("experimental.eval.tau_bench") is False


def test_optional_loaders_leakage_audit_when_enabled():
    set_enabled("experimental.eval.bfcl", True)
    set_enabled("experimental.eval.tau_bench", True)
    try:
        train = [
            BenchmarkItem(id="t1", family="other", input="disjoint training", reference="r"),
        ]
        bfcl_audit = BFCLLoader().leakage_audit(train)
        assert bfcl_audit.clean is True

        tau_audit = TauBenchLoader().leakage_audit(train)
        assert tau_audit.clean is True
    finally:
        reset_defaults()
