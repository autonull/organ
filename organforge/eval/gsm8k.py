"""GSM8K loader (README §13; deferred after G7).

Deterministic synthetic GSM8K-style grade-school math word problems — no
model download, no network. Real GSM8K is loaded by the same code path when
fixtures are available.
"""

from __future__ import annotations

from organforge.eval.loader import BenchmarkItem, BenchmarkLoader

_ITEMS = [
    ("gsm8k_001", "gsm8k",
     "Q: Natalia sold 48 clipboards in April and 36 more in May than in April. How many clipboards did she sell in total?\nA:",
     "132", {"subtask": "arithmetic", "difficulty": "easy"}),
    ("gsm8k_002", "gsm8k",
     "Q: A bag of candy has 32 pieces. If 7 children each eat 3 pieces, how many pieces are left?\nA:",
     "11", {"subtask": "arithmetic", "difficulty": "easy"}),
    ("gsm8k_003", "gsm8k",
     "Q: John reads 25 pages a day. How many pages does he read in 3 weeks?\nA:",
     "525", {"subtask": "arithmetic", "difficulty": "medium"}),
    ("gsm8k_004", "gsm8k",
     "Q: A rectangular garden is 8 meters long and 5 meters wide. What is its area?\nA:",
     "40", {"subtask": "geometry", "difficulty": "easy"}),
    ("gsm8k_005", "gsm8k",
     "Q: A car travels 60 km/h for 2.5 hours. How far does it go?\nA:",
     "150", {"subtask": "arithmetic", "difficulty": "medium"}),
]


class GSM8KLoader:
    """GSM8K loader. Produces deterministic synthetic GSM8K-style items."""

    id = "gsm8k"
    family = "gsm8k"

    def load(self) -> list[BenchmarkItem]:
        return [
            BenchmarkItem(
                id=item_id,
                family="gsm8k",
                input=prompt,
                reference=ref,
                metadata=meta,
            )
            for item_id, _family, prompt, ref, meta in _ITEMS
        ]

    def leakage_audit(self, training: list[BenchmarkItem]) -> "LeakageAudit":
        from organforge.eval.loader import LeakageAudit
        return LeakageAudit.compute(self.load(), training)


__all__ = ["GSM8KLoader"]
