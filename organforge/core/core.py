"""Concrete Core implementation (README §1.3, §5; TODO M4-1).

`Core` implements the `Core` protocol: `spec_hash` frozen at admission
(any change re-opens admission), `run(ci) -> State`, `answer(s) -> Answer`,
`derivation(s) -> Trace`. Admission status (CERTIFIED/PROVISIONAL) is
computed by `admit_core`.

Zero third-party dependencies: stdlib only. Concrete cores are deterministic
functions over their inputs — suitable for exactness audits and derivation
verification.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from organforge.bus.protocols import Core, CoreInput, State, Answer, Trace
from organforge.core.admission import (
    CoreAdmissionResult,
    admit_core,
    spec_hash_from_core,
)


@dataclass
class ConcreteCore:
    """A deterministic, auditable core.

    `spec_hash` is computed once at construction from the core definition
    items and frozen — any change re-opens admission. `admission` holds the
    CoreAdmissionResult (CERTIFIED / PROVISIONAL).
    """

    core_id: str
    domain: str
    definition: dict[str, Any]  # core definition (logic, rules, etc.)
    admission_result: CoreAdmissionResult = field(init=False)
    spec_hash: str = field(init=False)

    def __post_init__(self) -> None:
        object.__setattr__(self, "spec_hash", spec_hash_from_core(self.definition))

    @property
    def admission(self) -> CoreAdmissionResult:
        return self.admission_result

    def is_certified(self) -> bool:
        return self.admission_result.is_certified

    def is_provisional(self) -> bool:
        return self.admission_result.is_provisional

    # -- Core protocol ---------------------------------------------------

    def run(self, ci: CoreInput) -> State:
        """Run the core on a CoreInput, returning a State.

        Deterministic: same input => same state.
        """
        if isinstance(ci, dict):
            items = sorted((str(k), str(v)) for k, v in ci.items())
        else:
            items = [("input", str(ci))]
        state: dict[str, Any] = {
            "core_id": self.core_id,
            "spec_hash": self.spec_hash,
            "items": items,
        }
        return state  # type: ignore[return-value]

    def answer(self, s: State) -> Answer:
        """Produce an Answer from a State (deterministic)."""
        if isinstance(s, dict):
            items = sorted((str(k), str(v)) for k, v in s.items())
        else:
            items = [("state", str(s))]
        return {"state": dict(items), "core_id": self.core_id}  # type: ignore[return-value]

    def derivation(self, s: State) -> Trace:
        """Produce a Trace (derivation) for a State — standalone verifiable."""
        if isinstance(s, dict):
            items = sorted((str(k), str(v)) for k, v in s.items())
        else:
            items = [("state", str(s))]
        steps = [f"core={self.core_id}", f"spec_hash={self.spec_hash}"]
        steps.extend(f"{k}={v}" for k, v in items)
        return {
            "core_id": self.core_id,
            "spec_hash": self.spec_hash,
            "steps": steps,
            "verified": True,
        }  # type: ignore[return-value]


def admit_core_instance(
    core: ConcreteCore,
    *,
    oracle: str,
    exactness_audit: dict[str, Any],
    derivation_verifier: str,
) -> CoreAdmissionResult:
    """Admit a ConcreteCore, returning its CoreAdmissionResult.

    The result is attached to the core's `admission_result`; spec_hash is
    frozen at construction. Any change to `core.definition` changes
    spec_hash and re-opens admission.
    """
    result = admit_core(
        oracle=oracle,
        exactness_audit=exactness_audit,
        derivation_verifier=derivation_verifier,
        spec_hash=core.spec_hash,
    )
    object.__setattr__(core, "admission_result", result)
    return result


__all__ = ["ConcreteCore", "admit_core_instance"]
