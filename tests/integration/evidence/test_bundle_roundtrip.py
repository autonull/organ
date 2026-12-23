"""B2 integration: bundle export → verify round-trip.

Tests the full export → verify cycle with real workspace data.
"""

from __future__ import annotations

import json
import tempfile
from pathlib import Path

import pytest

from organforge.evidence.bundle import export_bundle, verify_bundle
from tests.unit.evidence.test_bundle_format import _make_test_workspace


def test_bundle_export_verify_roundtrip():
    """Full round-trip: export bundle, verify it passes."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        report = verify_bundle(out_path)
        assert report["overall"] == "verified"

        # Verify all sections pass
        for section_name, section in report["sections"].items():
            assert section["status"] in ("verified", "replayed", "skipped_with_reason"), (
                f"Section {section_name} failed: {section}"
            )

        workspace.close()


def test_bundle_export_verify_with_redaction():
    """Round-trip with prompt redaction - chain fails but archive/receipts pass."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle_redacted.zip"
        export_bundle(tmpdir, out_path, redact_prompts=True)

        report = verify_bundle(out_path)
        # Redaction modifies event payloads, breaking the hash chain
        # But archive integrity and receipts should still verify
        assert report["sections"]["archive"]["status"] == "verified"
        assert report["sections"]["receipts"]["status"] == "verified"
        assert report["sections"]["chain"]["status"] == "failed"
        assert report["overall"] == "failed"

        workspace.close()


def test_bundle_verify_detects_post_export_tampering():
    """Any tampering after export is detected on verify."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        # Verify original passes
        report = verify_bundle(out_path)
        assert report["overall"] == "verified"

        # Tamper and verify fails
        import zipfile
        import json

        with tempfile.TemporaryDirectory() as tamper_dir:
            tamper_dir = Path(tamper_dir)
            with zipfile.ZipFile(out_path, "r") as zf:
                zf.extractall(tamper_dir)

            # Tamper with receipt
            receipts_path = tamper_dir / "receipts.ndjson"
            lines = receipts_path.read_text().strip().split("\n")
            first = json.loads(lines[0])
            first["sha256"] = "0" * 64
            lines[0] = json.dumps(first)
            receipts_path.write_text("\n".join(lines) + "\n")

            tampered_path = Path(outdir) / "bundle_tampered.zip"
            with zipfile.ZipFile(tampered_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for fname in sorted(tamper_dir.iterdir()):
                    zf.write(fname, fname.name)

        report = verify_bundle(tampered_path)
        assert report["overall"] == "failed"

        workspace.close()


def test_bundle_deterministic_export_verify():
    """Two exports of same data produce verifiable bundles."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out1 = Path(outdir) / "bundle1.zip"
        out2 = Path(outdir) / "bundle2.zip"

        export_bundle(tmpdir, out1)
        export_bundle(tmpdir, out2)

        # Both should verify
        report1 = verify_bundle(out1)
        report2 = verify_bundle(out2)

        assert report1["overall"] == "verified"
        assert report2["overall"] == "verified"

        # Manifests should be identical (deterministic timestamp from git)
        import zipfile
        with zipfile.ZipFile(out1, "r") as z1, zipfile.ZipFile(out2, "r") as z2:
            manifest1 = json.loads(z1.read("manifest.json"))
            manifest2 = json.loads(z2.read("manifest.json"))
            assert manifest1 == manifest2

        workspace.close()


def test_bundle_verify_per_section_reporting():
    """Verify produces per-section report with details."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        report = verify_bundle(out_path)

        # Check all expected sections exist
        expected_sections = {
            "archive", "manifest", "chain", "receipts",
            "replays", "model_replay", "invariants"
        }
        assert set(report["sections"].keys()) == expected_sections

        # Each section has status and details
        for section_name, section in report["sections"].items():
            assert "status" in section
            assert section["status"] in ("verified", "replayed", "skipped_with_reason", "failed")

        workspace.close()


def test_bundle_verify_no_model_replay_skipped():
    """Model replay section shows skipped_with_reason when no model provided."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        report = verify_bundle(out_path)  # No model_path provided

        assert report["sections"]["model_replay"]["status"] == "skipped_with_reason"
        assert "reason" in report["sections"]["model_replay"]

        workspace.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])