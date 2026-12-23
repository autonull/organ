"""CRUXEval-O / CRUXEval-I loader (README §13; deferred after G7).

Deterministic synthetic CRUXEval-style items — code input/output prediction
(O) and code reasoning (I). No model download, no network. Grading is
execution-based via the OrganForge sandbox.
"""

from __future__ import annotations

from organforge.eval.loader import BenchmarkItem, BenchmarkLoader

_ITEMS = [
    (
        "crux_eval_o_001", "crux_eval_o",
        "Predict the output of:\n```\nprint(2 + 3 * 4)\n```\n",
        "14",
        {"subtask": "output_prediction", "difficulty": "easy"},
    ),
    (
        "crux_eval_o_002", "crux_eval_o",
        "Predict the output of:\n```\nx = 5\nwhile x > 0:\n    print(x)\n    x -= 1\n```\n",
        "5\n4\n3\n2\n1",
        {"subtask": "output_prediction", "difficulty": "medium"},
    ),
    (
        "crux_eval_i_001", "crux_eval_i",
        "What does this function return for input 6?\n```\ndef f(n):\n    return n // 2\n```\n",
        "3",
        {"subtask": "code_reasoning", "difficulty": "easy"},
    ),
    (
        "crux_eval_i_002", "crux_eval_i",
        "What is the time complexity of the following?\n```\ndef g(n):\n    for i in range(n):\n        pass\n```\n",
        "O(n)",
        {"subtask": "code_reasoning", "difficulty": "medium"},
    ),
]


class CRUXEvalLoader:
    """CRUXEval loader. Produces deterministic synthetic CRUXEval items."""

    id = "crux_eval"
    family = "crux_eval"

    def load(self) -> list[BenchmarkItem]:
        return [
            BenchmarkItem(
                id=item_id,
                family=_family,
                input=prompt,
                reference=ref,
                metadata=meta,
            )
            for item_id, _family, prompt, ref, meta in _ITEMS
        ]

    def leakage_audit(self, training: list[BenchmarkItem]) -> "LeakageAudit":
        from organforge.eval.loader import LeakageAudit
        return LeakageAudit.compute(self.load(), training)


__all__ = ["CRUXEvalLoader"]
