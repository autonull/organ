"""Eval grader tests (README §13; deferred after G7).

Deterministic — no model, no sandbox, no network.
"""

from __future__ import annotations

from organforge.eval.graders import (
    execution_grader,
    normalize_answer,
    exact_match_grader,
    pass_at_1,
)


def test_normalize_answer():
    assert normalize_answer("  Hello, World!  ") == "hello, world!"
    assert normalize_answer('"The Answer"') == "the answer"
    assert normalize_answer("  Multiple   Spaces ") == "multiple spaces"


def test_exact_match_grader():
    assert exact_match_grader("132", "132") is True
    assert exact_match_grader("132 ", "132") is True
    assert exact_match_grader("Yes", "yes") is True
    assert exact_match_grader("132", "133") is False


def test_pass_at_1():
    generations = [
        ["132"], ["yes"], ["no"],  # first 2 correct, 3rd wrong
    ]
    references = ["132", "yes", "132"]
    assert pass_at_1(generations, references) == 2 / 3

    # Empty generations -> fail.
    assert pass_at_1([[]], ["x"]) == 0.0
    # Empty overall -> 0.0.
    assert pass_at_1([], []) == 0.0


def test_pass_at_1_custom_grader():
    def len_grader(pred, ref):
        return len(pred) == len(ref)
    generations = [["ab"], ["abc"], ["a"]]
    references = ["xy", "wxyz", "z"]
    assert pass_at_1(generations, references, grader=len_grader) == 2 / 3


def test_execution_grader_all_match():
    def execute(code, case):
        # trivial: return the case's expected output regardless of code
        return case["expected"]
    cases = [
        {"input": "add(1,2)", "expected": "3"},
        {"input": "add(2,2)", "expected": "4"},
    ]
    score = execution_grader("pred", "ref", cases, execute)
    assert score == 1.0


def test_execution_grader_partial_match():
    def execute(code, case):
        # Reference code produces the expected output; prediction code only
        # matches on the first case.
        if code == "ref":
            return case["expected"]
        if case["input"] == "add(1,2)":
            return case["expected"]
        return "wrong"
    cases = [
        {"input": "add(1,2)", "expected": "3"},
        {"input": "add(2,2)", "expected": "4"},
    ]
    score = execution_grader("pred", "ref", cases, execute)
    assert score == 0.5


def test_execution_grader_empty_cases():
    def execute(code, case):
        return case["expected"]
    assert execution_grader("pred", "ref", [], execute) == 0.0


def test_execution_grader_runtime_error_counts_as_fail():
    def execute(code, case):
        raise RuntimeError("sandbox crashed")
    cases = [{"input": "x", "expected": "y"}]
    assert execution_grader("pred", "ref", cases, execute) == 0.0
