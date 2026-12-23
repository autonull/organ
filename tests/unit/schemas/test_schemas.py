"""M0-2 acceptance: round-trip (de)serialization, invalid docs rejected,
deterministic receipt.sha256 over canonical JSON."""

from __future__ import annotations

import organforge.bus.schemas as S


def _skill_spec_dict() -> dict:
    return {
        "id": "z8_ledger",
        "domain": "state_tracking",
        "core_impl": "module:z8_ledger.Core",
        "grounding": {
            "mode": "exact_parser",
            "parser_ref": "z8_ledger.parser_ref",
            "grounding_panel": {"N": 128, "heldout_wild": True},
            "floor": 0.90,
        },
        "curriculum": {"levels": [2, 4, 6, 8], "generator": "ref", "n_per_level": 64},
        "data_source": {
            "kind": "synthetic_generator",
            "ref": "ref://z8_ledger",
            "leakage_audit": {
                "against": "bbh",
                "item_overlap": 0,
                "name_overlap": 0,
            },
            "provenance": "derivationId:seed-7",
        },
        "target": {"host": "qwen2.5-1.5b", "bus_layer": 18, "position": "last_prefill"},
        "gates": {
            "primary_gate": "capability_lift",
            "effect_floor": 0.20,
            "shams": 2,
            "nulls": ["shuffled", "haar"],
            "N": 96,
            "seeds": [7],
            "correction": "holm",
        },
    }


def test_replay_payload_round_trip():
    payload = S.ReplayPayload(
        organ_id="org-1",
        version="1",
        host_fingerprint="abc",
        router_decision="slot-0",
        state_hash="state",
        alpha=0.5,
        seed=7,
        path_id="p1",
        output_ids_hash="out",
    )
    assert S.ReplayPayload.from_dict(payload.to_dict()) == payload


def test_skill_spec_round_trip():
    spec = S.SkillSpec.from_dict(_skill_spec_dict())
    assert spec.id == "z8_ledger"
    assert spec.grounding.mode == "exact_parser"
    assert spec.grounding.floor == 0.90
    assert spec.data_source.leakage_audit["item_overlap"] == 0
    assert S.SkillSpec.from_dict(spec.to_dict()) == spec


def test_core_admission_certified():
    adm = S.CoreAdmission(
        oracle="independent_impl",
        exactness_audit={"N": 128, "required": "N/N"},
        derivation_verifier="stdlib:checker",
        status="CERTIFIED",
    )
    assert adm.is_certified()
    prov = S.CoreAdmission.from_dict(adm.to_dict())
    assert prov.is_certified()
    assert not S.CoreAdmission(
        oracle="none", exactness_audit={"N": 0, "required": "N/N"},
        derivation_verifier="none", status="PROVISIONAL",
    ).is_certified()


def test_receipt_seal_deterministic():
    receipt = S.Receipt(
        manifest_hash="mh",
        verdict="PASS",
        holm_adjusted_p=0.01,
        i0_report={"ok": True},
        void=False,
        metrics={"recall": 0.92},
        cost={"vram_mb": 2048},
    )
    sealed = receipt.seal()
    assert sealed.sha256
    assert sealed.sha256 == receipt.seal().sha256  # deterministic


def test_receipt_tamper_changes_hash():
    sealed = S.Receipt(
        manifest_hash="mh", verdict="HOLD", holm_adjusted_p=None,
        i0_report={}, void=True, metrics={}, cost={},
    ).seal()
    tampered = S.Receipt.from_dict(sealed.to_dict())
    tampered = S.Receipt(
        manifest_hash=tampered.manifest_hash, verdict=tampered.verdict,
        holm_adjusted_p=tampered.holm_adjusted_p, i0_report=tampered.i0_report,
        void=tampered.void, metrics={"recall": 9.99}, cost=tampered.cost,
    )
    assert tampered.seal().sha256 != sealed.sha256


def test_invalid_receipt_rejected():
    bad = dict(
        manifest_hash="mh", verdict="NOT-A-VERDICT", i0_report={},
        void=False, metrics={}, cost={},
    )
    try:
        S.validate_receipt(S.Receipt.from_dict(bad))
    except ValueError:
        pass
    else:
        raise AssertionError("invalid verdict should be rejected by validate_receipt")

    S.validate_receipt(
        S.Receipt(manifest_hash="mh", verdict="FAIL", holm_adjusted_p=None,
                  i0_report={}, void=True, metrics={}, cost={}),
    )


def test_budget_round_trip():
    budget = S.Budget(dimension="vram_mb", limit=8192.0, consumed=2048.0)
    assert S.Budget.from_dict(budget.to_dict()) == budget


def test_canonical_json_deterministic():
    a = S.canonical({"b": 2, "a": 1})
    b = S.canonical({"a": 1, "b": 2})
    assert a == b == '{"a":1,"b":2}'
