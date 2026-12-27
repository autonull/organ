"""TODO10 W1 C1+C2/R1: ops cores, safety checks, paraphrase stability."""
from __future__ import annotations

import json
from pathlib import Path

import pytest

from organforge.grounding import dual_core
from organforge.grounding.cpr import CORE_SPECS, certify_core, core_spec_digest
from organforge.grounding.exact_ops_cores import solve as solve_ops
from tools.t11_data import (
    PARAPHRASE_HELDOUT_TEMPLATES, apply_paraphrase, ops_items,
)

ROOT = Path(__file__).resolve().parents[3]
RECEIPTS = ROOT / "artifacts" / "todo9" / "t9_12_standalone_receipts" / "receipts"


def test_ops_cores_registered_with_unique_selectors():
    assert {"sql_query", "cidr_arith"} <= set(CORE_SPECS)
    assert CORE_SPECS["sql_query"]["selector"] == "K"
    assert CORE_SPECS["cidr_arith"]["selector"] == "L"
    selectors = [spec["selector"] for spec in CORE_SPECS.values()]
    assert len(selectors) == len(set(selectors))
    assert len(core_spec_digest("sql_query")) == 64
    assert len(core_spec_digest("cidr_arith")) == 64


@pytest.mark.parametrize("core", ["sql_query", "cidr_arith"])
def test_ops_generated_items_certify_and_dual_agrees(core):
    for item in [it for it in ops_items(8, seed=123) if it["core"] == core]:
        cert = certify_core(core, item["prompt"], item["derivation"],
                            item["gold_answer"])
        assert cert["certified"] is True
        dual = dual_core.dual_check(
            core, item["prompt"], derivation=item["derivation"],
            gold_answer=item["gold_answer"], primary_answer=cert["answer"],
        )
        assert dual["agreed"] is True
        mutated = item["derivation"].replace("answer:", "answer:999999", 1)
        assert certify_core(core, item["prompt"], mutated,
                            item["gold_answer"])["certified"] is False


@pytest.mark.parametrize("query", [
    "DELETE FROM t",
    "UPDATE t SET a=1",
    "DROP TABLE t",
    "ATTACH DATABASE ':memory:' AS x",
    "SELECT 1; DROP TABLE t",
    "PRAGMA table_info(t)",
])
def test_sql_query_blocks_writes_and_multi_statement(query):
    prompt = f"sql_query table=t\nrows: [{{\"a\": 1}}]\nquery: {query}"
    result = solve_ops("sql_query", prompt)
    assert result["solved"] is False


def test_paraphrase_wrappers_preserve_certification_for_all_cores():
    samples: dict[str, dict] = {}
    for path in sorted(RECEIPTS.glob("*.json")):
        receipt = json.loads(path.read_text(encoding="utf-8"))
        samples.setdefault(receipt["core_id"], {
            "prompt": receipt["prompt"], "derivation": receipt["derivation"],
            "expected": receipt["expected"],
        })
    for item in ops_items(2, seed=7):
        samples.setdefault(item["core"], {
            "prompt": item["prompt"], "derivation": item["derivation"],
            "expected": item["gold_answer"],
        })
    from organforge.grounding.exact_calendar_core import solve as solve_calendar

    calendar_prompt = "calendar_arith op=month_shift date=2026-01-31 months=1"
    calendar_res = solve_calendar(calendar_prompt)
    samples.setdefault("calendar_arith", {
        "prompt": calendar_prompt,
        "derivation": calendar_res["derivation"],
        "expected": calendar_res["answer"],
    })
    for core in CORE_SPECS:
        sample = samples[core]
        for template in PARAPHRASE_HELDOUT_TEMPLATES:
            prompt = apply_paraphrase(sample["prompt"], core, template)
            cert = certify_core(core, prompt, sample["derivation"],
                                sample["expected"])
            assert cert["certified"] is True, (core, template["id"], cert)
