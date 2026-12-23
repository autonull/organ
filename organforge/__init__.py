"""OrganForge — Cognition Workbench.

Auditable, reversible skill growth on frozen host models.
See README.md (Final Development Specification v1.0) and TODO1.md (implementation plan).
"""

from organforge import experimental  # noqa: F401  gated research flag registry
from organforge import promotion  # noqa: F401  promotion protocols for experimental flags

__version__ = "0.1.0"

__all__ = ["__version__", "experimental", "promotion"]
