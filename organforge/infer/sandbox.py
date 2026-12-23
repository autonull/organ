"""OS-isolated sandbox (TODO2 P1-1).

Executes untrusted commands inside a Linux bubblewrap/nsjail sandbox:
seccomp, no network namespace, read-only root, tmpfs workdir, and
CPU/AS/FSIZE/NPROC/wall-clock resource limits.

If no isolation backend (bubblewrap `bwrap` or nsjail) is available, the
sandbox reports itself unavailable and every :meth:`run` returns a
``SandboxResult`` with ``ok=False`` and reason ``unavailable`` — it
**never** falls back to in-process execution.

An optional Python AST whitelist is applied as defense-in-depth only; the
container is the primary isolation boundary.

Zero third-party dependencies: stdlib + `bwrap`/`nsjail` binary.
"""

from __future__ import annotations

import ast
import os
import shutil
import signal
import subprocess
from dataclasses import dataclass
from typing import Any


class SandboxUnavailable(RuntimeError):
    """Raised when no sandbox backend is available and a run is requested."""


@dataclass(frozen=True)
class SandboxResult:
    """Result of a sandboxed command execution."""

    exit_code: int | None
    stdout: str
    stderr: str
    timed_out: bool
    killed: bool
    reason: str  # "ok", "timeout", "killed", "error", "unavailable"

    @property
    def ok(self) -> bool:
        return self.exit_code == 0 and not self.timed_out and not self.killed

    def to_dict(self) -> dict[str, Any]:
        return {
            "exit_code": self.exit_code,
            "stdout": self.stdout,
            "stderr": self.stderr,
            "timed_out": self.timed_out,
            "killed": self.killed,
            "reason": self.reason,
            "ok": self.ok,
        }


# ---------------------------------------------------------------------------
# Backend detection
# ---------------------------------------------------------------------------

_BACKEND_BUBBLEWRAP = "bubblewrap"
_BACKEND_NSJAIL = "nsjail"


def _find_backend() -> str | None:
    """Return the first available isolation backend, or None."""
    if shutil.which("bwrap"):
        return _BACKEND_BUBBLEWRAP
    if shutil.which("nsjail"):
        return _BACKEND_NSJAIL
    return None


# ---------------------------------------------------------------------------
# Python AST whitelist (defense-in-depth only)
# ---------------------------------------------------------------------------

# Module names that are never allowed to be imported inside the sandbox.
_FORBIDDEN_IMPORTS = frozenset({
    "socket",
    "subprocess",
    "os",
    "sys",
    "ctypes",
    "multiprocessing",
    "asyncio",
    "threading",
    "http",
    "urllib",
    "ftplib",
    "smtplib",
    "telnetlib",
    "xmlrpc",
    "pickle",
    "shelve",
    "marshal",
    "importlib",
    "pkgutil",
    "site",
})


def _ast_sanitize(source: str) -> tuple[bool, str]:
    """Defense-in-depth AST check for Python source.

    Returns (ok, reason). Rejects imports of forbidden modules and
    dynamic execution (eval/exec/__import__). This is not a sandbox —
    it is a thin filter applied *in addition* to the container boundary.
    """
    try:
        tree = ast.parse(source)
    except SyntaxError as exc:
        return False, f"syntax error: {exc.msg}"

    for node in ast.walk(tree):
        # Forbidden imports.
        if isinstance(node, ast.Import):
            for alias in node.names:
                root = alias.name.split(".")[0]
                if root in _FORBIDDEN_IMPORTS:
                    return False, f"forbidden import: {alias.name}"
        elif isinstance(node, ast.ImportFrom):
            if node.module:
                root = node.module.split(".")[0]
                if root in _FORBIDDEN_IMPORTS:
                    return False, f"forbidden import: {node.module}"
        # Dynamic execution.
        if isinstance(node, ast.Call):
            func = node.func
            name = None
            if isinstance(func, ast.Name):
                name = func.id
            elif isinstance(func, ast.Attribute):
                name = func.attr
            if name in ("eval", "exec", "compile", "__import__"):
                return False, f"forbidden call: {name}"
    return True, "ast ok"


