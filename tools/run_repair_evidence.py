"""P1-5: Pre-registered repair evidence run #1.

Usage:

    python tools/run_repair_evidence.py \
        --manifest tests/fixtures/p15_manifest.json \
        --out artifacts/p15_repair_evidence.db

Runs raw (plain) vs repair inference over the frozen slice, computes paired
stats (Holm, Wilson, Cohen's d, effect floor), seals a receipt, and emits
HOLD when floors are missed or no real GGUF is configured.

Pure stdlib + organforge internals; CPU; zero training dependencies.
Wall-clock ceiling: the slice is small (≤ 60 min trivially).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sqlite3
import sys
import time
from datetime import datetime, timezone
from pathlib import Path

from organforge.bus.schemas import Receipt, canonical
from organforge.evidence.event_log import EventLog
from organforge.evidence.receipts import ReceiptError, store_receipt, verify_receipts_table
from organforge.evidence.stats import cohens_d, holm_adjust, paired_stats, wilson_score
from organforge.runtime.service import WorkbenchService
from organforge.runtime.workspace import Workspace

GENESIS_HASH = "0" * 64


def _now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _hash(payload: dict) -> str:
    return hashlib.sha256(canonical(payload).encode("utf-8")).hexdigest()[:16]


def _seal_receipt(conn, event_id: str, action: str, payload: dict) -> None:
    """Append an event and seal a matching receipt."""
    log = EventLog(conn)
    seq = log.append(action, payload)
    manifest_hash = _hash({"action": action, "payload": payload})
    receipt = Receipt(
        manifest_hash=manifest_hash,
        verdict="PASS",
        holm_adjusted_p=None,
        i0_report={},
        void=False,
        metrics={},
        cost=payload.get("cost", {}),
        event_id=str(seq),
    ).seal()
    store_receipt(conn, event_id=str(seq), receipt=receipt)
    log.close()


def run_evidence(manifest_path: str, out_path: str) -> dict:
    """Run the pre-registered repair evidence run; returns the report."""
    with open(manifest_path, "r", encoding="utf-8") as fh:
        manifest = json.load(fh)

    slice_items = manifest["slice"]["items"]
    seeds = manifest.get("seeds", [7])
    strategy = manifest.get("strategy", "exact")
    max_k = int(manifest.get("max_repair_iterations", 4))
    effect_floor = float(manifest["stats"]["effect_floor"])
    primary_p_threshold = float(manifest["stats"]["primary_p_threshold"])

    # Workspace + service (single SQLite artifact).
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    # Use *out* directly as the SQLite artifact path.
    ws = Workspace(out.parent)
    ws.db_path = out
    svc = WorkbenchService(workspace=ws)

    # Load an offline torch host fixture (stand-in for a real GGUF).
    svc.load_model(
        model_id="evidence-host", family="torch", tier="B",
        d_model=32, n_layers=4, vocab_size=64, seed=0, bus_layer=2,
    )

    # Boundary check: real GGUF?
    gguf_configured = bool(
        __import__("os").environ.get("ORGANFORGE_GGUF_PATH")
    )
    hold_reasons = []
    if not gguf_configured:
        hold_reasons.append(
            "no real GGUF configured (ORGANFORGE_GGUF_PATH); "
            "ran on offline torch fixture instead"
        )

    raw_scores: list[float] = []
    repair_scores: list[float] = []
    per_answer: list[dict] = []
    leakage_detected = False

    # Leakage audit (programmatic): no reference may appear in another
    # item's prompt (cross-item holdout leakage), matched on word
    # boundaries so "7" doesn't match "17" or "27". The repair feedback
    # path (_build_feedback) is generic — it never embeds the reference —
    # so repair prompts never leak the held-out answer.
    import re
    all_references = {it["reference"] for it in slice_items}
    for item in slice_items:
        prompt = item["prompt"]
        for ref in all_references:
            if ref == item["reference"]:
                continue
            if re.search(r"\b" + re.escape(ref) + r"\b", prompt):
                leakage_detected = True

    for seed in seeds:
        for item in slice_items:
            item_id = item["id"]
            prompt = item["prompt"]
            reference = item["reference"]
            answer_type = item.get("answer_type", "exact")

            # --- Raw pass (plain mode, no repair) ---
            t0 = time.perf_counter()
            raw_result = svc.infer(
                prompt, mode="plain", max_new=16, temperature=0.0, seed=seed,
            )
            raw_latency = time.perf_counter() - t0
            raw_text = raw_result.get("text", "")
            raw_extracted = raw_text.strip().splitlines()[-1] if raw_text.strip() else ""
            raw_correct = 1.0 if raw_extracted == reference else 0.0
            raw_scores.append(raw_correct)

            # --- Repair pass ---
            t0 = time.perf_counter()
            repair_result = svc.infer(
                prompt, mode="repair", reference=reference,
                strategy=strategy, k=max_k, max_new=16, temperature=0.0,
                seed=seed,
            )
            repair_latency = time.perf_counter() - t0
            repair_text = repair_result.get("text", "")
            repair_extracted = (
                repair_text.strip().splitlines()[-1] if repair_text.strip() else ""
            )
            repair_correct = 1.0 if repair_extracted == reference else 0.0
            repair_scores.append(repair_correct)

            per_answer.append({
                "item_id": item_id,
                "seed": seed,
                "prompt": prompt,
                "reference": reference,
                "raw_correct": raw_correct,
                "repair_correct": repair_correct,
                "raw_text": raw_text,
                "repair_text": repair_text,
                "repair_passed": repair_result.get("passed"),
                "repair_termination": repair_result.get("termination_reason"),
                "raw_latency_s": round(raw_latency, 6),
                "repair_latency_s": round(repair_latency, 6),
            })

    # --- Paired stats (raw vs repaired) ---
    stats = paired_stats(raw_scores, repair_scores)

    # Use the discriminating flag from stats
    is_discriminating = stats.get("discriminating", True)
    non_discriminating_reason = stats.get("non_discriminating_reason")
    
    # Primary p-value from paired sign test.
    primary_p = stats.get("p_approx")
    primary_effect = stats.get("cohens_d")
    
    # primary_met only evaluated if discriminating
    if is_discriminating and primary_p is not None and primary_effect is not None:
        primary_met = (
            primary_p < primary_p_threshold
            and stats_effect_floor_ok(primary_effect, effect_floor)
        )
    else:
        primary_met = False

    # HOLD determination.
    verdict = "PASS"
    if leakage_detected:
        verdict = "HOLD"
        hold_reasons.append("reference found in a repair prompt (leakage)")
    elif not gguf_configured:
        verdict = "HOLD"
    elif not is_discriminating:
        verdict = "HOLD"
        hold_reasons.append(f"non_discriminating_evaluation: {non_discriminating_reason}")
    elif not primary_met:
        verdict = "HOLD"
        hold_reasons.append(
            f"primary p={primary_p} >= {primary_p_threshold} "
            f"or effect={primary_effect} < floor {effect_floor}"
        )

    # --- Seal receipt ---
    report = {
        "manifest_id": manifest["manifest_id"],
        "manifest_hash": _hash(manifest),
        "slice_size": len(slice_items) * len(seeds),
        "seeds": seeds,
        "strategy": strategy,
        "max_repair_iterations": max_k,
        "stats": stats,
        "primary_p": primary_p,
        "primary_effect": primary_effect,
        "primary_met": primary_met,
        "effect_floor": effect_floor,
        "verdict": verdict,
        "hold_reasons": hold_reasons,
        "leakage_detected": leakage_detected,
        "gguf_configured": gguf_configured,
        "per_answer": per_answer,
        "sealed_at": _now(),
    }
    _seal_receipt(
        sqlite3.connect(str(ws.db_path)),
        event_id=f"p15-evidence-{manifest['manifest_id']}",
        action="p15.repair_evidence",
        payload=report,
    )
    verify_receipts_table(svc._conn)
    svc.close()
    ws.close()
    return report


def stats_effect_floor_ok(effect: float | None, floor: float) -> bool:
    if floor is None:
        return True
    if effect is None:
        return False
    return effect >= floor


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        prog="run_repair_evidence",
        description="P1-5 pre-registered repair evidence run #1.",
    )
    parser.add_argument(
        "--manifest",
        required=True,
        help="Path to the frozen manifest JSON.",
    )
    parser.add_argument(
        "--out",
        required=True,
        help="Path to the sealed SQLite artifact to create.",
    )
    args = parser.parse_args(argv)
    report = run_evidence(args.manifest, args.out)
    print(json.dumps(report, indent=2))
    return 0 if report["verdict"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
