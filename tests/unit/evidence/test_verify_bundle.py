"""B2 acceptance: offline verify-bundle in pure stdlib.

- clean bundle exits 0 with per-section report
- tamper in manifest/event/receipt/artifact fails
- no non-stdlib imports
- outputs verified | replayed | skipped_with_reason | failed per section
"""

from __future__ import annotations

import json
import shutil
import tempfile
import zipfile
from pathlib import Path

import pytest

from organforge.evidence.bundle import BundleVerifier, verify_bundle
from tests.unit.evidence.test_bundle_format import _make_test_workspace
from organforge.evidence.bundle import export_bundle


def test_verify_bundle_clean_exits_zero():
    """Clean bundle verification exits with overall verified."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        report = verify_bundle(out_path)
        assert report["overall"] == "verified"
        assert report["sections"]["archive"]["status"] == "verified"
        assert report["sections"]["chain"]["status"] == "verified"
        assert report["sections"]["receipts"]["status"] == "verified"

        workspace.close()


def test_verify_bundle_tampered_manifest_fails():
    """Tampered manifest.json causes verification to fail."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        # Tamper manifest
        with tempfile.TemporaryDirectory() as tamper_dir:
            tamper_dir = Path(tamper_dir)
            with zipfile.ZipFile(out_path, "r") as zf:
                zf.extractall(tamper_dir)

            manifest_path = tamper_dir / "manifest.json"
            manifest = json.loads(manifest_path.read_text())
            manifest["tables"]["events"] = 999
            manifest_path.write_text(json.dumps(manifest, sort_keys=True))

            tampered_path = Path(outdir) / "bundle_tampered.zip"
            with zipfile.ZipFile(tampered_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for fname in sorted(tamper_dir.iterdir()):
                    zf.write(fname, fname.name)

        report = verify_bundle(tampered_path)
        assert report["overall"] == "failed"
        assert report["sections"]["archive"]["status"] == "failed"

        workspace.close()


def test_verify_bundle_tampered_event_chain_fails():
    """Tampered event log chain causes verification to fail."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        # Tamper event hash
        with tempfile.TemporaryDirectory() as tamper_dir:
            tamper_dir = Path(tamper_dir)
            with zipfile.ZipFile(out_path, "r") as zf:
                zf.extractall(tamper_dir)

            events_path = tamper_dir / "events.ndjson"
            lines = events_path.read_text().strip().split("\n")
            first = json.loads(lines[0])
            first["hash"] = "0" * 64
            lines[0] = json.dumps(first)
            events_path.write_text("\n".join(lines) + "\n")

            tampered_path = Path(outdir) / "bundle_tampered.zip"
            with zipfile.ZipFile(tampered_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for fname in sorted(tamper_dir.iterdir()):
                    zf.write(fname, fname.name)

        report = verify_bundle(tampered_path)
        assert report["overall"] == "failed"
        assert report["sections"]["archive"]["status"] == "failed"
        assert report["sections"]["chain"]["status"] == "failed"

        workspace.close()


def test_verify_bundle_tampered_receipt_fails():
    """Tampered receipt causes verification to fail."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        # Tamper receipt sha256
        with tempfile.TemporaryDirectory() as tamper_dir:
            tamper_dir = Path(tamper_dir)
            with zipfile.ZipFile(out_path, "r") as zf:
                zf.extractall(tamper_dir)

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
        assert report["sections"]["archive"]["status"] == "failed"
        assert report["sections"]["receipts"]["status"] == "failed"

        workspace.close()


def test_verify_bundle_tampered_artifact_fails():
    """Tampered artifact (skills/organs/models) causes verification to fail."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        # Tamper skills.ndjson
        with tempfile.TemporaryDirectory() as tamper_dir:
            tamper_dir = Path(tamper_dir)
            with zipfile.ZipFile(out_path, "r") as zf:
                zf.extractall(tamper_dir)

            skills_path = tamper_dir / "skills.ndjson"
            lines = skills_path.read_text().strip().split("\n")
            first = json.loads(lines[0])
            first["id"] = "tampered_skill"
            lines[0] = json.dumps(first)
            skills_path.write_text("\n".join(lines) + "\n")

            tampered_path = Path(outdir) / "bundle_tampered.zip"
            with zipfile.ZipFile(tampered_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for fname in sorted(tamper_dir.iterdir()):
                    zf.write(fname, fname.name)

        report = verify_bundle(tampered_path)
        assert report["overall"] == "failed"
        assert report["sections"]["archive"]["status"] == "failed"

        workspace.close()


def test_verify_bundle_section_statuses():
    """Each section returns verified | replayed | skipped_with_reason | failed."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        report = verify_bundle(out_path)

        valid_statuses = {"verified", "replayed", "skipped_with_reason", "failed"}
        for section_name, section in report["sections"].items():
            assert section["status"] in valid_statuses, f"Section {section_name} has invalid status: {section['status']}"

        workspace.close()


def test_verify_bundle_pure_stdlib():
    """BundleVerifier uses only stdlib imports."""
    import organforge.evidence.bundle as bundle_module
    import inspect

    source = inspect.getsource(bundle_module.BundleVerifier)
    # Check no non-stdlib imports in the verifier class
    forbidden = ["numpy", "torch", "pandas", "sklearn", "scipy", "matplotlib"]
    for imp in forbidden:
        assert f"import {imp}" not in source, f"BundleVerifier imports {imp}"
        assert f"from {imp}" not in source, f"BundleVerifier imports from {imp}"


def test_bundle_verifier_context_manager():
    """BundleVerifier works as context manager with cleanup."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        with BundleVerifier(out_path) as verifier:
            report = verifier.verify()
            assert report["overall"] == "verified"
            # Temp directory should exist during context
            assert verifier._tmpdir is not None
            assert verifier._tmpdir.exists()

        # Temp directory should be cleaned up after context
        assert not verifier._tmpdir.exists()

        workspace.close()


def test_verify_bundle_missing_file_fails():
    """Bundle with missing file fails verification."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        # Remove a file from the bundle
        with tempfile.TemporaryDirectory() as tamper_dir:
            tamper_dir = Path(tamper_dir)
            with zipfile.ZipFile(out_path, "r") as zf:
                zf.extractall(tamper_dir)

            # Delete events.ndjson
            (tamper_dir / "events.ndjson").unlink()

            tampered_path = Path(outdir) / "bundle_tampered.zip"
            with zipfile.ZipFile(tampered_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for fname in sorted(tamper_dir.iterdir()):
                    zf.write(fname, fname.name)

        report = verify_bundle(tampered_path)
        assert report["overall"] == "failed"
        assert report["sections"]["archive"]["status"] == "failed"

        workspace.close()


def test_verify_bundle_invalid_json_fails():
    """Bundle with invalid JSON fails verification."""
    workspace, tmpdir = _make_test_workspace()

    with tempfile.TemporaryDirectory() as outdir:
        out_path = Path(outdir) / "bundle.zip"
        export_bundle(tmpdir, out_path)

        # Corrupt events.ndjson with invalid JSON
        with tempfile.TemporaryDirectory() as tamper_dir:
            tamper_dir = Path(tamper_dir)
            with zipfile.ZipFile(out_path, "r") as zf:
                zf.extractall(tamper_dir)

            events_path = tamper_dir / "events.ndjson"
            events_path.write_text("not valid json\n")

            tampered_path = Path(outdir) / "bundle_tampered.zip"
            with zipfile.ZipFile(tampered_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
                for fname in sorted(tamper_dir.iterdir()):
                    zf.write(fname, fname.name)

        report = verify_bundle(tampered_path)
        assert report["overall"] == "failed"
        assert report["sections"]["chain"]["status"] == "failed"

        workspace.close()


if __name__ == "__main__":
    pytest.main([__file__, "-v"])