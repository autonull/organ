"""AnswerCheck verifier (TODO2 P1-2).

Single checker interface consumed by the repair loop, eval graders,
self-labeling, and tool use. Every checker returns a :class:`CheckResult`
(passed, confidence, reason). Confidence is ``None`` when token
probabilities are absent — it is never fabricated.

Checkers:
  - exact: normalized string equality
  - numeric: tolerance-based numeric comparison
  - code_output: AST/syntax check (sandbox execution deferred to P1-1)
  - word_boundary: required/forbidden word presence
  - negation_aware: detect negated/contradicted answers

Halt: :meth:`halt` refuses impossible/irrelevant requests with a trigger
reason, returning a CheckResult with ``passed=False``.

Zero third-party dependencies: stdlib only.
"""

from __future__ import annotations

import ast
import math
import re
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class CheckResult:
    """Result of a single answer check.

    Attributes:
        passed: whether the check passed.
        confidence: confidence in [0, 1], or ``None`` when token
            probabilities are unavailable (never fabricated).
        reason: human-readable explanation of the outcome.
        checker: name of the checker that produced the result.
    """

    passed: bool
    confidence: float | None
    reason: str
    checker: str

    def to_dict(self) -> dict[str, Any]:
        return {
            "passed": self.passed,
            "confidence": self.confidence,
            "reason": self.reason,
            "checker": self.checker,
        }


