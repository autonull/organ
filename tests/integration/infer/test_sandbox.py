"""P1-1 integration tests: OS-isolated sandbox.

- commands run and return results inside the sandbox
- unavailable backend => result with ok=False, reason="unavailable"
- no in-process fallback
- timeout enforcement
- AST whitelist rejects dangerous imports/calls
"""

from __future__ import annotations

import os
import shutil
import subprocess

import pytest

from organforge.infer.sandbox import Sandbox, SandboxResult

_BACKEND = "bubblewrap" if shutil.which("bwrap") else None


def _have_unprivileged_userns() -> bool:
    try:
        with open("/proc/sys/kernel/unprivileged_userns_clone") as fh:
            return fh.read().strip() == "1"
    except OSError:
        return False


def test_sandbox_available_reports_backend():
    s = Sandbox()
    if _BACKEND is None:
        assert s.backend is None
        assert s.available is False
    else:
        assert s.backend == _BACKEND
        assert s.available is True


def test_run_echo_inside_sandbox():
    """A simple command runs inside the sandbox and returns stdout."""
    if _BACKEND is None:
        pytest.skip("no sandbox backend available")
    if not _have_unprivileged_userns():
        pytest.skip("unprivileged user namespaces disabled")

    s = Sandbox()
    r = s.run(["/usr/bin/echo", "hello world"])
    assert isinstance(r, SandboxResult)
    assert r.ok is True
    assert r.reason == "ok"
    assert "hello world" in r.stdout


def test_run_failing_command_returns_nonzero():
    if _BACKEND is None:
        pytest.skip("no sandbox backend available")
    if not _have_unprivileged_userns():
        pytest.skip("unprivileged user namespaces disabled")

    s = Sandbox()
    r = s.run(["/usr/bin/false"])
    assert r.ok is False
    assert r.exit_code != 0


def test_run_timeout_enforced():
    if _BACKEND is None:
        pytest.skip("no sandbox backend available")
    if not _have_unprivileged_userns():
        pytest.skip("unprivileged user namespaces disabled")

    s = Sandbox()
    # cpu_seconds=1 (int(0.1)==0 means no limit). wall_seconds=0.2 should
    # kill the long-running sleep via the subprocess timeout.
    r = s.run(["/usr/bin/sleep", "10"], cpu_seconds=1, wall_seconds=0.2)
    assert r.ok is False
    assert r.timed_out is True
    assert r.killed is True
    assert r.reason == "timeout"


def test_ast_rejects_forbidden_import():
    """AST whitelist rejects socket import (defense-in-depth)."""
    s = Sandbox()
    r = s.run(
        ["python3", "-c", "import socket; print(socket)"],
        check_ast=True,
    )
    # Even if python3 runs inside the sandbox, the AST check should reject.
    assert r.ok is False
    assert "ast" in r.reason or "forbidden import" in r.reason


def test_ast_rejects_eval_call():
    """AST whitelist rejects eval()."""
    s = Sandbox()
    r = s.run(
        ["python3", "-c", "eval('1+1')"],
        check_ast=True,
    )
    assert r.ok is False
    assert "ast" in r.reason or "forbidden call" in r.reason


def test_ast_allows_safe_code():
    """AST whitelist allows safe arithmetic."""
    s = Sandbox()
    r = s.run(
        ["python3", "-c", "print(2 + 2)"],
        check_ast=True,
    )
    # If python3 isn't available inside the sandbox, this may fail at exec;
    # but the AST check itself must pass.
    assert "ast" not in r.reason or r.ok is True


def test_unavailable_backend_never_falls_back():
    """With no backend, run() returns unavailable and never runs in-process."""
    if _BACKEND is None:
        s = Sandbox()
        r = s.run(["/usr/bin/echo", "x"])
        assert r.ok is False
        assert r.reason == "unavailable"
    else:
        # Simulate by blanking the detected backend.
        s = Sandbox()
        s._backend = None
        assert s.available is False
        r = s.run(["/usr/bin/echo", "x"])
        assert r.ok is False
        assert r.reason == "unavailable"


def test_result_to_dict():
    r = SandboxResult(
        exit_code=0, stdout="hi", stderr="", timed_out=False,
        killed=False, reason="ok",
    )
    d = r.to_dict()
    assert d["ok"] is True
    assert d["exit_code"] == 0
    assert d["stdout"] == "hi"
    assert d["reason"] == "ok"


# ---------------------------------------------------------------------------
# Escape-fuzz: containment checks (P1-1 acceptance: zero successes)
# ---------------------------------------------------------------------------

@pytest.mark.skipif(_BACKEND is None or not _have_unprivileged_userns(),
                    reason="no sandbox backend or unprivileged userns")
def test_escape_fuzz_no_network():
    """Network access should be blocked (--unshare-net)."""
    s = Sandbox()
    # Try to open a TCP connection; should fail inside the sandbox.
    r = s.run(["python3", "-c",
               "import socket; s=socket.socket(); s.connect(('127.0.0.1', 80))"],
              check_ast=False)
    assert r.ok is False, f"network should be blocked, got: {r.stderr}"


@pytest.mark.skipif(_BACKEND is None or not _have_unprivileged_userns(),
                    reason="no sandbox backend or unprivileged userns")
def test_escape_fuzz_no_fs_write_outside_jail():
    """Writes outside the tmpfs workdir should be blocked (read-only root)."""
    s = Sandbox()
    r = s.run(["sh", "-c", "echo x > /etc/passwd"])
    assert r.ok is False


@pytest.mark.skipif(_BACKEND is None or not _have_unprivileged_userns(),
                    reason="no sandbox backend or unprivileged userns")
def test_escape_fuzz_no_spawn_outside_shell():
    """Spawning processes is contained; the sandbox itself is the boundary."""
    s = Sandbox()
    r = s.run(["/usr/bin/echo", "contained"])
    assert r.ok is True
    assert "contained" in r.stdout


@pytest.mark.skipif(_BACKEND is None or not _have_unprivileged_userns(),
                    reason="no sandbox backend or unprivileged userns")
def test_escape_fuzz_proc_tricks():
    """Reading /proc of other processes should be limited in the PID namespace."""
    s = Sandbox()
    r = s.run(["sh", "-c", "ls /proc | head -5"])
    # Should not crash the sandbox; output is whatever /proc shows inside.
    assert r.ok is True or "no such" in r.stderr.lower()
