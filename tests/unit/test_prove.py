"""D1 acceptance: organforge prove command.

- Runs all gate checks over committed fixtures
- Emits provenance-stamped report
- CI runs unit suite + prove + bundle verify
"""

from __future__ import annotations

import json
import subprocess
import sys

import pytest

from organforge.evidence.prove import run_prove, PROVE_CHECKS


def test_prove_command_exists():
    """organforge prove command exists and responds."""
    result = subprocess.run(
        [sys.executable, "-m", "organforge.cli.main", "prove", "--help"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert "prove" in result.stdout.lower()


def test_prove_runs_and_returns_report():
    """prove runs and returns a structured report."""
    report = run_prove(verbose=False)
    
    assert report.run_id
    assert report.started_at
    assert report.completed_at
    assert report.git_revision
    assert report.git_branch
    assert report.overall in ("PASS", "FAIL")
    assert isinstance(report.checks, dict)
    assert len(report.checks) > 0


def test_prove_all_checks_defined():
    """All prove checks are defined and have required fields."""
    for check_name, check_fn, description in PROVE_CHECKS:
        assert check_name
        assert callable(check_fn)
        assert description
        
        # Each check should return a dict with status
        result = check_fn()
        assert "status" in result
        assert result["status"] in ("PASS", "FAIL")


def test_prove_json_output():
    """prove can output JSON report."""
    result = subprocess.run(
        [sys.executable, "-m", "organforge.cli.main", "prove", "--json"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0
    
    report = json.loads(result.stdout)
    assert "run_id" in report
    assert "checks" in report
    assert "overall" in report
    assert report["overall"] in ("PASS", "FAIL")


def test_prove_unit_tests_check():
    """Unit tests check passes."""
    from organforge.evidence.prove import _check_unit_tests
    result = _check_unit_tests()
    assert result["status"] == "PASS"
    assert result["exit_code"] == 0


def test_prove_finish_line_bundle_check():
    """Finish-line bundle check passes."""
    from organforge.evidence.prove import _check_finish_line_bundle
    result = _check_finish_line_bundle()
    assert result["status"] == "PASS"
    assert "bundle" in result


def test_prove_finish_line_manifest_check():
    """Finish-line manifest check passes."""
    from organforge.evidence.prove import _check_finish_line_manifest
    result = _check_finish_line_manifest()
    assert result["status"] == "PASS"
    assert "manifest_id" in result


def test_prove_no_real_claims_check():
    """No real claims check passes."""
    from organforge.evidence.prove import _check_no_real_claims_on_fixtures
    result = _check_no_real_claims_on_fixtures()
    assert result["status"] == "PASS"
    assert "receipts_checked" in result


def test_prove_tamper_detection_check():
    """Tamper detection check passes."""
    from organforge.evidence.prove import _check_tamper_detection
    result = _check_tamper_detection()
    assert result["status"] == "PASS"
    assert result["tamper_detected"] is True


def test_prove_bundle_offline_verify_check():
    """Bundle offline verify check passes."""
    from organforge.evidence.prove import _check_bundle_offline_verify
    result = _check_bundle_offline_verify()
    assert result["status"] == "PASS"
    assert result["method"] == "database_verify"


def test_prove_bundle_format_check():
    """Bundle format check passes."""
    from organforge.evidence.prove import _check_bundle_format
    result = _check_bundle_format()
    assert result["status"] == "PASS"
    assert "export_metadata" in result


def test_prove_report_structure():
    """ProveReport has all required fields."""
    from organforge.evidence.prove import run_prove
    report = run_prove(verbose=False)
    
    required_fields = ["run_id", "started_at", "completed_at", "git_revision", 
                       "git_branch", "checks", "overall"]
    for field in required_fields:
        assert hasattr(report, field), f"Missing field: {field}"


if __name__ == "__main__":
    pytest.main([__file__, "-v"])