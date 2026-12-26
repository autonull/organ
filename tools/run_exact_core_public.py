#!/usr/bin/env python3
"""TODO9 T9-1: exact-core ceiling + derivation certificate coverage on official splits.

CPU-only, offline cached datasets:
- BBH `boolean_expressions` official test (250) via dual-evaluator exact core.
- GSM8K full test (1,319) via safe AST `<<expr=result>>` derivation verifier
  on the official gold worked solution.

No host inference here; this establishes the certified exact-core ceiling and
coverage used by the T9-1 hybrid arm.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")

from datasets import load_dataset

from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import Receipt, store_receipt, verify_receipts_table
from organforge.grounding.exact_core_solver import (
    solve_boolean_expression,
    verify_gsm8k_derivation,
)


def _sha(obj: Any) -> str:
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def _bbh() -> dict[str, Any]:
    ds = load_dataset("lukaemon/bbh", "boolean_expressions", split="test")
    n = len(ds)
    solved = 0
    correct = 0
    failures = []
    for i, row in enumerate(ds):
        text = str(row["input"])
        target = str(row["target"]).strip()
        res = solve_boolean_expression(text)
        if res["solved"]:
            solved += 1
            correct += int(res["answer"] == target)
        else:
            failures.append({"index": i, "reason": res["reason"]})
    return {
        "dataset": "lukaemon/bbh:boolean_expressions:test",
        "n": n,
        "certified_coverage": solved / max(1, n),
        "certified_accuracy": correct / max(1, n),
        "failures": len(failures),
        "failure_reasons": failures[:5],
        "verifier": "dual AST + shunting-yard",
    }


def _gsm8k() -> dict[str, Any]:
    ds = load_dataset("openai/gsm8k", "main", split="test")
    n = len(ds)
    certified = 0
    correct = 0
    failures = []
    for i, row in enumerate(ds):
        raw = str(row["answer"])
        rationale, _, final = raw.rpartition("####")
        final = final.strip().replace(",", "")
        cert = verify_gsm8k_derivation(rationale, final)
        if cert["certified"]:
            certified += 1
            correct += int(cert["answer"] == final)
        else:
            failures.append({"index": i, "reason": cert["reason"]})
    return {
        "dataset": "openai/gsm8k:main:test",
        "n": n,
        "certified_coverage": certified / max(1, n),
        "certified_accuracy": correct / max(1, n),
        "failures": len(failures),
        "failure_reasons": failures[:5],
        "verifier": "safe AST <<expr=result>> replay",
    }


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="artifacts/todo9/t9_1_exact_core_public")
    a = p.parse_args()
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    report = {
        "format": "organforge-t9-1-exact-core-public-v1",
        "bbh_boolean": _bbh(),
        "gsm8k_full_test": _gsm8k(),
    }
    report["verdict"] = "PASS" if (
        report["bbh_boolean"]["certified_accuracy"] >= 0.95
        and report["gsm8k_full_test"]["certified_accuracy"] >= 0.95
    ) else "HOLD"
    db = out / "run.db"
    with EventLog.open(str(db)) as log:
        seq = log.append("exact_core_public", report)
        receipt = Receipt(
            manifest_hash=_sha(report),
            verdict=report["verdict"],
            holm_adjusted_p=None,
            i0_report={},
            void=False,
            metrics={
                "bbh_accuracy": report["bbh_boolean"]["certified_accuracy"],
                "gsm8k_accuracy": report["gsm8k_full_test"]["certified_accuracy"],
            },
            cost={},
        ).seal()
        store_receipt(log._conn, f"exact_core_public-{seq}", receipt)
        verify_receipts_table(log._conn)
    verify_bundle = __import__(
        "organforge.evidence.verify", fromlist=["verify_bundle"]
    ).verify_bundle
    verify_bundle(str(db))
    report["receipt_sha256"] = receipt.sha256
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(report, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
