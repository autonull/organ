"""τ-bench (tau-bench) loader (README §13).

Optional loader — enabled only when `experimental.eval.tau_bench` is true.
Deterministic synthetic agentic task items (conversation + task spec) — no
model download, no network. Real τ-bench is loaded by the same code path
when fixtures are available.
"""

from __future__ import annotations

from organforge.eval.loader import BenchmarkItem, BenchmarkLoader
from organforge.experimental import is_enabled

_ITEMS = [
    ("tau_bench_001", "tau_bench",
     "Task: Change the seat on reservation ABC123 to window. Available seats: 12A (window), 14B (aisle).\nConversation: user wants a window seat.\n",
     'change_seat(reservation="ABC123", seat="12A")',
     {"domain": "airline", "difficulty": "easy"}),
    ("tau_bench_002", "tau_bench",
     "Task: Cancel order ORD-99 and refund. Order ORD-99 is eligible for full refund.\nConversation: user requests cancellation.\n",
     'cancel_order(order_id="ORD-99", refund="full")',
     {"domain": "retail", "difficulty": "medium"}),
    ("tau_bench_003", "tau_bench",
     "Task: Book a table for 2 at 7pm on Friday. Slots: Fri 7pm, Fri 8pm.\nConversation: user wants Friday 7pm.\n",
     'book_table(party_size=2, time="19:00", day="Friday")',
     {"domain": "restaurant", "difficulty": "easy"}),
]


class TauBenchLoader:
    """τ-bench loader. Produces deterministic synthetic agentic task items.

    Raises RuntimeError if `experimental.eval.tau_bench` is not enabled.
    """

    id = "tau_bench"
    family = "tau_bench"

    def __init__(self) -> None:
        if not is_enabled("experimental.eval.tau_bench"):
            raise RuntimeError(
                "τ-bench loader is disabled: enable "
                "`experimental.eval.tau_bench` (README §13) to use it."
            )

    def load(self) -> list[BenchmarkItem]:
        return [
            BenchmarkItem(
                id=item_id,
                family="tau_bench",
                input=prompt,
                reference=ref,
                metadata=meta,
            )
            for item_id, _family, prompt, ref, meta in _ITEMS
        ]

    def leakage_audit(self, training: list[BenchmarkItem]) -> "LeakageAudit":
        from organforge.eval.loader import LeakageAudit
        return LeakageAudit.compute(self.load(), training)


__all__ = ["TauBenchLoader"]
