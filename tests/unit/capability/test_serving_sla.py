"""TODO10 W3 E4+E5: serving latency helpers and batched pipeline equivalence."""
from __future__ import annotations

from organforge.capability.control_program import new_control_program
from organforge.capability.pipeline import (
    DEFAULT_AUTHORIZED_PIPELINES,
    execute_authorized_pipeline,
    execute_pipelines_batch,
    verify_pipeline_receipt,
)
from tools.run_serving_sla import _latency_stats, _percentile
from tools.t11_data import pipeline_items


def _program():
    return new_control_program(
        program_id="serving-sla-test",
        core_refs=[
            "unit_convert", "py_ast_eval", "json_query",
            "date_arith", "regex_extract",
        ],
        prereg_sha256="0" * 64,
        authorized_pipelines=DEFAULT_AUTHORIZED_PIPELINES,
    )


def test_batch_pipeline_matches_sequential_receipts():
    program = _program()
    items = pipeline_items(2, seed=31, heldout=True)
    requests = [
        {"selector": it["selector"], "prompt": it["prompt"]} for it in items
    ]
    sequential = [
        execute_authorized_pipeline(
            program=program, selector_token=req["selector"], prompt=req["prompt"],
        )
        for req in requests
    ]
    batch = execute_pipelines_batch(program=program, requests=requests)
    assert batch["certified"] is True
    assert batch["n"] == len(sequential) == len(items)
    for seq, bat in zip(sequential, batch["receipts"]):
        assert verify_pipeline_receipt(seq)["verified"] is True
        assert verify_pipeline_receipt(bat)["verified"] is True
        assert bat["certified"] == seq["certified"] is True
        assert bat["answer"] == seq["answer"]
        assert bat["receipt_sha256"] == seq["receipt_sha256"]


def test_latency_percentiles_ordered():
    values = [5.0, 1.0, 3.0, 2.0, 4.0]
    assert _percentile(values, 50) == 3.0
    assert _percentile(values, 95) == 5.0
    stats = _latency_stats([0.001 * i for i in range(1, 101)])
    assert stats["n"] == 100
    assert stats["p50"] <= stats["p95"] <= stats["p99"]
