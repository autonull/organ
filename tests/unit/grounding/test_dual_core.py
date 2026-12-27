"""TODO10 W0-T6: dual independent exact-core paths and forced abstention."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from organforge.grounding import dual_core
from organforge.grounding.cpr import CORE_SPECS, certify_core

ROOT = Path(__file__).resolve().parents[3]
RECEIPTS = ROOT / "artifacts" / "todo9" / "t9_12_standalone_receipts" / "receipts"


def _receipt_for(core: str) -> dict:
    for path in sorted(RECEIPTS.glob("*.json")):
        receipt = json.loads(path.read_text(encoding="utf-8"))
        if receipt.get("core_id") == core:
            return receipt
    if core == "calendar_arith":
        from organforge.grounding.exact_calendar_core import solve

        prompt = "calendar_arith op=month_shift date=2026-01-31 months=1"
        res = solve(prompt)
        return {
            "prompt": prompt, "derivation": res["derivation"],
            "expected": res["answer"],
        }
    from tools.t11_data import ops_items

    for item in ops_items(1, 0):
        if item["core"] == core:
            return {
                "prompt": item["prompt"], "derivation": item["derivation"],
                "expected": item["gold_answer"],
            }
    raise AssertionError(f"no frozen receipt for core {core}")


@pytest.mark.parametrize("core", sorted(CORE_SPECS))
def test_dual_core_agrees_and_forced_disagreement_abstains(core):
    receipt = _receipt_for(core)
    prompt = receipt["prompt"]
    derivation = receipt["derivation"]
    expected = receipt["expected"]
    cert = certify_core(core, prompt, derivation, expected)
    assert cert["certified"] is True
    dual = dual_core.dual_check(
        core, prompt, derivation=derivation, gold_answer=expected,
        primary_answer=cert["answer"],
    )
    assert dual["agreed"] is True
    dual_core.force_disagreement(core)
    try:
        abstained = certify_core(core, prompt, derivation, expected)
    finally:
        dual_core.clear_forced_disagreement()
    assert abstained["certified"] is False
    assert abstained["reason"] == "dual_core_disagreement"
