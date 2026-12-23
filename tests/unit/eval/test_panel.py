"""Eval panel tests (README §13; deferred after G7).

Deterministic — predict_fn matches references so accuracy is controllable;
no model, no network.
"""

from __future__ import annotations

from organforge.eval.bbh import BBHLoader
from organforge.eval.gsm8k import GSM8KLoader
from organforge.eval.loader import BenchmarkItem, LoaderRegistry
from organforge.eval.panel import EvalPanel, PanelSpec


def _matching_predict_fn(reference: str):
    def predict(text: str) -> str:
        return reference
    return predict


def test_panel_spec_manifest_hash_deterministic():
    spec = PanelSpec(
        name="panel-1", loaders=["bbh", "gsm8k"], floor=0.9, seed=7,
    )
    h1 = spec.manifest_hash()
    h2 = spec.manifest_hash()
    assert h1 == h2
    assert len(h1) == 64


def test_panel_spec_manifest_hash_changes_on_post_hoc_edit():
    spec_a = PanelSpec(name="p", loaders=["bbh"], floor=0.9, seed=7)
    spec_b = PanelSpec(name="p", loaders=["bbh"], floor=0.8, seed=7)  # floor changed
    assert spec_a.manifest_hash() != spec_b.manifest_hash()

    spec_c = PanelSpec(name="p", loaders=["bbh", "gsm8k"], floor=0.9, seed=7)
    spec_d = PanelSpec(name="p", loaders=["gsm8k", "bbh"], floor=0.9, seed=7)  # order changed
    assert spec_c.manifest_hash() != spec_d.manifest_hash()


def test_panel_passes_when_above_floor_and_clean():
    registry = LoaderRegistry()
    registry.register(BBHLoader())
    registry.register(GSM8KLoader())
    training = [
        BenchmarkItem(id="t1", family="other", input="disjoint training", reference="r"),
    ]

    # Build an input -> reference lookup so predict_fn returns the actual
    # gold reference (not a literal string).
    ref_lookup = {}
    for loader in (BBHLoader(), GSM8KLoader()):
        for it in loader.load():
            ref_lookup[it.input] = it.reference

    panel = EvalPanel()
    spec = PanelSpec(
        name="pass-panel", loaders=["bbh", "gsm8k"], floor=0.5, seed=7,
    )
    result = panel.run(
        spec=spec,
        registry=registry,
        predict_fn=lambda text: ref_lookup.get(text, "wrong answer"),
        training=training,
        cost={"latency_s": 0.5},
    )
    assert result.overall_passed is True
    assert result.overall_accuracy == 1.0
    assert result.manifest_hash == spec.manifest_hash()
    # cost column emitted.
    assert result.cost == {"latency_s": 0.5}
    for fam in result.family_results.values():
        assert fam.met_floor is True
        assert fam.leakage.clean is True


def test_panel_holds_when_below_floor():
    registry = LoaderRegistry()
    registry.register(BBHLoader())
    training = [BenchmarkItem(id="t1", family="other", input="train", reference="r")]

    panel = EvalPanel()
    spec = PanelSpec(
        name="hold-panel", loaders=["bbh"], floor=0.9, seed=7,
    )
    # predict_fn returns a wrong answer -> accuracy 0 < floor -> HOLD (not passed).
    result = panel.run(
        spec=spec,
        registry=registry,
        predict_fn=lambda text: "wrong answer",
        training=training,
        cost={},
    )
    assert result.overall_passed is False
    assert result.overall_accuracy == 0.0


def test_panel_holds_when_leakage_dirty():
    registry = LoaderRegistry()
    registry.register(BBHLoader())
    # Training set contains a benchmark item -> leakage dirty -> HOLD.
    leaked = BenchmarkItem(id="bbh_bool_001", family="bbh",
                           input="Q: If I have 3 apples and eat 2, how many do I have left?\nA:",
                           reference="1")
    training = [leaked]

    panel = EvalPanel()
    spec = PanelSpec(
        name="leak-panel", loaders=["bbh"], floor=0.0, seed=7,
    )
    result = panel.run(
        spec=spec,
        registry=registry,
        predict_fn=_matching_predict_fn("1"),
        training=training,
        cost={},
    )
    assert result.overall_passed is False
    assert result.family_results["bbh"].leakage.clean is False
    assert result.family_results["bbh"].leakage.item_overlap >= 1


def test_panel_unknown_loader_raises():
    registry = LoaderRegistry()
    panel = EvalPanel()
    spec = PanelSpec(name="x", loaders=["no-such-loader"], seed=7)
    try:
        panel.run(spec, registry, predict_fn=lambda t: "x",
                  training=[], cost={})
    except ValueError:
        pass
    else:
        raise AssertionError("unknown loader should raise ValueError")


def test_panel_register_spec_and_rerun_idempotent():
    panel = EvalPanel()
    spec = PanelSpec(name="re", loaders=["bbh"], seed=7)
    assert panel.register_spec(spec) == "re"
    registry = LoaderRegistry()
    registry.register(BBHLoader())
    training = [BenchmarkItem(id="t1", family="o", input="train", reference="r")]
    r1 = panel.run(spec, registry, predict_fn=lambda t: "1", training=training, cost={})
    r2 = panel.run(spec, registry, predict_fn=lambda t: "1", training=training, cost={})
    assert r1.manifest_hash == r2.manifest_hash
