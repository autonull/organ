#!/usr/bin/env python3
"""Generate concise Markdown reports for sealed TODO11 probes."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts" / "todo9"
PROBES = [
    "t9_38_hybrid_program_scoreboard",
    "t9_39_routed_serving_cache",
    "t9_40_declarative_self_extension",
    "t9_41_pipeline_dag_adapters",
    "t9_42_external_anchor_keys",
    "t9_43_certified_actions_memory",
    "t9_44_modest_hardware_close",
]


def main() -> int:
    written = []
    for name in PROBES:
        d = ART / name
        report = json.loads((d / "report.json").read_text())
        lines = [
            f"# {name}", "",
            f"- **Verdict:** `{report.get('verdict')}`",
            f"- **Format:** `{report.get('format')}`",
            f"- **Receipt SHA-256:** `{report.get('receipt_sha256', '')}`",
            f"- **Offline verify:** `{report.get('offline_verify_ok', True)}`", "",
            "## Invariants", "",
        ]
        inv = report.get("invariants") or {}
        for key, value in sorted(inv.items()):
            lines.append(f"- `{key}`: `{value}`")
        lines.extend(["", "## Evidence summary", "", "```json"])
        summary_keys = [
            k for k in (
                "evidence_levels", "hybrid_downstream", "heldout", "robustness",
                "cache", "new_declarative_cores", "dag", "adapters", "anchors",
                "external_reasoner", "final_scorecard", "cost",
            ) if k in report
        ]
        summary = {k: report[k] for k in summary_keys}
        if "external_reasoner" in summary:
            summary["external_reasoner"] = {
                k: v for k, v in summary["external_reasoner"].items() if k != "rows"
            }
        lines.append(json.dumps(summary, indent=2, sort_keys=True)[:12000])
        lines.extend(["```", ""])
        out = d.with_suffix(".md")
        out.write_text("\n".join(lines), encoding="utf-8")
        written.append(str(out.relative_to(ROOT)))
    print(json.dumps({"written": written}, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
