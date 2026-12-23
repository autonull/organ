"""organforge demo — one-command demonstration (TODO2 D3).

Runs offline-host evaluation (D2) always; runs GGUF evaluation (D1) when configured.
Exports and verifies bundles; prints REAL/HOLD labels.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class DemoResult:
    """Result of a demo run."""
    phase: str
    status: str  # "REAL" | "HOLD"
    reason: str | None = None
    bundle_path: str | None = None
    verify_status: str | None = None
    details: dict[str, Any] | None = None


def _run_cmd(cmd: list[str], cwd: Path | None = None, timeout: int = 300) -> dict[str, Any]:
    """Run a command and return result dict."""
    try:
        result = subprocess.run(
            cmd, capture_output=True, text=True, timeout=timeout, cwd=cwd
        )
        return {
            "exit_code": result.returncode,
            "stdout": result.stdout,
            "stderr": result.stderr,
        }
    except subprocess.TimeoutExpired:
        return {"exit_code": -1, "stdout": "", "stderr": "timeout"}
    except Exception as e:
        return {"exit_code": -1, "stdout": "", "stderr": str(e)}


def _check_gguf_available() -> tuple[bool, str]:
    """Check if GGUF is configured via ORGANFORGE_GGUF_PATH."""
    gguf_path = os.environ.get("ORGANFORGE_GGUF_PATH")
    if not gguf_path:
        return False, "ORGANFORGE_GGUF_PATH not set"
    path = Path(gguf_path)
    if not path.exists():
        return False, f"GGUF path does not exist: {gguf_path}"
    return True, "GGUF available"


def run_demo(
    workspace_root: str | Path = ".",
    output_dir: str | Path | None = None,
    run_gguf: bool | None = None,
) -> list[DemoResult]:
    """Run the full demo sequence.

    Returns a list of DemoResult for each phase.
    """
    workspace_root = Path(workspace_root)
    if output_dir is None:
        output_dir = workspace_root / "demo_output"
    else:
        output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results: list[DemoResult] = []

    # Determine if GGUF should be run
    if run_gguf is None:
        gguf_available, gguf_reason = _check_gguf_available()
    else:
        gguf_available = run_gguf
        gguf_reason = "forced by --gguf flag" if run_gguf else "skipped by --no-gguf flag"

    # ============================================================
    # PHASE 1: Offline Host Evaluation (D2) - ALWAYS RUNS
    # ============================================================
    print("=" * 60)
    print("PHASE 1: Offline Host Evaluation (D2)")
    print("=" * 60)

    offline_bundle = output_dir / "offline_demo_bundle.zip"
    
    # Run prove to verify the system works
    print("Running organforge prove...")
    prove_result = _run_cmd([
        sys.executable, "-m", "organforge.cli.main", "prove",
        "--json", "--output", str(output_dir / "prove_report.json")
    ])
    
    prove_ok = prove_result["exit_code"] == 0
    if prove_ok:
        print("  prove: PASS")
    else:
        print("  prove: FAIL")
        print(f"  stderr: {prove_result['stderr'][:200]}")

    # Export bundle from workspace
    print("Exporting offline bundle...")
    export_result = _run_cmd([
        sys.executable, "-m", "organforge.cli.main", "export-bundle",
        str(workspace_root), str(offline_bundle)
    ])
    
    export_ok = export_result["exit_code"] == 0
    if export_ok:
        print(f"  export: PASS -> {offline_bundle}")
    else:
        print(f"  export: FAIL")
        print(f"  stderr: {export_result['stderr'][:200]}")

    # Verify the bundle
    print("Verifying offline bundle...")
    verify_result = _run_cmd([
        sys.executable, "-m", "organforge.cli.main", "verify-bundle",
        str(offline_bundle)
    ])
    
    verify_ok = verify_result["exit_code"] == 0
    if verify_ok:
        print("  verify: PASS")
    else:
        print("  verify: FAIL")
        print(f"  stderr: {verify_result['stderr'][:200]}")

    # Overall offline status
    offline_status = "REAL" if (prove_ok and export_ok and verify_ok) else "HOLD"
    offline_reason = None
    if not prove_ok:
        offline_reason = "prove failed"
    elif not export_ok:
        offline_reason = "export failed"
    elif not verify_ok:
        offline_reason = "verify failed"

    results.append(DemoResult(
        phase="offline_host_evaluation",
        status=offline_status,
        reason=offline_reason,
        bundle_path=str(offline_bundle) if export_ok else None,
        verify_status="verified" if verify_ok else "failed",
        details={
            "prove_exit_code": prove_result["exit_code"],
            "export_exit_code": export_result["exit_code"],
            "verify_exit_code": verify_result["exit_code"],
        },
    ))

    # ============================================================
    # PHASE 2: GGUF Evaluation (D1) - ONLY IF GGUF AVAILABLE
    # ============================================================
    if gguf_available:
        print()
        print("=" * 60)
        print("PHASE 2: GGUF Evaluation (D1)")
        print("=" * 60)
        print(f"GGUF path: {os.environ.get('ORGANFORGE_GGUF_PATH')}")

        gguf_bundle = output_dir / "gguf_demo_bundle.zip"
        
        # Start the server
        print("Starting dashboard server...")
        server_proc = subprocess.Popen([
            sys.executable, "-m", "organforge.cli.main", "serve",
            "--port", "8765",
        ], stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        
        # Wait for server to start
        import requests
        import time
        server_ready = False
        for _ in range(30):
            try:
                resp = requests.get("http://127.0.0.1:8765/health", timeout=1)
                if resp.status_code == 200:
                    server_ready = True
                    break
            except Exception:
                pass
            time.sleep(0.5)
        
        if not server_ready:
            print("  Server failed to start")
            server_proc.terminate()
            results.append(DemoResult(
                phase="gguf_evaluation",
                status="HOLD",
                reason="dashboard server failed to start",
                details={"server_stderr": server_proc.stderr.read().decode()[:200] if server_proc.stderr else ""},
            ))
        else:
            print("  Server ready")
            
            # Load GGUF model
            print("Loading GGUF model...")
            from organforge.sdk import Workbench, WorkbenchError
            wb = Workbench(base_url="http://127.0.0.1:8765")
            try:
                load_result = wb.load_model(os.environ["ORGANFORGE_GGUF_PATH"])
                model_id = load_result.get("model_id")
                print(f"  Model loaded: {model_id}")
                
                # Run inference
                print("Running inference...")
                infer_result = wb.infer("What is 2+2?")
                print(f"  Inference: {infer_result.get('text', '')[:100]}")
                
                # Export bundle
                print("Exporting GGUF bundle...")
                export_result = _run_cmd([
                    sys.executable, "-m", "organforge.cli.main", "export-bundle",
                    ".", str(gguf_bundle)
                ])
                
                export_ok = export_result["exit_code"] == 0
                
                # Verify bundle
                verify_result = _run_cmd([
                    sys.executable, "-m", "organforge.cli.main", "verify-bundle",
                    str(gguf_bundle)
                ])
                
                verify_ok = verify_result["exit_code"] == 0
                
                gguf_status = "REAL" if (export_ok and verify_ok) else "HOLD"
                gguf_reason = None
                if not export_ok:
                    gguf_reason = "export failed"
                elif not verify_ok:
                    gguf_reason = "verify failed"
                
                results.append(DemoResult(
                    phase="gguf_evaluation",
                    status=gguf_status,
                    reason=gguf_reason,
                    bundle_path=str(gguf_bundle) if export_ok else None,
                    verify_status="verified" if verify_ok else "failed",
                    details={"model_id": model_id},
                ))
                
            except WorkbenchError as e:
                print(f"  Error: {e}")
                results.append(DemoResult(
                    phase="gguf_evaluation",
                    status="HOLD",
                    reason=f"GGUF evaluation failed: {e}",
                ))
            finally:
                server_proc.terminate()
                server_proc.wait(timeout=5)
    else:
        print()
        print("=" * 60)
        print("PHASE 2: GGUF Evaluation (D1) - SKIPPED")
        print("=" * 60)
        print(f"Reason: {gguf_reason}")
        results.append(DemoResult(
            phase="gguf_evaluation",
            status="HOLD",
            reason=f"GGUF not available: {gguf_reason}",
        ))

    # ============================================================
    # SUMMARY
    # ============================================================
    print()
    print("=" * 60)
    print("DEMO SUMMARY")
    print("=" * 60)
    for r in results:
        label = "REAL" if r.status == "REAL" else "HOLD"
        print(f"  {r.phase}: {label}" + (f" ({r.reason})" if r.reason else ""))

    return results


def _cli_demo(argv: list[str]) -> int:
    import argparse
    parser = argparse.ArgumentParser(prog="organforge demo")
    parser.add_argument("--workspace", default=".", help="Workspace root directory")
    parser.add_argument("--output", help="Output directory for bundles/reports")
    parser.add_argument("--gguf", action="store_true", help="Force run GGUF evaluation")
    parser.add_argument("--no-gguf", action="store_true", help="Skip GGUF evaluation")
    parser.add_argument("--json", action="store_true", help="Output JSON summary")
    args = parser.parse_args(argv)

    run_gguf = None
    if args.gguf:
        run_gguf = True
    elif args.no_gguf:
        run_gguf = False

    results = run_demo(args.workspace, args.output, run_gguf)

    if args.json:
        print(json.dumps([asdict(r) for r in results], indent=2))

    # Exit code: 0 if all REAL, 1 if any HOLD
    all_real = all(r.status == "REAL" for r in results)
    return 0 if all_real else 1


__all__ = [
    "run_demo",
    "DemoResult",
    "_cli_demo",
]