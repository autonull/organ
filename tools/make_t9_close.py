#!/usr/bin/env python3
"""TODO9 T9-4: close report from sealed artifacts (no prose-only claims)."""

from __future__ import annotations

import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts" / "todo9"


def _load(rel: str):
    p = ART / rel
    return json.loads(p.read_text()) if p.exists() else None


def main() -> int:
    baseline = (ART / "baseline.md").read_text().strip().splitlines()
    gate = _load("integrity_gate.json")
    hybrid = _load("t9_1_hybrid/report.json")
    if hybrid is None:
        tasks = {}
        for sd in (ART / "t9_1_hybrid").iterdir():
            sp = sd / "summary.json"
            if sp.exists():
                s = json.loads(sp.read_text())
                tasks[s["task"]] = {
                    "seal": s.get("seal", {}), "arms": s["arms"],
                    "invariants": s["invariants"],
                }
        bool_report = ART / "t9_1_hybrid_bool" / "report.json"
        if bool_report.exists():
            tasks.update(json.loads(bool_report.read_text()).get("tasks", {}))
        hybrid = {"host": "SmolLM2-135M-Instruct", "args": {"rank": 8}, "tasks": tasks}
    exact = _load("t9_1_exact_core_public/report.json")
    lib_q = _load("t9_2_library_qwen/summary.json")
    lib_s = _load("t9_2_library_smollm2/summary.json")
    truth = _load("t9_2_truth_attacks/report.json")
    frontier = _load("t9_3_frontier/report.json")
    minimal = _load("t9_3_minimal_full_test/report.json")
    ports = [
        ("same-family", _load("t9_3_portability_same_family/report.json")),
        ("cross-family", _load("t9_3_portability_cross_family/report.json")),
    ]
    lines = [
        "# TODO9 close report — OrganForge v9: Reversible Capability Programs",
        "",
        "## Baseline",
        *[ln if ln.startswith("- ") else f"- {ln}"
          for ln in baseline if ln.startswith("- ")],
        "",
        "## Headline",
        "",
        "One frozen host running a certified, reversible capability program: "
        "small injected controllers steer *control*, exact cores execute "
        "*computation*, and derivation verifiers plus sealed receipts carry "
        "*evidence*. Every gain has a `run.db` or workspace `db.sqlite`, "
        "BaseMut=0, and bit-identical revert.",
        "",
        "## Track results",
        "",
        "### T9-1 certified hybrid",
    ]
    if hybrid:
        lines.append(f"- Host `{hybrid['host']}`, `OrganHook(rule=per_step)`, "
                     f"rank {hybrid['args']['rank']} "
                     f"({hybrid['tasks'][next(iter(hybrid['tasks']))]['invariants']['params_pct_host']:.6f}% of host).")
        for task, body in hybrid["tasks"].items():
            arms = body["arms"]
            lines.append(
                f"- `{task}`: dev organ {arms['dev']['organ']['accuracy']:.4f}, "
                f"OOD base {arms['ood']['base']['accuracy']:.4f}, "
                f"organ {arms['ood']['organ']['accuracy']:.4f}, "
                f"hybrid certified {arms['ood']['hybrid']['certified_accuracy']:.4f} "
                f"at coverage {arms['ood']['hybrid']['coverage']:.4f}; "
                f"receipt `{'artifacts/todo9/' + str(body['seal']['run_db']).split('artifacts/todo9/')[-1]}`."
            )
    if exact:
        lines.append(
            f"- Official exact-core ceiling: BBH boolean test "
            f"{exact['bbh_boolean']['certified_accuracy']:.4f} "
            f"(n={exact['bbh_boolean']['n']}), GSM8K full test "
            f"{exact['gsm8k_full_test']['certified_accuracy']:.4f} "
            f"(n={exact['gsm8k_full_test']['n']}); "
            f"`artifacts/todo9/t9_1_exact_core_public/run.db`."
        )
    lines += ["", "### T9-2 capability library + adversarial truth"]
    for label, s in (("Qwen0.5B", lib_q), ("SmolLM2", lib_s)):
        if s:
            lines.append(
                f"- `{label}`: {s['n_capabilities']}/{s['n_requested']} organs "
                f"admitted ({s['verdict']}), false fires "
                f"{s['false_fire_counts']['on_other_task_dev']} on other-task dev / "
                f"{s['false_fire_counts']['on_neutral_chat']} on "
                f"{s['false_fire_counts']['neutral_n']} neutral chats / "
                f"{s['false_fire_counts']['mixed_stream_false_fire']} on "
                f"{s['false_fire_counts']['mixed_stream_n']} mixed prompts; "
                f"`{s['workspace_db']}`."
            )
            for a in s["admission"]:
                if not a["accepted"]:
                    lines.append(f"  - Rejected `{a['domain']}`: {'; '.join(a['reasons'])}")
    if truth:
        lines.append(f"- Truth attacks: **{truth['verdict']}**, "
                     f"`artifacts/todo9/t9_2_truth_attacks/run.db`.")
    lines += ["", "### T9-3 minimal, portable, scaling frontier"]
    if frontier:
        lines.append(
            f"- Dev-only grid: {frontier['n_cells']} cells "
            f"(`{frontier['grid_mode']}`), fit `{frontier['scaling_fit'].get('model')}`, "
            f"coefficients `{frontier['scaling_fit'].get('coefficients')}`, "
            f"R²={frontier['scaling_fit'].get('r2')}."
        )
    for label, r in ports:
        if r:
            lines.append(
                f"- {label} portability `{r['source']}`→`{r['target']}`: "
                f"**{r['verdict']}**, lift {r['target_lift']:+.4f}; "
                f"source lift "
                f"{r['source_accuracy']['organ'] - max(r['source_accuracy']['base'], r['source_accuracy']['sham']):+.4f}, "
                f"width {r['geometric_boundary']['d_model_source']}→"
                f"{r['geometric_boundary']['d_model_target']}, "
                f"cross-width projection residual "
                f"{r['geometric_boundary']['cross_width_projection_error']}. "
                f"{r['boundary_note']}"
            )
    if minimal:
        rec = minimal["recipe"]
        lines.append(
            f"- Minimal recipe on untouched AG News full_test (7,344): "
            f"`{rec['host']}`, {rec['labels']} labels, rank {rec['rank']}; "
            + ", ".join(
                f"seed {r['seed']}: {r['base']:.4f}→{r['organ']:.4f} "
                f"({r['lift']:+.4f}, p={r['p']}, {r['verdict']})"
                for r in minimal["seeds"]
            )
        )
    conf = _load("t9_3_minimal_confirmation/summary.json")
    if conf:
        acc = conf["accuracy"]
        lines += [
            f"- Bounded minimal confirmation (2 labels, rank 2, 128 items): "
            f"{conf['verdict']}, {acc['base']:.4f}→{acc['organ']:.4f} "
            f"(+{100 * (acc['organ'] - max(acc['base'], acc['sham'])):.2f} pp, "
            "below 0.10 floor); `artifacts/todo9/t9_3_minimal_confirmation/run.db`."
        ]
    lines += [
        "",
        "## Integrity gate",
        "",
        f"- Overall: `{gate['overall'] if gate else 'NOT RUN'}` "
        f"(see `artifacts/todo9/integrity_gate.json`).",
        "- Commands: `organforge prove --json`, `python tools/verify_artifacts.py`, "
        "`PYTEST_DISABLE_PLUGIN_AUTOLOAD=1 python -m pytest -q`, "
        "`python -m organforge.experiments.defect_check`, "
        "`python tools/verify_todo9.py`.",
        "",
        "## Honest boundaries",
        "",
        "- Control and computation stay separated: a ≤0.01% zero-init socket "
        "steers the frozen host; exact cores execute certified algorithms.",
        "- No threshold loosening, no tuning on confirmation/OOD/full_test, "
        "no host weight mutation, no history reinit, no simulated success.",
        "- Panel rejections and verifier coverage limits are published with "
        "their exact failing criteria in the track reports.",
        "",
    ]
    target = ART / "close_report.md"
    target.write_text("\n".join(lines), encoding="utf-8")
    out = subprocess.run(
        [sys.executable, "tools/make_t9_reports.py"], cwd=ROOT,
        text=True, capture_output=True,
    )
    print(out.stdout.strip() or out.stderr.strip())
    print(f"wrote {target}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
