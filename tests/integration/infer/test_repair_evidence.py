"""P1-5 integration test: pre-registered repair evidence run #1 (frozen smoke slice).

Runs tools/run_repair_evidence.py on the frozen manifest and verifies:
- script runs and emits a report
- HOLD when no real GGUF configured (honest HOLD, not a fake pass)
- receipt sealed in the artifact DB
- report structure: stats, primary_p, primary_effect, effect_floor, verdict
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile

import pytest


def _run_evidence(manifest: str, out: str) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "tools/run_repair_evidence.py",
         "--manifest", manifest, "--out", out],
        capture_output=True, text=True,
    )


def test_evidence_run_holds_without_gguf():
    """No ORGANFORGE_GGUF_PATH → honest HOLD, never a fake pass."""
    manifest = "tests/fixtures/p15_manifest.json"
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as fh:
        out = fh.name
    try:
        env = dict(os.environ)
        env.pop("ORGANFORGE_GGUF_PATH", None)
        r = _run_evidence(manifest, out)
        # Script may exit 1 (HOLD) — that's the expected honest outcome.
        assert r.returncode in (0, 1)
        report = json.loads(r.stdout)
        assert report["verdict"] == "HOLD"
        assert report["hold_reasons"]
        assert "no real GGUF" in report["hold_reasons"][0]
        assert report["gguf_configured"] is False
        assert "stats" in report
        assert "primary_p" in report
        assert "primary_effect" in report
        assert "effect_floor" in report
        # Receipt sealed: artifact DB exists and is non-empty.
        assert os.path.getsize(out) > 0
    finally:
        os.unlink(out)


def test_evidence_report_structure():
    manifest = "tests/fixtures/p15_manifest.json"
    with tempfile.NamedTemporaryFile(suffix=".db", delete=False) as fh:
        out = fh.name
    try:
        env = dict(os.environ)
        env.pop("ORGANFORGE_GGUF_PATH", None)
        r = _run_evidence(manifest, out)
        report = json.loads(r.stdout)
        # Structure per P1-5 acceptance.
        for key in ("manifest_id", "manifest_hash", "slice_size", "seeds",
                    "strategy", "max_repair_iterations", "stats",
                    "primary_p", "primary_effect", "primary_met",
                    "effect_floor", "verdict", "hold_reasons",
                    "leakage_detected", "gguf_configured", "per_answer",
                    "sealed_at"):
            assert key in report, f"missing key {key}"
        assert report["verdict"] in ("PASS", "HOLD")
        assert isinstance(report["per_answer"], list)
        assert len(report["per_answer"]) > 0
        # per_answer items carry raw vs repair correctness + cost.
        item = report["per_answer"][0]
        for key in ("item_id", "seed", "raw_correct", "repair_correct",
                    "raw_latency_s", "repair_latency_s"):
            assert key in item, f"missing item key {key}"
    finally:
        os.unlink(out)


def test_manifest_is_frozen():
    """The manifest is a committed, pre-registered document."""
    manifest = json.load(open("tests/fixtures/p15_manifest.json"))
    assert manifest["manifest_id"] == "p15-repair-evidence-v1"
    assert len(manifest["slice"]["items"]) == 8
    assert manifest["seeds"] == [7, 42]
    assert manifest["stats"]["effect_floor"] == 0.20
    assert manifest["leakage_audit"]["programmatic"] is True
