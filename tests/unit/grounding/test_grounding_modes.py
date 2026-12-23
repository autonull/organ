"""Deferred grounding modes (sensory_socket / host_extract) — stdlib only,
no model/training/network required. Backs the experimental.grounding.* flags.
- SensorySocketGrounding: map_fn(hidden_vector) -> CoreInput; panel N/N,
  accuracy ≥ floor; unusable (HOLD, 0 passed) without map_fn
- HostExtractGrounding: propose_fn(text) + verify_fn(proposed, expected);
  accuracy = verified/total ≥ floor; unusable without propose_fn or verify_fn
- base Grounding: meets_floor, abstract parse/run_panel
"""
from __future__ import annotations

from organforge.grounding.base import (
    Grounding,
    HostExtractGrounding,
    SensorySocketGrounding,
)
from organforge.grounding.exact_parser import CoreInput


def _hidden_fixtures():
    return [
        ([0.1, 0.2], CoreInput(fields={"a": "1"})),
        ([0.3, 0.4], CoreInput(fields={"b": "2"})),
    ]


def _text_fixtures():
    return [
        ("text a", CoreInput(fields={"a": "1"})),
        ("text b", CoreInput(fields={"b": "2"})),
    ]


def test_sensory_socket_requires_map_fn_hold():
    g = SensorySocketGrounding(fixtures=_hidden_fixtures())
    result = g.run_panel()
    assert result.passed == 0
    assert result.accuracy == 0.0
    assert result.meets_floor is False  # HOLD without a trained map


def test_sensory_socket_passes_nn_with_map_fn():
    def map_fn(hidden):
        return CoreInput(fields={"sum": str(sum(hidden))})
    fixtures = [
        ([1, 2], CoreInput(fields={"sum": "3"})),
        ([3, 4], CoreInput(fields={"sum": "7"})),
    ]
    g = SensorySocketGrounding(map_fn=map_fn, fixtures=fixtures)
    result = g.run_panel()
    assert result.passes_nn is True
    assert result.accuracy == 1.0
    assert result.meets_floor is True


def test_sensory_socket_below_floor():
    def map_fn(hidden):
        return CoreInput(fields={"mapped": "wrong"})
    g = SensorySocketGrounding(map_fn=map_fn, fixtures=_hidden_fixtures())
    result = g.run_panel()
    assert result.passes_nn is False
    assert result.accuracy == 0.0


def test_host_extract_requires_propose_and_verify_hold():
    g = HostExtractGrounding(fixtures=_text_fixtures())
    result = g.run_panel()
    assert result.passed == 0
    assert result.meets_floor is False


def test_host_extract_passes_with_propose_and_verify():
    def propose(text):
        return {"field": text.split()[-1]}
    def verify(proposed, expected):
        return proposed.get("field") == list(expected.fields.values())[-1]
    fixtures = [
        ("text a", CoreInput(fields={"v": "a"})),
        ("text b", CoreInput(fields={"v": "b"})),
    ]
    g = HostExtractGrounding(
        propose_fn=propose, verify_fn=verify, fixtures=fixtures,
    )
    result = g.run_panel()
    assert result.passes_nn is True
    assert result.meets_floor is True


def test_host_extract_below_floor():
    def propose(text):
        return {"field": "nope"}
    def verify(proposed, expected):
        return False
    g = HostExtractGrounding(propose_fn=propose, verify_fn=verify,
                             fixtures=_text_fixtures())
    result = g.run_panel()
    assert result.passes_nn is False
    assert result.accuracy == 0.0


def test_grounding_base_meets_floor():
    from organforge.grounding.exact_parser import GroundingPanelResult
    base = Grounding()
    assert base.meets_floor(GroundingPanelResult(10, 9, 0.9, "x")) is True
    assert base.meets_floor(GroundingPanelResult(10, 8, 0.9, "x")) is False


def test_sensory_socket_parse_not_applicable():
    g = SensorySocketGrounding()
    try:
        g.parse("anything")
    except NotImplementedError:
        pass
    else:
        raise AssertionError("sensory_socket.parse should raise NotImplementedError")
