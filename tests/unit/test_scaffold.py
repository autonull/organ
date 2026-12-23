"""M0-1 acceptance: package imports with zero training deps; CLI responds."""

from __future__ import annotations

import subprocess
import sys

import organforge


def test_import_zero_training_deps():
    """import organforge pulls no torch/transformers/llama-cpp at runtime.

    Runs in a subprocess so prior tests importing torch don't pollute the
    check. The organforge package top-level must not import training deps.
    """
    completed = subprocess.run(
        [sys.executable, "-c",
         "import organforge, sys; "
         "assert 'torch' not in sys.modules, 'torch imported at top level'; "
         "assert 'transformers' not in sys.modules; "
         "assert organforge.__version__ == '0.1.0'"],
        capture_output=True, text=True,
    )
    assert completed.returncode == 0, completed.stderr


def test_cli_help_lists_all_subcommands():
    """organforge --help lists serve|verify|train|infer|mount|revert|export-bundle|verify-bundle."""
    completed = subprocess.run(
        [sys.executable, "-m", "organforge.cli.main", "--help"],
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, completed.stderr
    for cmd in (
        "serve",
        "verify",
        "train",
        "infer",
        "mount",
        "revert",
        "export-bundle",
        "verify-bundle",
    ):
        assert cmd in completed.stdout, f"subcommand {cmd!r} missing from --help"


def test_each_subcommand_responds():
    """Every subcommand runs and exits with a sane code.

    `verify` runs the verifier (exit 0). `train`/`infer`/`mount`/`revert`/
    `export-bundle`/`verify-bundle` require arguments (exit 2).
    `serve` boots a server (booted with a timeout then terminated).
    """
    # Commands that require a positional argument: exit 2 (usage) without it.
    for cmd in ("train", "infer", "mount", "revert", "export-bundle", "verify-bundle"):
        completed = subprocess.run(
            [sys.executable, "-m", "organforge.cli.main", cmd],
            capture_output=True,
            text=True,
        )
        assert completed.returncode == 2, (
            f"{cmd} should exit 2 without args, got {completed.returncode}: "
            f"{completed.stderr}"
        )

    # `verify` runs the verifier with no args (exits 0).
    completed = subprocess.run(
        [sys.executable, "-m", "organforge.cli.main", "verify"],
        capture_output=True,
        text=True,
    )
    assert completed.returncode == 0, f"verify failed: {completed.stderr}"

    # `serve` is a long-running server: boot it with a timeout, confirm it
    # starts, then terminate it.
    proc = subprocess.Popen(
        [sys.executable, "-m", "organforge.cli.main", "serve", "--port", "0"],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
    )
    try:
        proc.wait(timeout=3)
    except subprocess.TimeoutExpired:
        pass  # server is running (expected)
    assert proc.poll() is None, "serve did not boot (exited early)"
    proc.terminate()
    proc.wait(timeout=5)
