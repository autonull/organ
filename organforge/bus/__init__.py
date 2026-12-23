"""Bus contract layer (README §1.3, §3).

Manifests, receipts, schemas, protocols, socket, router, gate and conformance
runners.
"""

from organforge.bus.capabilities import CapabilitySet, CAPABILITY_MATRIX
from organforge.bus.composition import (  # noqa: F401
    CompositionGate,
    CompositionReport,
    InterferenceMeasure,
    SCompSpec,
)
from organforge.bus.conformance import (  # noqa: F401
    AdapterRegistry,
    ConformanceError,
    ConformanceResult,
    ConformanceRunner,
)
from organforge.bus.gate import Law18Gate, cosine_similarity
from organforge.bus.protocols import ModelAdapter, Core
from organforge.bus.router import Router
from organforge.bus.socket import Organ, Socket

__all__ = [
    "CapabilitySet",
    "CAPABILITY_MATRIX",
    "CompositionGate",
    "CompositionReport",
    "InterferenceMeasure",
    "SCompSpec",
    "AdapterRegistry",
    "ConformanceError",
    "ConformanceResult",
    "ConformanceRunner",
    "Law18Gate",
    "cosine_similarity",
    "ModelAdapter",
    "Core",
    "Router",
    "Organ",
    "Socket",
]
