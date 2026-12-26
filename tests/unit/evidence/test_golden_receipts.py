"""TODO10 W0-T7: frozen golden receipt corpus regression tests."""
from __future__ import annotations

import json
import time
from pathlib import Path

import pytest

from organforge.evidence.receipts import ReceiptError
from organforge.evidence.verify import verify_standalone_receipt

ROOT = Path(__file__).resolve().parents[3]
CORPUS_ROOT = ROOT / "artifacts" / "todo9" / "t9_14_golden_receipts"


def _manifest() -> dict:
    return json.loads((CORPUS_ROOT / "corpus_manifest.json").read_text(encoding="utf-8"))


def test_golden_corpus_represents_all_cores_and_chains():
    manifest = _manifest()
    report = json.loads((CORPUS_ROOT / "report.json").read_text(encoding="utf-8"))
    assert manifest["format"] == "organforge-golden-receipt-corpus-v1"
    assert len(manifest["cores"]) == 10
    assert len(manifest["chains"]) == 3
    assert manifest["n_valid"] == 50
    assert manifest["n_mutated"] >= 100
    assert report["verdict"] == "PASS"
    assert report["valid_verified"] == manifest["n_valid"]
    assert report["mutated_rejected"] == manifest["n_mutated"]


def test_golden_corpus_verifies_valid_and_rejects_mutated():
    manifest = _manifest()
    started = time.perf_counter()
    for entry in manifest["entries"]:
        path = CORPUS_ROOT / entry["path"]
        assert path.exists(), entry["path"]
        if entry["valid"]:
            result = verify_standalone_receipt(path)
            assert result["verified"] is True, entry["path"]
        else:
            with pytest.raises(ReceiptError):
                verify_standalone_receipt(path)
    assert time.perf_counter() - started < 10.0
