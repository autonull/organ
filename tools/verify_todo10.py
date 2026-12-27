#!/usr/bin/env python3
"""TODO10 integrity gate: prove + all bundles + pytest + defect_check + v10 manifests."""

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
    "t9_5_cpr/report.json": "PASS",
    "t9_6_program_portability/summary.json": "HOLD",
    "t9_7_economics/report.json": "PASS",
    "t9_8_trust/report.json": "PASS",
    "t9_9_selector_robustness/report.json": "PASS",
    "t9_10_receipt_serving/report.json": "PASS",
    "t9_11_expanded_cores/report.json": "PASS",
    "t9_12_standalone_receipts/report.json": "PASS",
    "t9_13_certified_pipelines/report.json": "PASS",
    "t9_14_golden_receipts/report.json": "PASS",
    "t9_15_dual_core_check/report.json": "PASS",
    "t9_16_ops_cores/report.json": "PASS",
    "t9_17_pipeline_planner/report.json": "PASS",
    "t9_18_paraphrase_robustness/report.json": "PASS",
    "t9_19_merkle_receipts/report.json": "PASS",
    "t9_20_multi_host_agreement/report.json": "PASS",
    "t9_21_manifest_signing/report.json": "PASS",
    "t9_22_risk_coverage/report.json": "PASS",
    "t9_23_serving_sla/report.json": "PASS",
    "t9_24_measured_energy/report.json": "PASS",
    "t9_25_noisy_selector/report.json": "PASS",
    "t9_26_declarative_core/report.json": "PASS",
    "t9_27_declarative_expansion/report.json": "PASS",
    "t9_28_declarative_json_expansion/report.json": "PASS",
    "t9_29_declarative_regex_expansion/report.json": "PASS",
    "t9_30_declarative_ast_expansion/report.json": "PASS",
    "t9_31_declarative_cidr_expansion/report.json": "PASS",
    "t9_32_declarative_sql_expansion/report.json": "PASS",
    "t9_33_branching_pipelines/report.json": "PASS",
    "t9_34_declarative_boolean_expansion/report.json": "PASS",
    "t9_35_declarative_calendar_core/report.json": "PASS",
    "t9_36_unified_core_runtime/report.json": "PASS",
    "t9_37_reasoner_verifier_loop/report.json": "PASS",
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
    rc, out = _run([sys.executable, "tools/verify_todo9.py"])
    try:
        t9 = json.loads(out)
        checks["verify_todo9"] = {"ok": rc == 0 and t9["overall"] == "PASS"}
    except json.JSONDecodeError:
        checks["verify_todo9"] = {"ok": False, "tail": out[-300:]}

    manifests = sorted(ART.rglob("control_program_manifest.json"))
    manifest_results = []
    for m in manifests:
        rc, out = _run(["organforge", "capability", "verify", "--manifest", str(m),
                        "--base-dir", str(ROOT)])
        try:
            parsed = json.loads(out)
            ok = rc == 0 and parsed.get("ok")
        except json.JSONDecodeError:
            ok = False
        manifest_results.append({"path": str(m.relative_to(ROOT)), "ok": ok})
    checks["control_program_manifests"] = {
        "ok": all(r["ok"] for r in manifest_results) and len(manifest_results) >= 2,
        "results": manifest_results,
    }
    verdict_results = {}
    for rel, expected in EXPECTED_VERDICTS.items():
        path = ART / rel
        actual = json.loads(path.read_text(encoding="utf-8")).get("verdict") if path.exists() else None
        verdict_results[rel] = {"expected": expected, "actual": actual, "ok": actual == expected}
    checks["sealed_verdicts"] = {
        "ok": all(v["ok"] for v in verdict_results.values()),
        "results": verdict_results,
    }
    overall = all(c["ok"] for c in checks.values())
    summary = {"overall": "PASS" if overall else "FAIL", "checks": checks}
    (ART / "todo10_integrity_gate.json").write_text(
        json.dumps(summary, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps(summary, indent=2, sort_keys=True))
    return 0 if overall else 1


if __name__ == "__main__":
    raise SystemExit(main())
