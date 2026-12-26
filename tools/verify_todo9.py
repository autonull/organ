#!/usr/bin/env python3
"""TODO9 integrity gate: prove + all bundle verification + capability manifests."""

from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts" / "todo9"


def _run(cmd: list[str]) -> tuple[int, str]:
    env = {**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1"}
    proc = subprocess.run(cmd, cwd=ROOT, text=True, capture_output=True, env=env)
    return proc.returncode, (proc.stdout or proc.stderr).strip()


def main() -> int:
    checks: dict[str, Any] = {}
    rc, out = _run(["organforge", "prove", "--json"])
    checks["prove"] = {"ok": rc == 0 and json.loads(out)["overall"] == "PASS"}
    rc, out = _run([sys.executable, "tools/verify_artifacts.py"])
    summary = json.loads(out)
    checks["artifacts"] = {"ok": rc == 0, "checked": summary["checked"],
                           "failed": summary["failed"]}
    rc, out = _run([sys.executable, "-m", "pytest", "-q"])
    checks["pytest"] = {"ok": rc == 0, "tail": out.splitlines()[-1] if out else ""}
    rc, out = _run([sys.executable, "-m", "organforge.experiments.defect_check"])
    checks["defect_check"] = {"ok": rc == 0}
    manifests = sorted(ART.rglob("capability_manifest.json"))
    manifest_results = []
    for m in manifests:
        rc, out = _run(["organforge", "capability", "verify", "--manifest", str(m)])
        try:
            parsed = json.loads(out)
            ok = rc == 0 and parsed.get("ok")
        except json.JSONDecodeError:
            ok = False
        manifest_results.append({"path": str(m.relative_to(ROOT)), "ok": ok})
    checks["capability_manifests"] = {
        "ok": all(r["ok"] for r in manifest_results),
        "results": manifest_results,
    }
    overall = all(c["ok"] for c in checks.values())
    summary = {"overall": "PASS" if overall else "FAIL", "checks": checks}
    (ART / "integrity_gate.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
