"""Multi-host unanimity policy for certified program serving (TODO10 W2 T1).

The controller selects; exact cores certify. With multiple frozen hosts, an
answer is eligible for certification only when every reporting host selects
the same exact core. A disagreement or unanimous abstention maps to
QUIET_HOST and certifies nothing.
"""

from __future__ import annotations

from typing import Any

from organforge.grounding.cpr import ABSTAIN_CORE, CORE_SPECS


def select_unanimous_core(
    program: Any,
    host_tokens: dict[str, str],
    *,
    min_hosts: int = 2,
) -> dict[str, Any]:
    """Return the unanimous core decision or an abstention with reason."""
    votes = {str(h): str(t) for h, t in host_tokens.items()}
    if len(votes) < min_hosts:
        return {
            "agreed": False,
            "core_id": ABSTAIN_CORE,
            "selector": None,
            "reason": "insufficient_hosts",
            "min_hosts": min_hosts,
            "votes": votes,
        }
    unique = sorted(set(votes.values()))
    if len(unique) != 1:
        return {
            "agreed": False,
            "core_id": ABSTAIN_CORE,
            "selector": None,
            "reason": "host_disagreement",
            "min_hosts": min_hosts,
            "votes": votes,
            "distinct_selectors": unique,
        }
    token = unique[0]
    selector_map = getattr(program, "selector_tokens", None)
    if selector_map:
        core_id = str(selector_map.get(token, ""))
    else:
        core_id = next(
            (c for c, s in CORE_SPECS.items() if s["selector"] == token),
            ABSTAIN_CORE,
        )
    if core_id == ABSTAIN_CORE or core_id not in CORE_SPECS:
        return {
            "agreed": True,
            "core_id": ABSTAIN_CORE,
            "selector": token,
            "reason": "unanimous_abstain",
            "min_hosts": min_hosts,
            "votes": votes,
        }
    return {
        "agreed": True,
        "core_id": core_id,
        "selector": token,
        "reason": "unanimous_core",
        "min_hosts": min_hosts,
        "votes": votes,
    }


__all__ = ["select_unanimous_core"]
