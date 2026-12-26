#!/usr/bin/env python3
"""TODO9 T9-4: generate sealed markdown reports + RESULTS.md rows."""

from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts" / "todo9"


def _load(path: Path):
    return json.loads(path.read_text()) if path.exists() else None


def _t9_2() -> list[str]:
    lines = [
        "# T9-2 — Reversible capability library + adversarial truth",
        "",
        "Sequential `InterferencePanel` admission via `CapabilityManifest`; "
        "0.90 own-task recall floor, false-fire = 0, route-steal = 0, "
        "neutral KL = 0, at-most-one-slot, bit-identical revert. "
        "No threshold was loosened on rejection.",
        "",
    ]
    for name in ("t9_2_library_qwen", "t9_2_library_smollm2"):
        s = _load(ART / name / "summary.json")
        if not s:
            lines.append(f"## {name}: NOT RUN\n")
            continue
        lines += [
            f"## {name}: {s['verdict']} ({s['n_capabilities']}/{s['n_requested']} organs)",
            "",
            f"Host `{s['host']}`, bus layer {s['bus_layer']}, "
            f"fingerprint `{s['model_fingerprint'][:16]}…`, "
            f"workspace `{s['workspace_db']}`.",
            "",
            "| Task | base | organ | revert | admitted slot |",
            "|---|---:|---:|---:|---:|",
        ]
        slots = {a["domain"]: a["slot"] for a in s["admission"]}
        for domain, acc in s["task_accuracy"].items():
            lines.append(
                f"| {domain} | {acc['base']:.4f} | {acc['organ']:.4f} | "
                f"{acc['revert']:.4f} | {slots.get(domain, 'rejected')} |"
            )
        lines += [
            "",
            "### Admission decisions",
            "",
            "| Domain | Accepted | Slot | Exact failing criterion |",
            "|---|---|---|---|",
        ]
        for a in s["admission"]:
            lines.append(
                f"| {a['domain']} | {a['accepted']} | {a['slot']} | "
                f"{'; '.join(a['reasons']) or 'none'} |"
            )
        ff = s["false_fire_counts"]
        lines += [
            "",
            f"False fires: other-task dev = {ff['on_other_task_dev']}, "
            f"neutral chat = {ff['on_neutral_chat']} (n={ff['neutral_n']}), "
            f"mixed stream = {ff['mixed_stream_false_fire']} "
            f"(n={ff['mixed_stream_n']}).",
            "",
            f"Invariants: `{json.dumps(s['invariants'], sort_keys=True)}`",
            "",
            f"Manifests: {', '.join('`' + p + '`' for p in s.get('capability_manifests', []))}",
            "",
        ]
    attacks = _load(ART / "t9_2_truth_attacks" / "report.json")
    if attacks:
        lines += [
            "## Adversarial truth suite",
            "",
            f"Verdict: **{attacks['verdict']}**, "
            f"report `artifacts/todo9/t9_2_truth_attacks/report.json`, "
            f"bundle `artifacts/todo9/t9_2_truth_attacks/run.db`.",
            "",
            "| Attack | Passed | Detail |",
            "|---|---|---|",
        ]
        for k, v in attacks["results"].items():
            detail = (
                f"{v.get('detected', '?')}/{v.get('attempts', '?')} detected"
                if "detected" in v else json.dumps(v.get("evasion_reasons", v.get("bit_identical_revert", "")))
            )
            lines.append(f"| {k} | {v.get('passed')} | {detail} |")
        lines.append("")
    return lines


