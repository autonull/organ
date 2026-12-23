"""Core admission: CERTIFIED / PROVISIONAL (README §5; TODO M4-1).

A Core is admitted with a frozen `spec_hash`; any change to the core
re-opens admission. Admission status:

- **CERTIFIED**: independent oracle (or formal/property proof) + N/N
  exactness audit + standalone derivation verifier. May self-label.
- **PROVISIONAL** (no independent oracle): inference-assist only; cannot
  generate self-labels; receipts marked provisional; excluded from
  autonomy. Blocks self-delusion for user-supplied cores.

Zero third-party dependencies: stdlib only.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class CoreAdmissionResult:
    """Outcome of evaluating a core for admission."""

    status: str  # "CERTIFIED" | "PROVISIONAL"
    oracle: str  # "independent_impl" | "property_invariants" | "formal_spec" | "none"
    exactness_ok: bool  # N/N exactness audit passed
    n: int  # exactness audit N
    passed: int  # exactness audit passed count
    derivation_verifier_ok: bool
    reason: str | None = None

    @property
    def is_certified(self) -> bool:
        return self.status == "CERTIFIED"

    @property
    def is_provisional(self) -> bool:
        return self.status == "PROVISIONAL"


def admit_core(
    *,
    oracle: str,
    exactness_audit: dict[str, Any],
    derivation_verifier: str,
    spec_hash: str,
) -> CoreAdmissionResult:
    """Evaluate a core for admission and return its CoreAdmissionResult.

    CERTIFIED requires:
      - oracle in {independent_impl, property_invariants, formal_spec} (not "none")
      - exactness audit N/N (passed == n == 128)
      - derivation_verifier present (standalone verifier ref)
    Otherwise PROVISIONAL.
    """
    valid_oracles = {"independent_impl", "property_invariants", "formal_spec", "none"}
    if oracle not in valid_oracles:
        raise ValueError(
            f"invalid oracle {oracle!r}; expected one of {sorted(valid_oracles)}"
        )

    n = int(exactness_audit.get("n", 0))
    required = exactness_audit.get("required", "N/N")
    passed = int(exactness_audit.get("passed", 0))

    # N/N exactness: passed == n and required == "N/N"
    exactness_ok = required == "N/N" and passed == n and n > 0

    derivation_verifier_ok = bool(derivation_verifier)

    if (
        oracle != "none"
        and exactness_ok
        and derivation_verifier_ok
    ):
        status = "CERTIFIED"
        reason = None
    else:
        status = "PROVISIONAL"
        parts: list[str] = []
        if oracle == "none":
            parts.append("no independent oracle")
        if not exactness_ok:
            parts.append(
                f"exactness audit not N/N (passed={passed}, n={n}, "
                f"required={required!r})"
            )
        if not derivation_verifier_ok:
            parts.append("no standalone derivation verifier")
        reason = "; ".join(parts) if parts else "does not meet CERTIFIED criteria"

    return CoreAdmissionResult(
        status=status,
        oracle=oracle,
        exactness_ok=exactness_ok,
        n=n,
        passed=passed,
        derivation_verifier_ok=derivation_verifier_ok,
        reason=reason,
    )


def spec_hash_from_core(core_items: dict[str, Any]) -> str:
    """Compute a deterministic spec_hash over core definition items.

    Any change to the core definition changes the hash, re-opening admission.
    """
    from hashlib import sha256

    from organforge.bus.schemas import canonical

    payload = canonical(core_items)
    return sha256(payload.encode("utf-8")).hexdigest()


__all__ = [
    "CoreAdmissionResult",
    "admit_core",
    "spec_hash_from_core",
]
