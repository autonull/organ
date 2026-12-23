"""M4-2 acceptance: exact_parser grounding panel N/N (DET).

- parser_ref deterministic (same text => same CoreInput)
- panel N/N passes when all fixtures match
- panel fails (not N/N) when any fixture mismatches
- below floor => not meets_floor
- default parser_ref parses key=value text deterministically
- broken parser => panel not N/N => HOLD
"""

from __future__ import annotations

from organforge.grounding.exact_parser import (
    CoreInput,
    ExactParserGrounding,
    GroundingPanelResult,
    run_grounding_panel,
)


def _fixtures() -> list[tuple[str, CoreInput]]:
    return [
        ("a=1;b=2", CoreInput(fields={"a": "1", "b": "2"})),
        ("x=10", CoreInput(fields={"x": "10"})),
        ("flag; k=v", CoreInput(fields={"flag": True, "k": "v"})),
    ]


def test_parser_ref_deterministic():
    grounding = ExactParserGrounding(fixtures=_fixtures())
    t1 = grounding.parse("a=1;b=2")
    t2 = grounding.parse("a=1;b=2")
    assert t1 == t2


def test_default_parser_ref_parses_key_value():
    ci = ExactParserGrounding().parse("a=1;b=2")
    assert ci == CoreInput(fields={"a": "1", "b": "2"})


def test_panel_passes_nn_when_all_match():
    grounding = ExactParserGrounding(fixtures=_fixtures())
    result = grounding.run_panel()
    assert result.passes_nn is True
    assert result.accuracy == 1.0
    assert result.meets_floor is True
    assert result.total == 3
    assert result.passed == 3


def test_panel_fails_nn_when_any_mismatch():
    bad_fixtures = [
        ("a=1", CoreInput(fields={"a": "1"})),  # matches
        ("b=2", CoreInput(fields={"b": "99"})),  # mismatch
    ]
    grounding = ExactParserGrounding(fixtures=bad_fixtures)
    result = grounding.run_panel()
    assert result.passes_nn is False
    assert result.accuracy == 0.5
    assert result.meets_floor is False  # 0.5 < 0.90 floor


def test_broken_parser_rejected():
    def broken(text: str) -> CoreInput:
        return CoreInput(fields={})  # always wrong

    grounding = ExactParserGrounding(parser_ref=broken, fixtures=_fixtures())
    result = grounding.run_panel()
    assert result.passes_nn is False
    assert result.passed == 0


def test_run_grounding_panel_convenience():
    result = run_grounding_panel(
        lambda t: CoreInput(fields={"t": t}),
        [("x", CoreInput(fields={"t": "x"}))],
        floor=0.90,
    )
    assert result.passes_nn is True
    assert result.meets_floor is True
