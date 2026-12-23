"""P1-2 unit tests: AnswerCheck verifier.

- correct variants accepted, near-miss/negated rejected
- confidence is None when token probabilities are absent (never fabricated)
- halt response includes trigger reason
"""

from __future__ import annotations

from organforge.infer.verifier import AnswerCheck, CheckResult


def test_exact_match_accepts_correct():
    r = AnswerCheck.exact("42", "42")
    assert r.passed is True
    assert r.checker == "exact"
    assert r.confidence is None  # no token probs


def test_exact_match_rejects_near_miss():
    r = AnswerCheck.exact("42", "43")
    assert r.passed is False
    assert "!=" in r.reason


def test_exact_match_normalizes_whitespace():
    r = AnswerCheck.exact("  42  ", "42")
    assert r.passed is True


def test_numeric_accepts_within_tol():
    r = AnswerCheck.numeric("3.14159", 3.14159, tol=1e-4)
    assert r.passed is True
    assert r.checker == "numeric"


def test_numeric_rejects_outside_tol():
    r = AnswerCheck.numeric("3.14", 3.14159, tol=1e-6)
    assert r.passed is False


def test_numeric_parses_first_number():
    r = AnswerCheck.numeric("the answer is 7", 7)
    assert r.passed is True


def test_numeric_no_number_rejects():
    r = AnswerCheck.numeric("no digits here", 5)
    assert r.passed is False
    assert "no numeric value" in r.reason


def test_code_output_accepts_valid_python():
    r = AnswerCheck.code_output("x = 1 + 2\nprint(x)")
    assert r.passed is True
    assert r.checker == "code_output"


def test_code_output_rejects_syntax_error():
    r = AnswerCheck.code_output("x = 1 +")
    assert r.passed is False
    assert "syntax error" in r.reason.lower()


def test_word_boundary_required_present():
    r = AnswerCheck.word_boundary(
        "The result is valid and complete.",
        required=["result", "valid"],
    )
    assert r.passed is True


def test_word_boundary_required_missing():
    r = AnswerCheck.word_boundary(
        "The result is valid.",
        required=["result", "missing"],
    )
    assert r.passed is False
    assert "missing required" in r.reason


def test_word_boundary_forbidden_present():
    r = AnswerCheck.word_boundary(
        "This is valid.",
        forbidden=["invalid"],
    )
    assert r.passed is True


def test_word_boundary_forbidden_rejects():
    r = AnswerCheck.word_boundary(
        "This is invalid and bad.",
        forbidden=["invalid", "bad"],
    )
    assert r.passed is False
    assert "forbidden words" in r.reason


def test_negation_aware_agrees():
    r = AnswerCheck.negation_aware("not valid", "not valid")
    assert r.passed is True


def test_negation_aware_contradicts():
    r = AnswerCheck.negation_aware("valid", "not valid")
    assert r.passed is False
    assert "negates" in r.reason


def test_negation_aware_no_reference_no_negation_passes():
    r = AnswerCheck.negation_aware("this is valid")
    assert r.passed is True


def test_negation_aware_no_reference_with_negation_rejects():
    r = AnswerCheck.negation_aware("this is not valid")
    assert r.passed is False


def test_confidence_none_without_token_probs():
    r = AnswerCheck.exact("42", "42")
    assert r.confidence is None


def test_confidence_from_token_probs():
    r = AnswerCheck.exact("42", "42", token_probs={"42": 0.9, " ": 0.1})
    assert r.confidence is not None
    assert 0.0 <= r.confidence <= 1.0


def test_confidence_none_with_empty_token_probs():
    r = AnswerCheck.exact("42", "42", token_probs={})
    assert r.confidence is None


def test_halt_returns_failed_with_trigger():
    r = AnswerCheck.halt("irrelevant request: no checkable answer")
    assert r.passed is False
    assert r.confidence is None
    assert r.checker == "halt"
    assert r.reason == "irrelevant request: no checkable answer"


def test_unknown_strategy_returns_halt():
    r = AnswerCheck.check("no_such_strategy", "hello")
    assert r.passed is False
    assert r.checker == "halt"
    assert "unknown check strategy" in r.reason


def test_check_dispatcher_exact():
    r = AnswerCheck.check("exact", "42", "42")
    assert r.passed is True
    assert r.checker == "exact"


def test_result_to_dict():
    r = AnswerCheck.exact("42", "42")
    d = r.to_dict()
    assert d == {
        "passed": True,
        "confidence": None,
        "reason": r.reason,
        "checker": "exact",
    }
