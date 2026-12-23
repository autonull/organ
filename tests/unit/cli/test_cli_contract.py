"""P0-6 CLI contract: every subcommand works or exits nonzero with a reason.

No command prints "stub" and exits 0. export-bundle/verify-bundle require
arguments. Argument-required commands fail with usage when missing.
"""

from __future__ import annotations

import subprocess
import sys

import pytest


def _run(args: list[str]) -> subprocess.CompletedProcess:
    return subprocess.run(
        [sys.executable, "-m", "organforge.cli.main"] + args,
        capture_output=True,
        text=True,
    )


def test_no_command_prints_help_and_exits_zero():
    r = _run([])
    assert r.returncode == 0
    assert "organforge" in r.stdout


def test_export_bundle_requires_arguments():
    r = _run(["export-bundle"])
    assert r.returncode == 2
    assert "stub" not in (r.stdout + r.stderr).lower()
    assert "required" in (r.stdout + r.stderr).lower()


def test_verify_bundle_requires_arguments():
    r = _run(["verify-bundle"])
    assert r.returncode == 2
    assert "stub" not in (r.stdout + r.stderr).lower()
    assert "required" in (r.stdout + r.stderr).lower()


def test_infer_requires_argument():
    r = _run(["infer"])
    assert r.returncode == 2
    assert "stub" not in (r.stdout + r.stderr).lower()
    assert "missing required argument" in (r.stdout + r.stderr).lower()


def test_train_requires_argument():
    r = _run(["train"])
    assert r.returncode == 2
    assert "stub" not in (r.stdout + r.stderr).lower()


def test_mount_requires_argument():
    r = _run(["mount"])
    assert r.returncode == 2
    assert "stub" not in (r.stdout + r.stderr).lower()


def test_revert_requires_argument():
    r = _run(["revert"])
    assert r.returncode == 2
    assert "stub" not in (r.stdout + r.stderr).lower()


def test_doctor_exits_nonzero_without_server():
    r = _run(["doctor"])
    assert r.returncode == 1
    assert "stub" not in (r.stdout + r.stderr).lower()
    assert "serve" in (r.stdout + r.stderr).lower()


def test_no_stub_notices_anywhere():
    """No subcommand prints a stub notice and exits 0."""
    for cmd in ("train", "infer", "mount", "revert"):
        r = _run([cmd])
        assert r.returncode != 0, f"{cmd} should exit nonzero without args"
        combined = (r.stdout + r.stderr).lower()
        assert "stub" not in combined, f"{cmd} printed 'stub'"
