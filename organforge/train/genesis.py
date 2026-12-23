"""Genesis from-scratch training (README §7.6, §20; TODO deferred after G7).

Genesis is **research/educational only** — architecture search
(d/L/heads, spectral packing, matched-`d√L` controls) for study. It is **not**
a route to competitive capability on modest hardware and ships behind the
`experimental.genesis` flag (default `False`).

The UI banner states this explicitly so users never mistake Genesis for a
production capability path.

Pure stdlib. No model, no network, no GPU required to import or to render
the banner.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from organforge.experimental import is_enabled

# Research/educational banner shown in the Genesis workspace (README §7.6).
GENESIS_BANNER = (
    "Genesis — research/educational only. From-scratch architecture search "
    "(d/L/heads, spectral packing, matched-d√L controls) is for study and is "
    "NOT a route to competitive capability on modest hardware. "
    "Experimental: enable `experimental.genesis` to use."
)


def genesis_banner() -> str:
    """Return the research/educational Genesis banner (README §7.6)."""
    return GENESIS_BANNER


def genesis_available() -> bool:
    """True iff the `experimental.genesis` flag is enabled."""
    return is_enabled("experimental.genesis")


@dataclass
class GenesisConfig:
    """From-scratch architecture search configuration (study only).

    Fields are exposed hyperparameters for architectural investigation, not
    a recipe for a competitive model.
    """

    d: int = 256            # model dimension
    L: int = 6              # number of layers
    heads: int = 8          # attention heads
    spectral_packing: bool = False   # spectral packing experiment
    matched_d_sqrt_l: bool = False   # matched d√L control
    vocab_size: int = 1000
    max_seq_len: int = 128


@dataclass
class GenesisResult:
    """Outcome of a Genesis study run."""

    config: GenesisConfig
    steps: int
    loss: float | None
    note: str = "research/educational; not a capability route"


def genesis_train(config: GenesisConfig, steps: int = 0) -> GenesisResult:
    """Placeholder for a from-scratch Genesis training run.

    Raises unless `experimental.genesis` is enabled. The scaffold is
    intentionally non-functional: Genesis is research/educational and is not
    a capability route.
    """
    if not is_enabled("experimental.genesis"):
        raise RuntimeError(
            "Genesis is disabled: it is research/educational only and not a "
            "capability route. Enable `experimental.genesis` to use."
        )
    if steps < 0:
        raise ValueError("steps must be non-negative")
    return GenesisResult(
        config=config,
        steps=steps,
        loss=None,
        note="research/educational placeholder; no capability claim",
    )


__all__ = [
    "GENESIS_BANNER",
    "genesis_banner",
    "genesis_available",
    "GenesisConfig",
    "GenesisResult",
    "genesis_train",
]
