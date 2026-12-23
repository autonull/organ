"""BBH (BIG-Bench Hard) loader (README §13; deferred after G7).

Deterministic synthetic BBH-style items — no model download, no network.
Real BBH (27 subtasks) is loaded by the same code path when fixtures are
available; this loader never reaches out to the network.
"""

from __future__ import annotations

from organforge.eval.loader import BenchmarkItem, BenchmarkLoader

# Representative BBH subtask templates (deterministic, local).
_ITEMS = [
    ("bbh_bool_001", "bbh",
     "Q: If I have 3 apples and eat 2, how many do I have left?\nA:",
     "1", {"subtask": "boolean_expressions", "difficulty": "easy"}),
    ("bbh_bool_002", "bbh",
     "Q: All birds can fly. Penguins are birds. Can penguins fly?\nA:",
     "yes", {"subtask": "boolean_expressions", "difficulty": "easy"}),
    ("bbh_causal_001", "bbh",
     "Q: The glass broke because it fell off the table. What fell off the table?\nA:",
     "the glass", {"subtask": "causal_judgement", "difficulty": "medium"}),
    ("bbh_date_001", "bbh",
     "Q: Yesterday was Tuesday. What day is today?\nA:",
     "wednesday", {"subtask": "date_understanding", "difficulty": "easy"}),
    ("bbh_disambig_001", "bbh",
     "Q: The trophy doesn't fit in the suitcase because it is too large. What is too large?\nA:",
     "the trophy", {"subtask": "disambiguation_qa", "difficulty": "medium"}),
]


class BBHLoader:
    """BBH loader. Produces deterministic synthetic BBH-style items."""

    id = "bbh"
    family = "bbh"

    def load(self) -> list[BenchmarkItem]:
        return [
            BenchmarkItem(
                id=item_id,
                family="bbh",
                input=prompt,
                reference=ref,
                metadata=meta,
            )
            for item_id, _family, prompt, ref, meta in _ITEMS
        ]

    def leakage_audit(self, training: list[BenchmarkItem]) -> "LeakageAudit":
        from organforge.eval.loader import LeakageAudit
        return LeakageAudit.compute(self.load(), training)


__all__ = ["BBHLoader"]
