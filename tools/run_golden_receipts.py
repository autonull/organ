#!/usr/bin/env python3
"""TODO10 W0-T7 — Golden receipt corpus (CPU-only, offline).

Freezes valid and mutated single-step and pipeline receipts from the sealed
N4/N5 evidence, then verifies every valid receipt and rejects every mutation
through the same offline verifier used by `organforge verify <receipt.json>`.
"""
from __future__ import annotations

import argparse
import copy
import json
import shutil
import subprocess
import sys
import time
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from organforge.evidence.receipts import ReceiptError
from organforge.evidence.verify import verify_standalone_receipt
from organforge.grounding.cpr import CORE_SPECS, sha256_canonical
from tools.t10_common import ROOT, seal_bundle

SINGLE_SOURCE = ROOT / "artifacts/todo9/t9_12_standalone_receipts/receipts"
PIPELINE_SOURCE = ROOT / "artifacts/todo9/t9_13_certified_pipelines/receipts"
EXPECTED_CHAINS = ["convert_then_eval", "json_then_convert", "extract_then_date"]


def _run(cmd: list[str]) -> int:
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True)
    return proc.returncode


def _rehash_single(receipt: dict[str, Any]) -> None:
    payload = {k: v for k, v in receipt.items()
               if k not in ("receipt_sha256", "payload_sha256")}
    receipt["receipt_sha256"] = sha256_canonical(payload)


def _rehash_pipeline(receipt: dict[str, Any]) -> None:
    payload = {k: v for k, v in receipt.items() if k != "receipt_sha256"}
    receipt["receipt_sha256"] = sha256_canonical(payload)


