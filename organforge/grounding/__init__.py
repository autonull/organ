"""Grounding modes (README §4.2; TODO M4-2).

`exact_parser` is the deterministic, checkable grounding mode: a deterministic
parser_ref(text) -> CoreInput that must pass the grounding panel N/N (DET).
`sensory_socket` and `host_extract` are deferred (after G7) — shipped behind
the `experimental.grounding.*` flags, disabled by default.
"""

from organforge.grounding.base import (
    Grounding,
    HostExtractGrounding,
    SensorySocketGrounding,
)
from organforge.grounding.exact_parser import (
    ExactParserGrounding,
    GroundingPanelResult,
    run_grounding_panel,
)

__all__ = [
    "ExactParserGrounding",
    "Grounding",
    "GroundingPanelResult",
    "HostExtractGrounding",
    "SensorySocketGrounding",
    "run_grounding_panel",
]
