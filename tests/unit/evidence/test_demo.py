"""D3 acceptance: One-command Demo.

- `organforge demo` runs D2 (offline host) always
- D1 when GGUF configured (skipped by default)
- Exports and verifies bundles
- Prints REAL/HOLD labels
"""

from __future__ import annotations

import json
import subprocess
import sys
from dataclasses import asdict

import pytest

from organforge.evidence.demo import run_demo, DemoResult


def test_demo_command_exists():
    """organforge demo command exists and responds."""
    result = subprocess.run(
        [sys.executable, "-m", "organforge.cli.main", "demo", "--help"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert "demo" in result.stdout.lower()


def test_demo_runs_offline_phase():
    """Demo runs offline host evaluation (D2) and returns REAL when successful."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        results = run_demo(workspace_root=tmpdir, output_dir=tmpdir + "/demo_out", run_gguf=False)
        
        assert len(results) == 2
        offline = results[0]
        gguf = results[1]
        
        # Offline phase should be REAL
        assert offline.phase == "offline_host_evaluation"
        assert offline.status == "REAL"
        assert offline.reason is None
        assert offline.bundle_path is not None
        assert offline.verify_status == "verified"
        
        # GGUF phase should be HOLD (not available)
        assert gguf.phase == "gguf_evaluation"
        assert gguf.status == "HOLD"
        assert gguf.reason is not None


def test_demo_outputs_json():
    """Demo can output JSON summary."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        results = run_demo(workspace_root=tmpdir, output_dir=tmpdir + "/demo_out", run_gguf=False)
        
        # Verify all results are serializable
        for r in results:
            json.dumps(asdict(r))
        
        # Check structure
        assert len(results) == 2
        for r in results:
            d = asdict(r)
            assert "phase" in d
            assert "status" in d
            assert r.status in ("REAL", "HOLD")


def test_demo_with_output_dir():
    """Demo creates output directory and bundles."""
    import tempfile
    import os
    with tempfile.TemporaryDirectory() as tmpdir:
        output_dir = tmpdir + "/demo_out"
        results = run_demo(workspace_root=tmpdir, output_dir=output_dir, run_gguf=False)
        
        # Check output directory was created
        assert os.path.exists(output_dir)
        
        # Check bundle was created
        offline = results[0]
        assert offline.bundle_path is not None
        assert os.path.exists(offline.bundle_path)


def test_demo_exit_code():
    """Demo CLI exits with 0 when offline is REAL, 1 when any HOLD."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        # With --no-gguf, offline is REAL but GGUF is HOLD -> exit 1
        result = subprocess.run(
            [sys.executable, "-m", "organforge.cli.main", "demo", "--no-gguf", "--workspace", tmpdir],
            capture_output=True, text=True,
        )
        # Offline REAL, GGUF HOLD -> exit 1
        assert result.returncode == 1
        
        # Check output
        assert "offline_host_evaluation: REAL" in result.stdout
        assert "gguf_evaluation: HOLD" in result.stdout


def test_demo_json_output():
    """Demo CLI with --json outputs valid JSON."""
    import tempfile
    with tempfile.TemporaryDirectory() as tmpdir:
        result = subprocess.run(
            [sys.executable, "-m", "organforge.cli.main", "demo", "--no-gguf", "--json", "--workspace", tmpdir],
            capture_output=True, text=True,
        )
        assert result.returncode == 1  # GGUF is HOLD
        
        # Extract JSON from output (after the printed summary)
        stdout = result.stdout
        json_start = stdout.find('[')
        assert json_start >= 0, f"JSON not found in output: {stdout[:200]}"
        data = json.loads(stdout[json_start:])
        assert isinstance(data, list)
        assert len(data) == 2
        for item in data:
            assert "phase" in item
            assert "status" in item
            assert item["status"] in ("REAL", "HOLD")


def test_demo_help():
    """Demo command shows help."""
    result = subprocess.run(
        [sys.executable, "-m", "organforge.cli.main", "demo", "--help"],
        capture_output=True, text=True,
    )
    assert result.returncode == 0
    assert "demo" in result.stdout.lower()
    assert "--no-gguf" in result.stdout
    assert "--gguf" in result.stdout


if __name__ == "__main__":
    pytest.main([__file__, "-v"])