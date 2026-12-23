"""Eval graders (README §13).

Graders score model predictions against gold references:
  - exact-match (BBH, GSM8K): string equality after normalization
  - execution-based via sandbox (CRUXEval / HumanEval): pass@1, code runs
    in the sandbox and is compared to a reference implementation's output
  - pass@1: fraction of problems where at least one generation passes

Pure stdlib. Execution-based grading delegates to a caller-supplied
sandbox executor so the grader stays backend-agnostic and safe.
"""

from __future__ import annotations

from typing import Any, Callable


def normalize_answer(text: str) -> str:
    """Normalize an answer for exact-match comparison.

    Lowercases, strips whitespace, removes surrounding quotes and trailing
    punctuation, and collapses internal whitespace.
    """
    text = text.strip().strip('"').strip("'").strip()
    text = " ".join(text.split())
    return text.lower()


def exact_match_grader(prediction: str, reference: str) -> bool:
    """Exact-match grade (BBH / GSM8K). Returns True if normalized
    prediction equals normalized reference."""
    return normalize_answer(prediction) == normalize_answer(reference)


def pass_at_1(
    generations: list[list[str]],
    references: list[str],
    grader: Callable[[str, str], bool] = exact_match_grader,
) -> float:
    """pass@1: fraction of problems where the first generation passes.

    *generations[i]* is the list of candidate outputs for problem *i*; only
    the first candidate is used (pass@1 = greedy/single-shot).
    *references[i]* is the gold reference.
    """
    n = len(references)
    if n == 0:
        return 0.0
    passed = 0
    for gens, ref in zip(generations, references):
        if gens and grader(gens[0], ref):
            passed += 1
    return passed / n


def execution_grader(
    prediction_code: str,
    reference_code: str,
    test_cases: list[dict[str, Any]],
    execute: Callable[[str, dict[str, Any]], Any],
) -> float:
    """Execution-based grade (CRUXEval / HumanEval).

    Runs *prediction_code* and *reference_code* through *execute(code,
    test_case)* for each test case and returns the fraction of test cases
    where the prediction matches the reference output. *execute* is supplied
    by the caller (wired to the OrganForge sandbox) so code never runs in
    this process.
    """
    if not test_cases:
        return 0.0
    matches = 0
    for case in test_cases:
        try:
            pred_out = execute(prediction_code, case)
            ref_out = execute(reference_code, case)
        except Exception:  # noqa: BLE001 — execution error counts as fail
            continue
        if pred_out == ref_out:
            matches += 1
    return matches / len(test_cases)


__all__ = [
    "normalize_answer",
    "exact_match_grader",
    "pass_at_1",
    "execution_grader",
]