class AnswerCheck:
    """Single checker interface with multiple strategies.

    All methods are static and pure: they take candidate text plus an
    optional reference and optional token probabilities, and return a
    :class:`CheckResult`. They never raise on malformed input — they
    degrade gracefully to ``passed=False`` with a reason.
    """

    # ------------------------------------------------------------------ #
    # exact match
    # ------------------------------------------------------------------ #

    @staticmethod
    def exact(
        candidate: str,
        reference: str | None = None,
        *,
        normalize: bool = True,
        token_probs: dict[str, float] | None = None,
    ) -> CheckResult:
        """Exact-match check against *reference*.

        If *reference* is None, passes only when *candidate* is non-empty.
        """
        cand = candidate or ""
        if normalize:
            cand = cand.strip()
            if reference is not None:
                reference = reference.strip()
        if reference is None:
            passed = bool(cand)
            reason = "non-empty candidate" if passed else "empty candidate"
        else:
            passed = cand == reference
            reason = (
                "candidate matches reference"
                if passed
                else f"candidate {cand!r} != reference {reference!r}"
            )
        confidence = AnswerCheck._confidence(token_probs)
        return CheckResult(
            passed=passed, confidence=confidence, reason=reason, checker="exact"
        )

    # ------------------------------------------------------------------ #
    # numeric
    # ------------------------------------------------------------------ #

    @staticmethod
    def numeric(
        candidate: str,
        reference: float | str | None = None,
        *,
        tol: float = 1e-6,
        token_probs: dict[str, float] | None = None,
    ) -> CheckResult:
        """Numeric tolerance comparison.

        Parses the first float found in *candidate* and compares against
        *reference* (or the first float found in *reference* if a string).
        """
        cand_val = AnswerCheck._extract_number(candidate)
        if cand_val is None:
            return CheckResult(
                passed=False,
                confidence=AnswerCheck._confidence(token_probs),
                reason="no numeric value in candidate",
                checker="numeric",
            )
        if reference is None:
            return CheckResult(
                passed=True,
                confidence=AnswerCheck._confidence(token_probs),
                reason=f"numeric value {cand_val} parsed",
                checker="numeric",
            )
        ref_val = (
            AnswerCheck._extract_number(str(reference))
            if isinstance(reference, str)
            else float(reference)
        )
        if ref_val is None:
            return CheckResult(
                passed=False,
                confidence=AnswerCheck._confidence(token_probs),
                reason="no numeric value in reference",
                checker="numeric",
            )
        passed = math.isclose(cand_val, ref_val, abs_tol=tol)
        reason = (
            f"{cand_val} ≈ {ref_val} (tol={tol})"
            if passed
            else f"{cand_val} not ≈ {ref_val} (tol={tol})"
        )
        return CheckResult(
            passed=passed,
            confidence=AnswerCheck._confidence(token_probs),
            reason=reason,
            checker="numeric",
        )

    # ------------------------------------------------------------------ #
    # code output
    # ------------------------------------------------------------------ #

    @staticmethod
    def code_output(
        candidate: str,
        *,
        token_probs: dict[str, float] | None = None,
    ) -> CheckResult:
        """AST/syntax check for code output.

        Validates that *candidate* parses as valid Python. Full sandbox
        execution is deferred to P1-1 (bubblewrap/nsjail); this checker
        performs a syntax-only pass so it remains runnable without a
        sandbox backend.
        """
        cand = candidate or ""
        try:
            ast.parse(cand)
            passed = True
            reason = "valid Python syntax"
        except SyntaxError as exc:
            passed = False
            reason = f"syntax error: {exc.msg} at line {exc.lineno}"
        return CheckResult(
            passed=passed,
            confidence=AnswerCheck._confidence(token_probs),
            reason=reason,
            checker="code_output",
        )

    # ------------------------------------------------------------------ #
    # word boundary
    # ------------------------------------------------------------------ #

    @staticmethod
    def word_boundary(
        candidate: str,
        *,
        required: list[str] | None = None,
        forbidden: list[str] | None = None,
        token_probs: dict[str, float] | None = None,
    ) -> CheckResult:
        """Required/forbidden word presence using word boundaries.

        Passes when every *required* word appears (as a whole word) and no
        *forbidden* word appears. Case-insensitive.
        """
        text = (candidate or "").lower()
        words = set(re.findall(r"\b\w+\b", text))
        required = required or []
        forbidden = forbidden or []

        missing = [w for w in required if w.lower() not in words]
        present_forbidden = [w for w in forbidden if w.lower() in words]

        if missing:
            passed = False
            reason = f"missing required words: {missing}"
        elif present_forbidden:
            passed = False
            reason = f"forbidden words present: {present_forbidden}"
        else:
            passed = True
            reason = "word-boundary constraints satisfied"
        return CheckResult(
            passed=passed,
            confidence=AnswerCheck._confidence(token_probs),
            reason=reason,
            checker="word_boundary",
        )

    # ------------------------------------------------------------------ #
    # negation-aware
    # ------------------------------------------------------------------ #

    _NEGATION_WORDS = (
        "not",
        "no",
        "never",
        "none",
        "neither",
        "nor",
        "cannot",
        "can't",
        "don't",
        "doesn't",
        "won't",
        "isn't",
        "aren't",
        "wasn't",
        "weren't",
        "hasn't",
        "haven't",
        "hadn't",
        "wouldn't",
        "shouldn't",
        "couldn't",
        "without",
        "lacking",
    )

    @staticmethod
    def negation_aware(
        candidate: str,
        reference: str | None = None,
        *,
        token_probs: dict[str, float] | None = None,
    ) -> CheckResult:
        """Negation-aware comparison.

        Detects when *candidate* contradicts *reference* through negation
        (e.g. reference says "valid" but candidate says "not valid").
        Passes when the candidate's polarity agrees with the reference.
        If *reference* is None, passes when no negation is detected in the
        candidate (treating an unnegated statement as the default positive).
        """
        text = (candidate or "").lower()
        words = set(re.findall(r"\b\w+\b", text))
        has_negation = any(w in words for w in AnswerCheck._NEGATION_WORDS)

        if reference is None:
            passed = not has_negation
            reason = (
                "no negation detected"
                if passed
                else f"negation detected without reference"
            )
        else:
            ref_text = str(reference or "").lower()
            ref_words = set(re.findall(r"\b\w+\b", ref_text))
            ref_neg = any(w in ref_words for w in AnswerCheck._NEGATION_WORDS)
            # Polarity agreement: both negated or both unnegated.
            passed = has_negation == ref_neg
            if passed:
                reason = "polarity agrees with reference"
            else:
                reason = "candidate negates reference (or vice versa)"
        return CheckResult(
            passed=passed,
            confidence=AnswerCheck._confidence(token_probs),
            reason=reason,
            checker="negation_aware",
        )

    # ------------------------------------------------------------------ #
    # halt
    # ------------------------------------------------------------------ #

    @staticmethod
    def halt(trigger: str) -> CheckResult:
        """Refuse an impossible/irrelevant request.

        Returns a CheckResult with ``passed=False`` and the *trigger*
        reason recorded. Confidence is ``None`` (no probabilistic claim
        is made about a refusal).
        """
        return CheckResult(
            passed=False,
            confidence=None,
            reason=trigger,
            checker="halt",
        )

    # ------------------------------------------------------------------ #
    # dispatcher
    # ------------------------------------------------------------------ #

    @staticmethod
    def check(
        strategy: str,
        candidate: str,
        reference: str | None = None,
        *,
        token_probs: dict[str, float] | None = None,
        **kwargs: Any,
    ) -> CheckResult:
        """Dispatch to a named checker strategy.

        Unknown strategies return ``passed=False`` with a reason naming the
        unknown strategy (never raise).
        """
        strategies = {
            "exact": AnswerCheck.exact,
            "numeric": AnswerCheck.numeric,
            "code_output": AnswerCheck.code_output,
            "word_boundary": AnswerCheck.word_boundary,
            "negation_aware": AnswerCheck.negation_aware,
        }
        fn = strategies.get(strategy)
        if fn is None:
            return CheckResult(
                passed=False,
                confidence=None,
                reason=f"unknown check strategy: {strategy!r}",
                checker="halt",
            )
        return fn(candidate, reference, token_probs=token_probs, **kwargs)

    # ------------------------------------------------------------------ #
    # internals
    # ------------------------------------------------------------------ #

    @staticmethod
    def _extract_number(text: str) -> float | None:
        """Extract the first float from *text*, or None."""
        match = re.search(
            r"[-+]?(?:\d+\.?\d*|\.\d+)(?:[eE][-+]?\d+)?", text or ""
        )
        if not match:
            return None
        try:
            return float(match.group(0))
        except ValueError:
            return None

    @staticmethod
    def _confidence(token_probs: dict[str, float] | None) -> float | None:
        """Return confidence from token probabilities, or None.

        Never fabricates confidence: if no probabilities are supplied,
        returns None.
        """
        if not token_probs:
            return None
        probs = [p for p in token_probs.values() if isinstance(p, (int, float))]
        if not probs:
            return None
        return float(sum(probs) / len(probs))


__all__ = ["CheckResult", "AnswerCheck"]