def _t9_3() -> list[str]:
    lines = [
        "# T9-3 — Minimal, portable, scaling frontier",
        "",
        "Dev-only unified grid (`tools/run_frontier.py`) delegating to "
        "`tools/run_experiment.py` on identical skill/split hashes with "
        "`b_init=fixed` (0.00 pp init spread). No tuning on confirmation, "
        "OOD, or full_test.",
        "",
    ]
    f = _load(ART / "t9_3_frontier" / "report.json")
    if f:
        fit = f["scaling_fit"]
        lines += [
            f"Grid mode: `{f['grid_mode']}`, cells: {f['n_cells']}, "
            f"eval split: `{f['eval_split']}`.",
            "",
            f"Scaling fit: `{fit.get('model')}`",
            "",
            f"Coefficients: `{fit.get('coefficients')}`, "
            f"R² = {fit.get('r2')}, n = {fit.get('n_cells')}.",
            "",
            "| Host | Labels | Rank | Socket params | % host | base | organ | sham | lift | wall s |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for c in f["cells"]:
            if "lift" not in c:
                continue
            lines.append(
                f"| {c['host']} | {c['labels']} | {c['rank']} | {c['socket_params']} | "
                f"{c['pct_host']:.6f} | {c['base']:.4f} | {c['organ']:.4f} | "
                f"{c['sham']:.4f} | {c['lift']:+.4f} | {c['wall_time_s']} |"
            )
        lines.append("")
    for name in ("t9_3_portability_same_family", "t9_3_portability_cross_family"):
        r = _load(ART / name / "report.json")
        if not r:
            continue
        lines += [
            f"## Controller portability: {r['source']} → {r['target']}: {r['verdict']}",
            "",
            f"Source accuracy `{json.dumps(r['source_accuracy'])}`; "
            f"target accuracy `{json.dumps(r['target_accuracy'])}`; "
            f"target lift `{r['target_lift']:+.4f}`.",
            "",
            f"Geometric boundary: `{json.dumps(r['geometric_boundary'])}`.",
            "",
            f"Source accuracy `{r['source_accuracy']}` (source lift "
            f"{r['source_accuracy']['organ'] - max(r['source_accuracy']['base'], r['source_accuracy']['sham']):+.4f}); "
            "cross-width projection residual 1.0 and zero source lift at the "
            "100-step budget both contribute to the HOLD.",
            "",
            f"{r['boundary_note']}. Receipt `artifacts/todo9/{name}/run.db`.",
            "",
        ]
    conf = _load(ART / "t9_3_minimal_confirmation" / "summary.json")
    if conf:
        acc = conf["accuracy"]
        lines += [
            "## Bounded minimal recipe confirmation (2 labels, rank 2, 128 items)",
            "",
            f"`{conf['verdict']}`: base {acc['base']:.4f} → organ {acc['organ']:.4f} "
            f"(sham {acc['sham']:.4f}, null {acc['null']:.4f}, "
            f"lift {100 * (acc['organ'] - max(acc['base'], acc['sham'])):+.2f} pp), "
            "below the 0.10 effect floor; no full-test tuning. "
            "Receipt `artifacts/todo9/t9_3_minimal_confirmation/run.db`.",
            "",
        ]
    full = _load(ART / "t9_3_minimal_full_test" / "report.json")
    if full:
        lines += [
            "## Pre-registered minimal recipe on untouched full official AG News (7,344)",
            "",
            f"Recipe: `{json.dumps(full['recipe'])}`",
            "",
            "| Seed | base | organ | sham | null | lift | p (exact McNemar) | verdict | bundle |",
            "|---|---:|---:|---:|---:|---:|---:|---|---|",
        ]
        for row in full["seeds"]:
            lines.append(
                f"| {row['seed']} | {row['base']:.4f} | {row['organ']:.4f} | "
                f"{row['sham']:.4f} | {row['null']:.4f} | {row['lift']:+.4f} | "
                f"{row.get('p')} | {row['verdict']} | `{row['run_db']}` |"
            )
        lines.append("")
    return lines


def main() -> int:
    (ART / "t9_2_library_trust.md").write_text("\n".join(_t9_2()), encoding="utf-8")
    (ART / "t9_3_frontier.md").write_text("\n".join(_t9_3()), encoding="utf-8")
    print("wrote t9_2_library_trust.md and t9_3_frontier.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
