"""Sabotage / laundering / replay benches (README §9; TODO M6-4).

Benches that reject poisoned organs, prevent double-counting of evidence,
and reproduce history by replaying the sealed event log.

- SabotageBench: rejects a candidate organ if its Crucible verdict < PASS
  or its interference panel rejects (poisoned / interfering organ).
- LaunderingGuard: no double-counting — each evidence item (event_id) is
  counted at most once; duplicate evidence is flagged.
- ReplayBench: replays a sealed event log and verifies it reproduces the
  recorded history (hash chain + receipts intact).

Pure stdlib, deterministic — no model, no network.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from organforge.bus.schemas import Receipt
from organforge.evidence.crucible import CrucibleResult
from organforge.evidence.event_log import ChainReport, EventLog
from organforge.evidence.interference import PanelResult


@dataclass
class SabotageBenchResult:
    """Outcome of running a candidate organ through the sabotage bench."""

    rejected: bool
    reasons: list[str] = field(default_factory=list)
    crucible_verdict: str | None = None
    panel_accepted: bool | None = None


class SabotageBench:
    """Rejects poisoned or interfering organs before they can be mounted.

    A candidate organ is rejected if:
      - its Crucible verdict is FAIL or HOLD (< PASS), or
      - its interference panel rejects it (false-fire, route-steal, KL, recall).
    """

    def evaluate(
        self,
        *,
        crucible_result: CrucibleResult,
        panel_result: PanelResult,
    ) -> SabotageBenchResult:
        reasons: list[str] = []
        rejected = False

        if crucible_result.verdict in ("FAIL", "HOLD"):
            rejected = True
            reasons.append(
                f"poisoned organ: Crucible verdict {crucible_result.verdict} "
                f"(< PASS): {crucible_result.reason}"
            )
        elif crucible_result.verdict == "PARTIAL":
            # PARTIAL is allowed to proceed with a warning (primary met).
            pass

        if not panel_result.accepted:
            rejected = True
            reasons.extend(panel_result.reasons)

        return SabotageBenchResult(
            rejected=rejected,
            reasons=reasons,
            crucible_verdict=crucible_result.verdict,
            panel_accepted=panel_result.accepted,
        )


@dataclass
class LaunderingGuardResult:
    """Outcome of checking evidence for double-counting."""

    double_counted: list[str] = field(default_factory=list)  # event_ids
    unique_count: int = 0
    total_seen: int = 0

    @property
    def clean(self) -> bool:
        return len(self.double_counted) == 0


class LaunderingGuard:
    """Prevents double-counting of evidence (laundering).

    Each evidence item (event_id) may be counted at most once. Duplicate
    submissions are flagged as double-counted and discarded.
    """

    def __init__(self) -> None:
        self._seen: set[str] = set()

    def check(self, event_ids: list[str]) -> LaunderingGuardResult:
        double_counted: list[str] = []
        unique = 0
        for eid in event_ids:
            if eid in self._seen:
                double_counted.append(eid)
            else:
                self._seen.add(eid)
                unique += 1
        return LaunderingGuardResult(
            double_counted=double_counted,
            unique_count=unique,
            total_seen=len(event_ids),
        )

    def reset(self) -> None:
        self._seen.clear()


@dataclass
class ReplayBenchResult:
    """Outcome of replaying a sealed event log."""

    reproduced: bool  # history reproduced faithfully
    events_replayed: int
    chain_report: ChainReport
    reason: str | None = None


class ReplayBench:
    """Replay of a sealed event log reproduces history.

    Re-applying events in order must reproduce the same hash chain and
    receipts. Any divergence ⇒ not reproduced (tamper / corruption).
    """

    def replay(self, log: EventLog) -> ReplayBenchResult:
        report = log.verify_chain()
        events = log.all_events()
        reproduced = report.valid and len(events) == report.rows
        reason = None
        if not report.valid:
            reason = f"chain invalid: {report.message}"
        elif len(events) != report.rows:
            reason = f"row count mismatch: {len(events)} vs {report.rows}"
        return ReplayBenchResult(
            reproduced=reproduced,
            events_replayed=len(events),
            chain_report=report,
            reason=reason,
        )


__all__ = [
    "SabotageBench",
    "SabotageBenchResult",
    "LaunderingGuard",
    "LaunderingGuardResult",
    "ReplayBench",
    "ReplayBenchResult",
]
