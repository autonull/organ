"""HumanEval loader (README §13; deferred after G7).

Deterministic synthetic HumanEval-style items — a code prompt, a reference
implementation, and test cases. No model download, no network. Grading is
execution-based (pass@1) via the OrganForge sandbox.
"""

from __future__ import annotations

from organforge.eval.loader import BenchmarkItem, BenchmarkLoader

_ITEMS = [
    (
        "humaneval_001", "human_eval",
        "def add(a, b):\n    \"\"\"Return the sum of a and b.\"\"\"\n",
        "def add(a, b):\n    return a + b\n",
        [{"input": "add(1, 2)", "expected": "3"},
         {"input": "add(-1, 1)", "expected": "0"}],
        {"subtask": "arithmetic", "difficulty": "easy"},
    ),
    (
        "humaneval_002", "human_eval",
        "def is_even(n):\n    \"\"\"Return True if n is even.\"\"\"\n",
        "def is_even(n):\n    return n % 2 == 0\n",
        [{"input": "is_even(4)", "expected": "True"},
         {"input": "is_even(7)", "expected": "False"}],
        {"subtask": "logic", "difficulty": "easy"},
    ),
    (
        "humaneval_003", "human_eval",
        "def factorial(n):\n    \"\"\"Return n factorial.\"\"\"\n",
        "def factorial(n):\n    if n <= 1:\n        return 1\n    return n * factorial(n - 1)\n",
        [{"input": "factorial(0)", "expected": "1"},
         {"input": "factorial(5)", "expected": "120"}],
        {"subtask": "recursion", "difficulty": "medium"},
    ),
]


class HumanEvalLoader:
    """HumanEval loader. Produces deterministic synthetic code items."""

    id = "human_eval"
    family = "human_eval"

    def load(self) -> list[BenchmarkItem]:
        items = []
        for item_id, _family, prompt, reference, test_cases, meta in _ITEMS:
            items.append(
                BenchmarkItem(
                    id=item_id,
                    family="human_eval",
                    input=prompt,
                    reference=reference,
                    metadata={**meta, "test_cases": test_cases},
                )
            )
        return items

    def leakage_audit(self, training: list[BenchmarkItem]) -> "LeakageAudit":
        from organforge.eval.loader import LeakageAudit
        return LeakageAudit.compute(self.load(), training)


__all__ = ["HumanEvalLoader"]
