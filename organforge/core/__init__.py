"""Core layer (README §1.3, §5).

Concrete Core, admission (CERTIFIED/PROVISIONAL), and the standalone
derivation verifier. Vendored reference code under core/reference/ is
cross-check only and is never imported at runtime.
"""

from organforge.core.admission import CoreAdmissionResult, admit_core, spec_hash_from_core
from organforge.core.core import ConcreteCore, admit_core_instance

__all__ = [
    "ConcreteCore",
    "CoreAdmissionResult",
    "admit_core",
    "admit_core_instance",
    "spec_hash_from_core",
]
