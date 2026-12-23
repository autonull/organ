"""M4-1 acceptance: Core protocol + CERTIFIED/PROVISIONAL admission.

- identical cores => identical spec_hash; change => hash change => re-admission
- CERTIFIED: oracle != none + exactness N/N + derivation_verifier
- PROVISIONAL: oracle == none OR exactness not N/N OR no verifier
- admit_core_instance attaches CoreAdmissionResult to the core
"""

from __future__ import annotations

from organforge.core.admission import CoreAdmissionResult, admit_core
from organforge.core.core import ConcreteCore, admit_core_instance


def _core(definition: dict | None = None) -> ConcreteCore:
    return ConcreteCore(
        core_id="core-z8",
        domain="state_tracking",
        definition=definition or {"rule": "ledger", "version": 1},
    )


def test_spec_hash_identical_cores_same_hash():
    c1 = _core({"rule": "ledger", "version": 1})
    c2 = _core({"rule": "ledger", "version": 1})
    assert c1.spec_hash == c2.spec_hash
    assert len(c1.spec_hash) == 64


def test_spec_hash_change_reopens_admission():
    c1 = _core({"rule": "ledger", "version": 1})
    c2 = _core({"rule": "ledger", "version": 2})
    assert c1.spec_hash != c2.spec_hash


def test_admit_certified():
    result = admit_core(
        oracle="independent_impl",
        exactness_audit={"n": 128, "passed": 128, "required": "N/N"},
        derivation_verifier="stdlib:checker",
        spec_hash="abc",
    )
    assert result.status == "CERTIFIED"
    assert result.is_certified
    assert not result.is_provisional
    assert result.exactness_ok is True
    assert result.derivation_verifier_ok is True
    assert result.reason is None


def test_admit_provisional_no_oracle():
    result = admit_core(
        oracle="none",
        exactness_audit={"n": 128, "passed": 128, "required": "N/N"},
        derivation_verifier="stdlib:checker",
        spec_hash="abc",
    )
    assert result.status == "PROVISIONAL"
    assert result.is_provisional
    assert "no independent oracle" in result.reason


def test_admit_provisional_exactness_not_nn():
    result = admit_core(
        oracle="independent_impl",
        exactness_audit={"n": 128, "passed": 127, "required": "N/N"},
        derivation_verifier="stdlib:checker",
        spec_hash="abc",
    )
    assert result.status == "PROVISIONAL"
    assert "exactness audit not N/N" in result.reason


def test_admit_provisional_no_verifier():
    result = admit_core(
        oracle="independent_impl",
        exactness_audit={"n": 128, "passed": 128, "required": "N/N"},
        derivation_verifier="",
        spec_hash="abc",
    )
    assert result.status == "PROVISIONAL"
    assert "no standalone derivation verifier" in result.reason


def test_admit_core_instance_attaches_result():
    core = _core()
    result = admit_core_instance(
        core,
        oracle="independent_impl",
        exactness_audit={"n": 128, "passed": 128, "required": "N/N"},
        derivation_verifier="stdlib:checker",
    )
    assert core.is_certified()
    assert core.admission is result
    assert isinstance(core.admission, CoreAdmissionResult)


def test_no_oracle_cannot_be_certified():
    """A no-oracle core cannot reach CENTIFIED (PROVISIONAL only)."""
    result = admit_core(
        oracle="none",
        exactness_audit={"n": 128, "passed": 128, "required": "N/N"},
        derivation_verifier="stdlib:checker",
        spec_hash="abc",
    )
    assert not result.is_certified
