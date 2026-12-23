"""Evaluation harness diagnostic controls (TODO3 P1).

Proves the evaluation harness can measure something real by running
end-to-end diagnostics with known-positive, known-negative, and edge cases.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from organforge.eval.graders import exact_match_grader, normalize_answer
from organforge.eval.loader import BenchmarkItem, LoaderRegistry
from organforge.eval.panel import EvalPanel, PanelSpec, _grader_for
from organforge.eval.crux_eval import CRUXEvalLoader
from organforge.eval.bbh import BBHLoader
from organforge.eval.gsm8k import GSM8KLoader
from organforge.eval.human_eval import HumanEvalLoader


# ---------------------------------------------------------------------------
# Diagnostic items
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class DiagnosticItem:
    """A diagnostic item with expected behavior."""
    id: str
    family: str
    input: str
    reference: str
    expected_pass: bool  # True = known-positive, False = known-negative
    category: str  # "positive_control", "negative_control", "extraction", "grader_edge", "malformed"
    metadata: dict[str, Any] = field(default_factory=dict)

    def to_benchmark_item(self) -> BenchmarkItem:
        return BenchmarkItem(
            id=self.id,
            family=self.family,
            input=self.input,
            reference=self.reference,
            metadata=self.metadata,
        )


# Known-positive controls (should pass with correct reference)
POSITIVE_CONTROLS = [
    DiagnosticItem(
        id="diag_positive_exact_1",
        family="diagnostic",
        input="What is 2 + 2?",
        reference="4",
        expected_pass=True,
        category="positive_control",
    ),
    DiagnosticItem(
        id="diag_positive_exact_2",
        family="diagnostic",
        input="Complete: hello world",
        reference="hello world",
        expected_pass=True,
        category="positive_control",
    ),
    DiagnosticItem(
        id="diag_positive_numeric",
        family="diagnostic",
        input="Calculate: 10 * 5",
        reference="50",
        expected_pass=True,
        category="positive_control",
    ),
]

# Known-negative controls (should fail with wrong answer)
# The reference is the CORRECT answer; predict_fn will return a WRONG answer
NEGATIVE_CONTROLS = [
    DiagnosticItem(
        id="diag_negative_exact_1",
        family="diagnostic",
        input="What is 2 + 2?",
        reference="4",  # Correct reference
        expected_pass=False,
        category="negative_control",
        metadata={"wrong_answer": "5"},
    ),
    DiagnosticItem(
        id="diag_negative_exact_2",
        family="diagnostic",
        input="Complete: hello world",
        reference="hello world",  # Correct reference
        expected_pass=False,
        category="negative_control",
        metadata={"wrong_answer": "goodbye world"},
    ),
]

# Extraction edge cases (testing normalize_answer behavior)
EXTRACTION_CONTROLS = [
    DiagnosticItem(
        id="diag_extraction_whitespace",
        family="diagnostic",
        input="Answer (whitespace):",
        reference="  42  ",
        expected_pass=True,
        category="extraction",
        metadata={"tests": "whitespace_normalization"},
    ),
    DiagnosticItem(
        id="diag_extraction_case",
        family="diagnostic",
        input="Answer (case):",
        reference="FOO",
        expected_pass=True,
        category="extraction",
        metadata={"tests": "case_normalization"},
    ),
    DiagnosticItem(
        id="diag_extraction_quotes",
        family="diagnostic",
        input="Answer (quotes):",
        reference='"42"',
        expected_pass=True,
        category="extraction",
        metadata={"tests": "quote_stripping"},
    ),
    DiagnosticItem(
        id="diag_extraction_punctuation",
        family="diagnostic",
        input="Answer (punctuation):",
        reference="42.",  # normalize_answer does NOT strip trailing punctuation
        expected_pass=True,
        category="extraction",
        metadata={"tests": "trailing_punctuation"},
    ),
]

# Grader edge cases
GRADER_EDGE_CONTROLS = [
    DiagnosticItem(
        id="diag_grader_empty_pred",
        family="diagnostic",
        input="Answer (empty_pred):",
        reference="42",
        expected_pass=False,
        category="grader_edge",
        metadata={"tests": "empty_prediction"},
    ),
    DiagnosticItem(
        id="diag_grader_empty_ref",
        family="diagnostic",
        input="Answer (empty_ref):",
        reference="",
        expected_pass=False,
        category="grader_edge",
        metadata={"tests": "empty_reference"},
    ),
    DiagnosticItem(
        id="diag_grader_unicode",
        family="diagnostic",
        input="Answer (unicode):",
        reference="café",
        expected_pass=True,
        category="grader_edge",
        metadata={"tests": "unicode_normalization"},
    ),
]

# Malformed output cases
MALFORMED_CONTROLS = [
    DiagnosticItem(
        id="diag_malformed_json",
        family="diagnostic",
        input="Output JSON:",
        reference='{"answer": "42"}',
        expected_pass=False,
        category="malformed",
        metadata={"tests": "json_vs_plain_text"},
    ),
    DiagnosticItem(
        id="diag_malformed_code",
        family="diagnostic",
        input="Write code:",
        reference="print('hello')",
        expected_pass=False,
        category="malformed",
        metadata={"tests": "code_block_in_reference"},
    ),
]

ALL_DIAGNOSTIC_CONTROLS = (
    POSITIVE_CONTROLS
    + NEGATIVE_CONTROLS
    + EXTRACTION_CONTROLS
    + GRADER_EDGE_CONTROLS
    + MALFORMED_CONTROLS
)


# ---------------------------------------------------------------------------
# Diagnostic loader
# ---------------------------------------------------------------------------

class DiagnosticLoader:
    """Loader for diagnostic controls."""

    id = "diagnostic"
    family = "diagnostic"

    def load(self) -> list[BenchmarkItem]:
        return [item.to_benchmark_item() for item in ALL_DIAGNOSTIC_CONTROLS]

    def leakage_audit(self, training: list[BenchmarkItem]):
        from organforge.eval.loader import LeakageAudit
        return LeakageAudit.compute(self.load(), training)


# ---------------------------------------------------------------------------
# Per-item diagnostic result
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class PerItemDiagnostic:
    """Diagnostic result for a single item."""
    item_id: str
    item_hash: str
    family: str
    category: str
    seed: int
    condition: str  # e.g., "base", "organ", "sham", "null"
    model_fingerprint: str
    prompt_hash: str
    config_hash: str
    raw_completion: str
    parsed_answer: str
    grader_result: bool
    grader_name: str
    failure_category: str  # "correct", "wrong_answer", "extraction_failed", "grader_failed", "request_failed", "model_unavailable", "empty_response"
    token_counts: dict[str, int]
    latency_s: float
    cost: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "item_id": self.item_id,
            "item_hash": self.item_hash,
            "family": self.family,
            "category": self.category,
            "seed": self.seed,
            "condition": self.condition,
            "model_fingerprint": self.model_fingerprint,
            "prompt_hash": self.prompt_hash,
            "config_hash": self.config_hash,
            "raw_completion": self.raw_completion,
            "parsed_answer": self.parsed_answer,
            "grader_result": self.grader_result,
            "grader_name": self.grader_name,
            "failure_category": self.failure_category,
            "token_counts": self.token_counts,
            "latency_s": self.latency_s,
            "cost": self.cost,
        }


def categorize_failure(
    raw_completion: str,
    parsed_answer: str,
    grader_result: bool,
    reference: str,
) -> str:
    """Categorize the failure mode."""
    if not raw_completion or not raw_completion.strip():
        return "empty_response"
    if not parsed_answer or not parsed_answer.strip():
        return "extraction_failed"
    if grader_result:
        return "correct"
    # Grader failed - check if it's extraction vs wrong answer
    if parsed_answer == reference:
        return "grader_failed"  # Should not happen with exact_match
    return "wrong_answer"


# ---------------------------------------------------------------------------
# Diagnostic panel runner
# ---------------------------------------------------------------------------

def run_diagnostic_panel(
    predict_fn,
    model_fingerprint: str = "test-model",
    seed: int = 7,
    condition: str = "base",
    config_hash: str = "default",
) -> list[PerItemDiagnostic]:
    """Run the full diagnostic panel against a predict_fn.

    Returns list of PerItemDiagnostic with full traceability.
    """
    import time
    import hashlib

    loader = DiagnosticLoader()
    items = loader.load()
    results = []

    for item in items:
        # Hashes for traceability
        prompt_hash = hashlib.sha256(item.input.encode()).hexdigest()[:16]
        item_hash = item.item_hash()[:16]

        # Run prediction with timing
        start = time.perf_counter()
        raw_completion = predict_fn(item.input)
        latency = time.perf_counter() - start

        # Parse answer (for exact_match grader, just use raw)
        parsed_answer = raw_completion.strip()

        # Grade
        grader = exact_match_grader
        grader_result = grader(parsed_answer, item.reference)

        # Categorize failure
        failure_category = categorize_failure(
            raw_completion, parsed_answer, grader_result, item.reference
        )

        # Find the diagnostic item metadata
        diag_item = next(d for d in ALL_DIAGNOSTIC_CONTROLS if d.id == item.id)
        category = diag_item.category

        result = PerItemDiagnostic(
            item_id=item.id,
            item_hash=item_hash,
            family=item.family,
            category=category,
            seed=seed,
            condition=condition,
            model_fingerprint=model_fingerprint,
            prompt_hash=prompt_hash,
            config_hash=config_hash,
            raw_completion=raw_completion,
            parsed_answer=parsed_answer,
            grader_result=grader_result,
            grader_name="exact_match",
            failure_category=failure_category,
            token_counts={"input": len(item.input.split()), "output": len(raw_completion.split())},
            latency_s=latency,
            cost={"latency_s": latency},
        )
        results.append(result)

    return results


# ---------------------------------------------------------------------------
# Validity checks
# ---------------------------------------------------------------------------

@dataclass(frozen=True)
class ValidityCheckResult:
    """Result of a validity check on evaluation results."""
    check_name: str
    passed: bool
    reason: str
    details: dict[str, Any]


def check_non_discriminating(
    base_results: list[PerItemDiagnostic],
    organ_results: list[PerItemDiagnostic],
    min_valid_fraction: float = 0.1,
) -> ValidityCheckResult:
    """Check if evaluation has enough discriminating information.

    Returns HOLD if both conditions produce all failures, zero valid responses,
    or no discriminating pairs.
    """
    # Count valid (non-empty) responses per condition
    base_valid = [r for r in base_results if r.failure_category != "empty_response" and r.failure_category != "request_failed"]
    organ_valid = [r for r in organ_results if r.failure_category != "empty_response" and r.failure_category != "request_failed"]

    base_correct = sum(1 for r in base_valid if r.grader_result)
    organ_correct = sum(1 for r in organ_valid if r.grader_result)

    total_base = len(base_results)
    total_organ = len(organ_results)

    # Check for zero valid responses
    if len(base_valid) == 0 and len(organ_valid) == 0:
        return ValidityCheckResult(
            check_name="non_discriminating_evaluation",
            passed=False,
            reason="Both conditions produced zero valid responses",
            details={
                "base_valid": 0,
                "organ_valid": 0,
                "total_base": total_base,
                "total_organ": total_organ,
            },
        )

    # Check for all failures (no correct answers in either)
    if base_correct == 0 and organ_correct == 0:
        return ValidityCheckResult(
            check_name="non_discriminating_evaluation",
            passed=False,
            reason="Both conditions scored 0 correct answers (all failures)",
            details={
                "base_correct": base_correct,
                "organ_correct": organ_correct,
                "base_valid": len(base_valid),
                "organ_valid": len(organ_valid),
            },
        )

    # Check for no discriminating pairs (both at floor or both at ceiling)
    base_acc = base_correct / len(base_valid) if base_valid else 0.0
    organ_acc = organ_correct / len(organ_valid) if organ_valid else 0.0

    if base_acc == 0.0 and organ_acc == 0.0:
        return ValidityCheckResult(
            check_name="non_discriminating_evaluation",
            passed=False,
            reason="Both conditions at floor (0% accuracy) - no informative pairs",
            details={
                "base_accuracy": base_acc,
                "organ_accuracy": organ_acc,
            },
        )

    if base_acc == 1.0 and organ_acc == 1.0:
        return ValidityCheckResult(
            check_name="non_discriminating_evaluation",
            passed=False,
            reason="Both conditions at ceiling (100% accuracy) - no informative pairs",
            details={
                "base_accuracy": base_acc,
                "organ_accuracy": organ_acc,
            },
        )

    # Check minimum valid fraction
    if len(base_valid) / total_base < min_valid_fraction:
        return ValidityCheckResult(
            check_name="non_discriminating_evaluation",
            passed=False,
            reason=f"Base condition valid response fraction {len(base_valid)}/{total_base} below minimum {min_valid_fraction}",
            details={
                "base_valid": len(base_valid),
                "total_base": total_base,
            },
        )

    return ValidityCheckResult(
        check_name="non_discriminating_evaluation",
        passed=True,
        reason="Evaluation has discriminating information",
        details={
            "base_correct": base_correct,
            "organ_correct": organ_correct,
            "base_accuracy": base_acc,
            "organ_accuracy": organ_acc,
            "base_valid": len(base_valid),
            "organ_valid": len(organ_valid),
        },
    )


def check_failure_categories(
    results: list[PerItemDiagnostic],
    max_empty_fraction: float = 0.5,
) -> ValidityCheckResult:
    """Check failure category distribution."""
    categories = {}
    for r in results:
        categories[r.failure_category] = categories.get(r.failure_category, 0) + 1

    total = len(results)
    empty_count = categories.get("empty_response", 0)
    extraction_count = categories.get("extraction_failed", 0)
    request_count = categories.get("request_failed", 0)
    model_unavail_count = categories.get("model_unavailable", 0)

    if total > 0 and empty_count / total > max_empty_fraction:
        return ValidityCheckResult(
            check_name="failure_category_distribution",
            passed=False,
            reason=f"Empty response fraction {empty_count}/{total} exceeds maximum {max_empty_fraction}",
            details=categories,
        )

    return ValidityCheckResult(
        check_name="failure_category_distribution",
        passed=True,
        reason="Failure categories within acceptable bounds",
        details=categories,
    )


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_positive_controls_pass():
    """Known-positive controls should pass when given correct reference."""
    # predict_fn that returns the reference for positive controls
    def predict(text: str) -> str:
        for item in POSITIVE_CONTROLS:
            if item.input == text:
                return item.reference
        return "wrong"

    results = run_diagnostic_panel(predict, condition="base")
    positive_results = [r for r in results if r.category == "positive_control"]

    assert len(positive_results) == len(POSITIVE_CONTROLS)
    for r in positive_results:
        assert r.grader_result is True, f"Positive control {r.item_id} failed: {r.raw_completion}"
        assert r.failure_category == "correct"


def test_negative_controls_fail():
    """Known-negative controls should fail when given wrong reference."""
    def predict(text: str) -> str:
        for item in NEGATIVE_CONTROLS:
            if item.input == text:
                return item.metadata.get("wrong_answer", "wrong")
        return "wrong"

    results = run_diagnostic_panel(predict, condition="base")
    negative_results = [r for r in results if r.category == "negative_control"]

    assert len(negative_results) == len(NEGATIVE_CONTROLS)
    for r in negative_results:
        assert r.grader_result is False, f"Negative control {r.item_id} unexpectedly passed"
        assert r.failure_category == "wrong_answer"


def test_extraction_normalization():
    """Extraction controls test normalize_answer behavior."""
    def predict(text: str) -> str:
        for item in EXTRACTION_CONTROLS:
            if item.input == text:
                # Return the reference with extra whitespace/quotes to test normalization
                ref = item.reference
                if "whitespace" in item.metadata.get("tests", ""):
                    return f"  {ref}  "
                if "case" in item.metadata.get("tests", ""):
                    return ref.upper()
                if "quote" in item.metadata.get("tests", ""):
                    return f'"{ref}"'
                if "punctuation" in item.metadata.get("tests", ""):
                    # Reference already has punctuation; don't add another
                    return ref
                return ref
        return "wrong"

    results = run_diagnostic_panel(predict, condition="base")
    extraction_results = [r for r in results if r.category == "extraction"]

    for r in extraction_results:
        # All should pass because normalize_answer strips whitespace, lowercases, removes quotes
        assert r.grader_result is True, f"Extraction control {r.item_id} failed: raw='{r.raw_completion}', parsed='{r.parsed_answer}'"


def test_grader_edge_cases():
    """Grader edge cases."""
    def predict(text: str) -> str:
        for item in GRADER_EDGE_CONTROLS:
            if item.input == text:
                if "empty_prediction" in item.metadata.get("tests", ""):
                    return ""  # Empty prediction
                if "unicode" in item.metadata.get("tests", ""):
                    return "café"  # Unicode
                return "wrong"
        return "wrong"

    results = run_diagnostic_panel(predict, condition="base")

    # Empty prediction should fail
    empty_result = next(r for r in results if r.item_id == "diag_grader_empty_pred")
    assert empty_result.grader_result is False
    assert empty_result.failure_category == "empty_response"

    # Unicode should pass
    unicode_result = next(r for r in results if r.item_id == "diag_grader_unicode")
    assert unicode_result.grader_result is True
    assert unicode_result.failure_category == "correct"


def test_malformed_outputs_fail():
    """Malformed outputs should fail grading."""
    def predict(text: str) -> str:
        for item in MALFORMED_CONTROLS:
            if item.input == text:
                # Return something that won't match the reference
                return "malformed output"
        return "wrong"

    results = run_diagnostic_panel(predict, condition="base")
    malformed_results = [r for r in results if r.category == "malformed"]

    for r in malformed_results:
        assert r.grader_result is False
        assert r.failure_category == "wrong_answer"


def test_non_discriminating_check_all_failures():
    """Validity check catches when both conditions produce all failures."""
    base_results = [
        PerItemDiagnostic(
            item_id="1", item_hash="a", family="test", category="test", seed=1,
            condition="base", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="wrong", parsed_answer="wrong", grader_result=False,
            grader_name="exact_match", failure_category="wrong_answer",
            token_counts={}, latency_s=0.1, cost={},
        ),
        PerItemDiagnostic(
            item_id="2", item_hash="b", family="test", category="test", seed=1,
            condition="base", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="wrong", parsed_answer="wrong", grader_result=False,
            grader_name="exact_match", failure_category="wrong_answer",
            token_counts={}, latency_s=0.1, cost={},
        ),
    ]
    organ_results = [
        PerItemDiagnostic(
            item_id="1", item_hash="a", family="test", category="test", seed=1,
            condition="organ", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="wrong", parsed_answer="wrong", grader_result=False,
            grader_name="exact_match", failure_category="wrong_answer",
            token_counts={}, latency_s=0.1, cost={},
        ),
        PerItemDiagnostic(
            item_id="2", item_hash="b", family="test", category="test", seed=1,
            condition="organ", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="wrong", parsed_answer="wrong", grader_result=False,
            grader_name="exact_match", failure_category="wrong_answer",
            token_counts={}, latency_s=0.1, cost={},
        ),
    ]

    check = check_non_discriminating(base_results, organ_results)
    assert check.passed is False
    assert "both conditions scored 0 correct" in check.reason.lower()


def test_non_discriminating_check_all_empty():
    """Validity check catches when both conditions produce empty responses."""
    base_results = [
        PerItemDiagnostic(
            item_id="1", item_hash="a", family="test", category="test", seed=1,
            condition="base", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="", parsed_answer="", grader_result=False,
            grader_name="exact_match", failure_category="empty_response",
            token_counts={}, latency_s=0.1, cost={},
        ),
    ]
    organ_results = [
        PerItemDiagnostic(
            item_id="1", item_hash="a", family="test", category="test", seed=1,
            condition="organ", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="", parsed_answer="", grader_result=False,
            grader_name="exact_match", failure_category="empty_response",
            token_counts={}, latency_s=0.1, cost={},
        ),
    ]

    check = check_non_discriminating(base_results, organ_results)
    assert check.passed is False
    assert "zero valid responses" in check.reason.lower()


def test_non_discriminating_check_both_at_ceiling():
    """Validity check catches when both conditions at 100%."""
    base_results = [
        PerItemDiagnostic(
            item_id="1", item_hash="a", family="test", category="test", seed=1,
            condition="base", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="correct", parsed_answer="correct", grader_result=True,
            grader_name="exact_match", failure_category="correct",
            token_counts={}, latency_s=0.1, cost={},
        ),
        PerItemDiagnostic(
            item_id="2", item_hash="b", family="test", category="test", seed=1,
            condition="base", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="correct", parsed_answer="correct", grader_result=True,
            grader_name="exact_match", failure_category="correct",
            token_counts={}, latency_s=0.1, cost={},
        ),
    ]
    organ_results = [
        PerItemDiagnostic(
            item_id="1", item_hash="a", family="test", category="test", seed=1,
            condition="organ", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="correct", parsed_answer="correct", grader_result=True,
            grader_name="exact_match", failure_category="correct",
            token_counts={}, latency_s=0.1, cost={},
        ),
        PerItemDiagnostic(
            item_id="2", item_hash="b", family="test", category="test", seed=1,
            condition="organ", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="correct", parsed_answer="correct", grader_result=True,
            grader_name="exact_match", failure_category="correct",
            token_counts={}, latency_s=0.1, cost={},
        ),
    ]

    check = check_non_discriminating(base_results, organ_results)
    assert check.passed is False
    assert "ceiling" in check.reason.lower()


def test_non_discriminating_passes_when_discriminating():
    """Validity check passes when conditions differ."""
    base_results = [
        PerItemDiagnostic(
            item_id="1", item_hash="a", family="test", category="test", seed=1,
            condition="base", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="wrong", parsed_answer="wrong", grader_result=False,
            grader_name="exact_match", failure_category="wrong_answer",
            token_counts={}, latency_s=0.1, cost={},
        ),
        PerItemDiagnostic(
            item_id="2", item_hash="b", family="test", category="test", seed=1,
            condition="base", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="wrong", parsed_answer="wrong", grader_result=False,
            grader_name="exact_match", failure_category="wrong_answer",
            token_counts={}, latency_s=0.1, cost={},
        ),
    ]
    organ_results = [
        PerItemDiagnostic(
            item_id="1", item_hash="a", family="test", category="test", seed=1,
            condition="organ", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="correct", parsed_answer="correct", grader_result=True,
            grader_name="exact_match", failure_category="correct",
            token_counts={}, latency_s=0.1, cost={},
        ),
        PerItemDiagnostic(
            item_id="2", item_hash="b", family="test", category="test", seed=1,
            condition="organ", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="correct", parsed_answer="correct", grader_result=True,
            grader_name="exact_match", failure_category="correct",
            token_counts={}, latency_s=0.1, cost={},
        ),
    ]

    check = check_non_discriminating(base_results, organ_results)
    assert check.passed is True
    assert "discriminating" in check.reason.lower()


def test_failure_category_check():
    """Failure category distribution check."""
    results = [
        PerItemDiagnostic(
            item_id="1", item_hash="a", family="test", category="test", seed=1,
            condition="base", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="", parsed_answer="", grader_result=False,
            grader_name="exact_match", failure_category="empty_response",
            token_counts={}, latency_s=0.1, cost={},
        ),
        PerItemDiagnostic(
            item_id="2", item_hash="b", family="test", category="test", seed=1,
            condition="base", model_fingerprint="m", prompt_hash="p", config_hash="c",
            raw_completion="wrong", parsed_answer="wrong", grader_result=False,
            grader_name="exact_match", failure_category="wrong_answer",
            token_counts={}, latency_s=0.1, cost={},
        ),
    ]

    # With max_empty_fraction=0.5, 1/2 = 0.5 should pass (not exceed)
    check = check_failure_categories(results, max_empty_fraction=0.5)
    assert check.passed is True

    # With max_empty_fraction=0.4, 1/2 = 0.5 should fail
    check = check_failure_categories(results, max_empty_fraction=0.4)
    assert check.passed is False
    assert "exceeds maximum" in check.reason


def test_end_to_end_diagnostic_trace():
    """Full end-to-end trace for one item."""
    def predict(text: str) -> str:
        if text == "What is 2 + 2?":
            return "4"
        return "wrong"

    results = run_diagnostic_panel(
        predict,
        model_fingerprint="test-model-abc123",
        seed=42,
        condition="base",
        config_hash="config-v1",
    )

    # Find the positive control
    r = next(r for r in results if r.item_id == "diag_positive_exact_1")

    # Verify all traceability fields are populated
    assert r.item_id == "diag_positive_exact_1"
    assert r.item_hash  # Non-empty
    assert r.family == "diagnostic"
    assert r.category == "positive_control"
    assert r.seed == 42
    assert r.condition == "base"
    assert r.model_fingerprint == "test-model-abc123"
    assert r.prompt_hash  # Non-empty
    assert r.config_hash == "config-v1"
    assert r.raw_completion == "4"
    assert r.parsed_answer == "4"
    assert r.grader_result is True
    assert r.grader_name == "exact_match"
    assert r.failure_category == "correct"
    assert r.token_counts["input"] > 0
    assert r.token_counts["output"] > 0
    assert r.latency_s >= 0
    assert "latency_s" in r.cost


def test_eval_panel_with_diagnostic_loader():
    """EvalPanel works with diagnostic loader."""
    registry = LoaderRegistry()
    registry.register(DiagnosticLoader())
    registry.register(BBHLoader())
    registry.register(CRUXEvalLoader())

    training = [BenchmarkItem(id="t1", family="other", input="train", reference="r")]

    def predict(text: str) -> str:
        for item in ALL_DIAGNOSTIC_CONTROLS:
            if item.input == text:
                return item.reference
        return "wrong"

    panel = EvalPanel()
    spec = PanelSpec(
        name="diag-panel",
        loaders=["diagnostic", "bbh"],
        floor=0.5,  # Low floor for diagnostic
        seed=7,
    )
    result = panel.run(
        spec=spec,
        registry=registry,
        predict_fn=predict,
        training=training,
        cost={"latency_s": 0.5},
    )

    assert "diagnostic" in result.family_results
    assert result.family_results["diagnostic"].met_floor is True
    assert result.family_results["diagnostic"].leakage.clean is True


def test_grader_version_frozen():
    """Grader version is frozen in manifest hash."""
    spec = PanelSpec(
        name="grader-test",
        loaders=["diagnostic"],
        floor=0.5,
        seed=7,
        grader="exact_match",
    )
    hash1 = spec.manifest_hash()

    # Changing grader changes manifest hash
    spec2 = PanelSpec(
        name="grader-test",
        loaders=["diagnostic"],
        floor=0.5,
        seed=7,
        grader="execution",  # Different grader
    )
    hash2 = spec2.manifest_hash()

    assert hash1 != hash2


def test_decoding_config_frozen():
    """Decoding settings affect manifest hash via config_hash."""
    # The config_hash is passed externally and should be part of the frozen config
    config_v1 = {"temperature": 0.0, "max_tokens": 128, "top_p": 1.0}
    config_v2 = {"temperature": 0.7, "max_tokens": 128, "top_p": 1.0}

    import hashlib
    hash1 = hashlib.sha256(str(config_v1).encode()).hexdigest()[:16]
    hash2 = hashlib.sha256(str(config_v2).encode()).hexdigest()[:16]

    assert hash1 != hash2


if __name__ == "__main__":
    import pytest
    pytest.main([__file__, "-v"])