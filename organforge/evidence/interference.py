"""Interference panel — mount gate (README §6.2; TODO M5-2).

Mounting organ K+1 on a frozen panel requires:

- **Own-task recall ≥ 0.90** (STAT, effect floor)
- **False-fire = 0 exactly** on (a) every existing organ's task prompts,
  (b) neutral chat (N ≥ 100)
- **Route-steal = 0**: existing organs' recall must not drop > ε (target 0)
- **Neutral KL ≤ ε** (target exact 0) on certified paths

Failure ⇒ `organ.rejected`, no mount. This makes a growing organ library
safe without simultaneous composition.

Pure stdlib, deterministic given fixtures — no model, no network.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class InterferenceSpec:
    """Pre-registered interference panel thresholds."""

    own_task_recall_floor: float = 0.90
    false_fire_max: int = 0            # exactly 0
    route_steal_max_drop: float = 0.0  # existing recall drop ≤ ε (target 0)
    neutral_kl_max: float = 0.0        # target exact 0
    neutral_chat_n: int = 100


@dataclass
class PanelResult:
    """Outcome of the interference panel for a candidate organ."""

    accepted: bool
    own_task_recall: float
    false_fire_count: int
    route_steal_max_drop: float
    neutral_kl: float
    reasons: list[str] = field(default_factory=list)

    @property
    def rejected(self) -> bool:
        return not self.accepted


class InterferencePanel:
    """Runs the interference panel (mount gate) for a candidate organ."""

    def __init__(self, spec: InterferenceSpec | None = None) -> None:
        self.spec = spec or InterferenceSpec()

    def run(
        self,
        *,
        own_task_recall: float,
        false_fire_on_existing: int,
        false_fire_on_neutral: int,
        neutral_chat_n: int,
        existing_recall_before: dict[str, float],
        existing_recall_after: dict[str, float],
        neutral_kl: float,
    ) -> PanelResult:
        """Evaluate whether a candidate organ may be mounted.

        All inputs are measured numbers — the panel is deterministic and
        reproducible. Returns PanelResult with accept/reject decision.
        """
        spec = self.spec
        reasons: list[str] = []

        # 1. Own-task recall ≥ 0.90 (STAT).
        own_ok = own_task_recall >= spec.own_task_recall_floor
        if not own_ok:
            reasons.append(
                f"own-task recall {own_task_recall:.3f} < floor "
                f"{spec.own_task_recall_floor}"
            )

        # 2. False-fire = 0 exactly on existing organ task prompts AND
        # neutral chat (N ≥ 100).
        total_false_fire = false_fire_on_existing + false_fire_on_neutral
        neutral_n_ok = neutral_chat_n >= spec.neutral_chat_n
        false_fire_ok = total_false_fire <= spec.false_fire_max and neutral_n_ok
        if not false_fire_ok:
            reasons.append(
                f"false-fire {total_false_fire} > max {spec.false_fire_max} "
                f"(existing={false_fire_on_existing}, neutral={false_fire_on_neutral}, "
                f"neutral_n={neutral_chat_n} ≥ {spec.neutral_chat_n} required)"
            )

        # 3. Route-steal = 0: existing recall drop ≤ ε (target 0).
        route_steal_drops: dict[str, float] = {}
        for name, before in existing_recall_before.items():
            after = existing_recall_after.get(name, before)
            drop = before - after
            route_steal_drops[name] = drop
            if drop > spec.route_steal_max_drop + 1e-9:
                reasons.append(
                    f"route-steal on {name}: recall drop {drop:.4f} > ε "
                    f"{spec.route_steal_max_drop}"
                )
        max_route_steal = max(route_steal_drops.values()) if route_steal_drops else 0.0
        route_steal_ok = max_route_steal <= spec.route_steal_max_drop + 1e-9

        # 4. Neutral KL ≤ ε (target exact 0).
        neutral_kl_ok = neutral_kl <= spec.neutral_kl_max + 1e-9
        if not neutral_kl_ok:
            reasons.append(
                f"neutral KL {neutral_kl:.6f} > ε {spec.neutral_kl_max}"
            )

        accepted = own_ok and false_fire_ok and route_steal_ok and neutral_kl_ok

        return PanelResult(
            accepted=accepted,
            own_task_recall=own_task_recall,
            false_fire_count=total_false_fire,
            route_steal_max_drop=max_route_steal,
            neutral_kl=neutral_kl,
            reasons=reasons,
        )


__all__ = ["InterferencePanel", "InterferenceSpec", "PanelResult"]
