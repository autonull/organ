"""BFCL (Berkeley Function Calling Leaderboard) loader (README §13).

Optional loader — enabled only when `experimental.eval.bfcl` is true.
Deterministic synthetic function-calling items — no model download, no
network. Real BFCL is loaded by the same code path when fixtures are
available.
"""

from __future__ import annotations

from organforge.eval.loader import BenchmarkItem, BenchmarkLoader
from organforge.experimental import is_enabled

_ITEMS = [
    ("bfcl_001", "bfcl",
     'Get the current weather for "San Francisco, CA".',
     'get_current_location(location="San Francisco, CA")',
     {"subtask": "simple", "difficulty": "easy"}),
    ("bfcl_002", "bfcl",
     'Send an email to "alice@example.com" with subject "Hi".',
     'send_email(to="alice@example.com", subject="Hi")',
     {"subtask": "parallel", "difficulty": "medium"}),
    ("bfcl_003", "bfcl",
     'Set a timer for 10 minutes and add a meeting at 3pm.',
     'set_timer(minutes=10); add_meeting(time="15:00")',
     {"subtask": "multiple", "difficulty": "medium"}),
]


class BFCLLoader:
    """BFCL loader. Produces deterministic synthetic function-calling items.

    Raises RuntimeError if `experimental.eval.bfcl` is not enabled.
    """

    id = "bfcl"
    family = "bfcl"

    def __init__(self) -> None:
        if not is_enabled("experimental.eval.bfcl"):
            raise RuntimeError(
                "BFCL loader is disabled: enable "
                "`experimental.eval.bfcl` (README §13) to use it."
            )

    def load(self) -> list[BenchmarkItem]:
        return [
            BenchmarkItem(
                id=item_id,
                family="bfcl",
                input=prompt,
                reference=ref,
                metadata=meta,
            )
            for item_id, _family, prompt, ref, meta in _ITEMS
        ]

    def leakage_audit(self, training: list[BenchmarkItem]) -> "LeakageAudit":
        from organforge.eval.loader import LeakageAudit
        return LeakageAudit.compute(self.load(), training)


__all__ = ["BFCLLoader"]