def _write_receipt(path: Path, receipt: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(receipt, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def _single_mutations(base: dict[str, Any], other: dict[str, Any]) -> dict[str, dict[str, Any]]:
    variants: dict[str, dict[str, Any]] = {}

    def add(name: str, mutate, *, rehash: bool = False) -> None:
        bad = copy.deepcopy(base)
        mutate(bad)
        if rehash:
            _rehash_single(bad)
        variants[name] = bad

    add("prompt_swap", lambda d: d.update({"prompt": other["prompt"]}))
    add("derivation_swap", lambda d: d.update({"derivation": other["derivation"]}))
    add("answer_change", lambda d: d.update({"expected": "999999"}))
    add("derivation_hash", lambda d: d.update({"derivation_sha256": "0" * 64}))
    add("host_fingerprint", lambda d: d.update({"host_fingerprint": "tampered-host"}))
    add("core_spec_hash", lambda d: d.update({"core_spec_sha256": "1" * 64}))
    add("answer_change_rehashed", lambda d: d.update({"expected": "999999"}),
        rehash=True)
    add("derivation_swap_rehashed", lambda d: d.update({"derivation": other["derivation"]}),
        rehash=True)
    return variants


def _pipeline_mutations(base: dict[str, Any]) -> dict[str, dict[str, Any]]:
    variants: dict[str, dict[str, Any]] = {}

    def add(name: str, mutate, *, rehash: bool = False) -> None:
        bad = copy.deepcopy(base)
        mutate(bad)
        if rehash:
            _rehash_pipeline(bad)
        variants[name] = bad

    add("step_answer_change", lambda d: d["steps"][0].update({"answer": "999999"}))
    add("step_derivation_swap", lambda d: d["steps"][-1].update(
        {"derivation": "s0=0;answer:0"}))
    add("step_core_spec_hash", lambda d: d["steps"][0].update(
        {"core_spec_sha256": "0" * 64}))
    add("program_digest", lambda d: d.update({"program_digest": "1" * 64}))
    add("receipt_sha256", lambda d: d.update({"receipt_sha256": "2" * 64}))
    add("step_derivation_swap_rehashed",
        lambda d: d["steps"][-1].update({"derivation": "s0=0;answer:0"}),
        rehash=True)
    return variants


def _verified(path: Path) -> tuple[bool, str]:
    try:
        verify_standalone_receipt(path)
        return True, ""
    except (ReceiptError, ValueError, KeyError, OSError) as exc:
        return False, str(exc)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default="artifacts/todo9/t9_14_golden_receipts")
    a = p.parse_args(argv)
    out = Path(a.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    corpus = out / "corpus"
    if corpus.exists():
        shutil.rmtree(corpus)
    corpus.mkdir(parents=True, exist_ok=True)

    single_files = sorted(SINGLE_SOURCE.glob("*.json"))
    pipeline_files = sorted(PIPELINE_SOURCE.glob("*.json"))
    if not single_files or not pipeline_files:
        raise RuntimeError("sealed N4/N5 receipts are required to build the corpus")

    singles = [json.loads(path.read_text(encoding="utf-8")) for path in single_files]
    pipelines = [json.loads(path.read_text(encoding="utf-8")) for path in pipeline_files]
    required_cores = sorted({receipt["core_id"] for receipt in singles})

    entries: list[dict[str, Any]] = []
    mutation_types_single: set[str] = set()
    mutation_types_pipeline: set[str] = set()

    # Freeze every N4 valid single-step receipt (2 per core, all 10 cores).
    for src_path, receipt in zip(single_files, singles):
        rel = Path("corpus") / "valid" / src_path.name
        _write_receipt(out / rel, receipt)
        entries.append({
            "path": str(rel), "kind": "single", "core": receipt["core_id"],
            "valid": True, "mutation": None,
        })

    # Freeze every N5 valid pipeline receipt (10 per chain type, all 3 chains).
    chain_receipts: dict[str, list[dict[str, Any]]] = {}
    for src_path, receipt in zip(pipeline_files, pipelines):
        rel = Path("corpus") / "valid" / src_path.name
        _write_receipt(out / rel, receipt)
        chain = src_path.stem.split("_", 2)[2]
        chain_receipts.setdefault(chain, []).append(receipt)
        entries.append({
            "path": str(rel), "kind": "pipeline", "chain": chain,
            "valid": True, "mutation": None,
        })

    # Mutate every frozen single receipt; cover all six N4 tamper types plus
    # two semantic tamper variants whose outer receipt hash is recomputed.
    for index, receipt in enumerate(singles):
        other = singles[(index + 1) % len(singles)]
        source_name = single_files[index].stem
        for mutation, bad in _single_mutations(receipt, other).items():
            mutation_types_single.add(mutation)
            rel = Path("corpus") / "mutated" / f"{source_name}__{mutation}.json"
            _write_receipt(out / rel, bad)
            entries.append({
                "path": str(rel), "kind": "single", "core": receipt["core_id"],
                "valid": False, "mutation": mutation,
            })

    # Mutate the first receipt of every chain type across all five N5 tamper
    # types plus one rehashed semantic variant.
    for chain in EXPECTED_CHAINS:
        if chain not in chain_receipts:
            raise RuntimeError(f"missing sealed chain type: {chain}")
        base = chain_receipts[chain][0]
        for mutation, bad in _pipeline_mutations(base).items():
            mutation_types_pipeline.add(mutation)
            rel = Path("corpus") / "mutated" / f"{chain}__{mutation}.json"
            _write_receipt(out / rel, bad)
            entries.append({
                "path": str(rel), "kind": "pipeline", "chain": chain,
                "valid": False, "mutation": mutation,
            })

    manifest = {
        "format": "organforge-golden-receipt-corpus-v1",
        "cores": required_cores,
        "chains": EXPECTED_CHAINS,
        "mutation_types_single": sorted(mutation_types_single),
        "mutation_types_pipeline": sorted(mutation_types_pipeline),
        "n_valid": sum(1 for e in entries if e["valid"]),
        "n_mutated": sum(1 for e in entries if not e["valid"]),
        "entries": entries,
    }
    (out / "corpus_manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    started = time.perf_counter()
    valid_ok = 0
    mutated_rejected = 0
    failures: list[dict[str, Any]] = []
    for entry in entries:
        path = out / entry["path"]
        ok, detail = _verified(path)
        if entry["valid"]:
            if ok:
                valid_ok += 1
            else:
                failures.append({"path": entry["path"], "expected": "valid",
                                 "detail": detail})
        else:
            if not ok:
                mutated_rejected += 1
            else:
                failures.append({"path": entry["path"], "expected": "rejected",
                                 "detail": "mutation accepted"})
    verify_seconds = time.perf_counter() - started

    # CLI spot check: one valid and one mutated receipt through `organforge verify`.
    valid_entry = next(e for e in entries if e["valid"])
    mutated_entry = next(e for e in entries if not e["valid"])
    cli_valid_ok = _run(["organforge", "verify", str(out / valid_entry["path"])]) == 0
    cli_mutated_rejected = _run(
        ["organforge", "verify", str(out / mutated_entry["path"])]
    ) != 0
    wall_time_s = time.perf_counter() - started

    represented_cores = sorted({e["core"] for e in entries
                                if e["kind"] == "single" and e["valid"]})
    represented_chains = sorted({e["chain"] for e in entries
                                 if e["kind"] == "pipeline" and e["valid"]})
    invariants = {
        "all_valid_verified": valid_ok == manifest["n_valid"],
        "all_mutated_rejected": mutated_rejected == manifest["n_mutated"],
        "all_10_cores_represented": (
            len(required_cores) == 10 and represented_cores == required_cores
        ),
        "all_3_chains_represented": represented_chains == sorted(EXPECTED_CHAINS),
        "cli_verify_ok": cli_valid_ok,
        "cli_mutation_rejected": cli_mutated_rejected,
        "runs_under_10s_cpu": wall_time_s < 10.0,
        "no_failures": not failures,
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t10-golden-receipts-v1",
        "verdict": verdict,
        "n_valid": manifest["n_valid"],
        "n_mutated": manifest["n_mutated"],
        "valid_verified": valid_ok,
        "mutated_rejected": mutated_rejected,
        "cores": represented_cores,
        "chains": represented_chains,
        "mutation_types_single": manifest["mutation_types_single"],
        "mutation_types_pipeline": manifest["mutation_types_pipeline"],
        "verify_seconds": round(verify_seconds, 6),
        "wall_time_s": round(wall_time_s, 6),
        "failures": failures[:20],
        "invariants": invariants,
    }
    sealed = seal_bundle(out / "run.db", "golden_receipts", report, verdict, {
        "n_valid": manifest["n_valid"],
        "n_mutated": manifest["n_mutated"],
        "valid_verified": valid_ok,
        "mutated_rejected": mutated_rejected,
    })
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "verdict": verdict, "n_valid": manifest["n_valid"],
        "n_mutated": manifest["n_mutated"], "valid_verified": valid_ok,
        "mutated_rejected": mutated_rejected, "wall_time_s": report["wall_time_s"],
        "invariants": invariants,
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
