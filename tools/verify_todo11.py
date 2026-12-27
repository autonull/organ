#!/usr/bin/env python3
"""TODO11 integrity gate: prove + artifacts + tests + defect + TODO9/10 gates."""
from __future__ import annotations

import json
import os
import subprocess
import sys
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts" / "todo9"
EXPECTED_VERDICTS = {
    "t9_38_hybrid_program_scoreboard/report.json": "PASS",
    "t9_39_routed_serving_cache/report.json": "PASS",
    "t9_40_declarative_self_extension/report.json": "PASS",
    "t9_41_pipeline_dag_adapters/report.json": "PASS",
    "t9_42_external_anchor_keys/report.json": "PASS",
    "t9_43_certified_actions_memory/report.json": "PASS",
    "t9_44_modest_hardware_close/report.json": "PASS",
}


def _run(cmd: list[str]) -> tuple[int, str]:
    env = {**os.environ, "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
           "HF_DATASETS_OFFLINE": "1"}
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
    for name in ("verify_todo9.py", "verify_todo10.py"):
        rc, out = _run([sys.executable, f"tools/{name}"])
        try:
            parsed = json.loads(out)
            checks[name] = {"ok": rc == 0 and parsed.get("overall") == "PASS"}
        except json.JSONDecodeError:
            checks[name] = {"ok": False, "tail": out[-300:]}
    manifests = []
    for probe in sorted(p for p in EXPECTED_VERDICTS):
        m = ART / probe.rsplit("/", 1)[0] / "control_program_manifest.json"
        if not m.exists():
            continue
        rc, out = _run(["organforge", "capability", "verify", "--manifest",
                        str(m), "--base-dir", str(ROOT)])
        try:
            ok = rc == 0 and json.loads(out).get("ok")
        except json.JSONDecodeError:
            ok = False
        manifests.append({"path": str(m.relative_to(ROOT)), "ok": ok})
    checks["control_program_manifests"] = {
        "ok": all(r["ok"] for r in manifests) and len(manifests) >= 4,
        "results": manifests,
    }
    verdict_results = {}
    for rel, expected in EXPECTED_VERDICTS.items():
        path = ART / rel
        actual = json.loads(path.read_text(encoding="utf-8")).get("verdict") if path.exists() else None
        verdict_results[rel] = {"expected": expected, "actual": actual,
                                "ok": actual == expected}
    checks["sealed_verdicts"] = {
        "ok": all(v["ok"] for v in verdict_results.values()),
        "results": verdict_results,
    }
    overall = all(c["ok"] for c in checks.values())
    summary = {"overall": "PASS" if overall else "FAIL", "checks": checks}
    (ART / "todo11_integrity_gate.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