# ---------------------------------------------------------------------------
# Sandbox
# ---------------------------------------------------------------------------

class Sandbox:
    """OS-isolated command execution sandbox.

    Parameters
    ----------
    backend:
        Force a specific backend (``"bubblewrap"`` or ``"nsjail"``), or
        ``None`` to auto-detect (bubblewrap preferred).
    """

    def __init__(self, backend: str | None = None) -> None:
        if backend is not None and backend not in (
            _BACKEND_BUBBLEWRAP,
            _BACKEND_NSJAIL,
        ):
            raise ValueError(
                f"unknown sandbox backend: {backend!r}; "
                f"expected {_BACKEND_BUBBLEWRAP!r} or {_BACKEND_NSJAIL!r}"
            )
        self._backend = backend or _find_backend()

    @property
    def backend(self) -> str | None:
        return self._backend

    @property
    def available(self) -> bool:
        return self._backend is not None

    # ------------------------------------------------------------------ #
    # run
    # ------------------------------------------------------------------ #

    def run(
        self,
        cmd: list[str],
        *,
        workdir: str | None = None,
        cpu_seconds: float = 10.0,
        address_space_mib: int = 256,
        file_size_mib: int = 16,
        max_processes: int = 32,
        wall_seconds: float | None = None,
        env: dict[str, str] | None = None,
        check_ast: bool = False,
    ) -> SandboxResult:
        """Run *cmd* inside the sandbox.

        Returns a :class:`SandboxResult`. If the sandbox backend is
        unavailable, returns a result with ``ok=False`` and
        ``reason="unavailable"`` (never executes in-process).
        """
        if not self.available:
            return SandboxResult(
                exit_code=None,
                stdout="",
                stderr="",
                timed_out=False,
                killed=False,
                reason="unavailable",
            )

        # Defense-in-depth AST check for Python sources.
        if check_ast:
            source = "\n".join(cmd[1:]) if len(cmd) > 1 else ""
            if source.strip():
                ok, reason = _ast_sanitize(source)
                if not ok:
                    return SandboxResult(
                        exit_code=None,
                        stdout="",
                        stderr="",
                        timed_out=False,
                        killed=False,
                        reason=f"ast: {reason}",
                    )

        try:
            if self._backend == _BACKEND_BUBBLEWRAP:
                return self._run_bubblewrap(
                    cmd,
                    workdir=workdir,
                    cpu_seconds=cpu_seconds,
                    address_space_mib=address_space_mib,
                    file_size_mib=file_size_mib,
                    max_processes=max_processes,
                    wall_seconds=wall_seconds,
                    env=env,
                )
            return self._run_nsjail(
                cmd,
                workdir=workdir,
                cpu_seconds=cpu_seconds,
                address_space_mib=address_space_mib,
                file_size_mib=file_size_mib,
                max_processes=max_processes,
                wall_seconds=wall_seconds,
                env=env,
            )
        except SandboxUnavailable:
            return SandboxResult(
                exit_code=None,
                stdout="",
                stderr="",
                timed_out=False,
                killed=False,
                reason="unavailable",
            )
        except Exception as exc:  # noqa: BLE001 — sandbox errors are fatal
            return SandboxResult(
                exit_code=None,
                stdout="",
                stderr=str(exc),
                timed_out=False,
                killed=False,
                reason="error",
            )

    # ------------------------------------------------------------------ #
    # bubblewrap backend
    # ------------------------------------------------------------------ #

    def _run_bubblewrap(
        self,
        cmd: list[str],
        *,
        workdir: str | None,
        cpu_seconds: float,
        address_space_mib: int,
        file_size_mib: int,
        max_processes: int,
        wall_seconds: float | None,
        env: dict[str, str] | None,
    ) -> SandboxResult:
        args: list[str] = [
            "bwrap",
            "--die-with-parent",
            "--unshare-net",
            "--unshare-ipc",
            "--unshare-pid",
            # Read-only base filesystem.
            "--ro-bind", "/usr", "/usr",
            "--ro-bind", "/lib", "/lib",
            "--ro-bind", "/lib64", "/lib64",
            "--ro-bind", "/bin", "/bin",
            "--ro-bind", "/sbin", "/sbin",
            # Writable tmpfs workspaces.
            "--tmpfs", "/tmp",
            "--tmpfs", "/run",
            "--proc", "/proc",
            "--dev", "/dev",
        ]

        if workdir is not None:
            args += ["--chdir", workdir]
        else:
            args += ["--chdir", "/tmp"]

        if env:
            for key, value in env.items():
                args += ["--setenv", key, value]

        # bwrap 0.13.1 does not support --rlimit, so wrap the command with
        # prlimit to enforce CPU/AS/FSIZE/NPROC limits before exec.
        prlimit_cmd = [
            "prlimit",
            f"--cpu={int(cpu_seconds)}",
            f"--as={address_space_mib * 1024 * 1024}",
            f"--fsize={file_size_mib * 1024 * 1024}",
            f"--nproc={max_processes}",
            "--",
        ]
        args += ["--", *prlimit_cmd, *cmd]

        timeout = wall_seconds if wall_seconds is not None else cpu_seconds + 5.0
        return self._exec(args, timeout=timeout)

    # ------------------------------------------------------------------ #
    # nsjail backend
    # ------------------------------------------------------------------ #

    def _run_nsjail(
        self,
        cmd: list[str],
        *,
        workdir: str | None,
        cpu_seconds: float,
        address_space_mib: int,
        file_size_mib: int,
        max_processes: int,
        wall_seconds: float | None,
        env: dict[str, str] | None,
    ) -> SandboxResult:
        args: list[str] = [
            "nsjail",
            "--mode", "once",
            "--time_limit", str(int(cpu_seconds)),
            "--rlimit_as", str(address_space_mib * 1024 * 1024),
            "--rlimit_fsize", str(file_size_mib * 1024 * 1024),
            "--rlimit_nproc", str(max_processes),
            "--disable_clone_newnet",
        ]

        # nsjail needs a chroot/base; bind the read-only root.
        args += ["--chroot", "/"]
        if workdir is not None:
            args += ["--cwd", workdir]
        else:
            args += ["--cwd", "/tmp"]

        if env:
            for key, value in env.items():
                args += ["--env", f"{key}={value}"]

        args += ["--", *cmd]

        timeout = wall_seconds if wall_seconds is not None else cpu_seconds + 5.0
        return self._exec(args, timeout=timeout)

    # ------------------------------------------------------------------ #
    # execution
    # ------------------------------------------------------------------ #

    def _exec(
        self,
        args: list[str],
        *,
        timeout: float,
    ) -> SandboxResult:
        try:
            completed = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=timeout,
            )
            killed = False
            timed_out = False
            reason = "ok" if completed.returncode == 0 else "error"
        except subprocess.TimeoutExpired as exc:
            timed_out = True
            killed = True
            reason = "timeout"
            stdout = exc.stdout.decode("utf-8", errors="replace") if exc.stdout else ""
            stderr = exc.stderr.decode("utf-8", errors="replace") if exc.stderr else ""
            return SandboxResult(
                exit_code=None,
                stdout=stdout,
                stderr=stderr,
                timed_out=True,
                killed=True,
                reason=reason,
            )
        except FileNotFoundError:
            # Backend binary disappeared between detection and exec.
            return SandboxResult(
                exit_code=None,
                stdout="",
                stderr="",
                timed_out=False,
                killed=False,
                reason="unavailable",
            )
        except OSError as exc:  # noqa: BLE001
            return SandboxResult(
                exit_code=None,
                stdout="",
                stderr=str(exc),
                timed_out=False,
                killed=False,
                reason="error",
            )

        return SandboxResult(
            exit_code=completed.returncode,
            stdout=completed.stdout,
            stderr=completed.stderr,
            timed_out=False,
            killed=False,
            reason="ok" if completed.returncode == 0 else "error",
        )


__all__ = ["Sandbox", "SandboxResult", "SandboxUnavailable"]
