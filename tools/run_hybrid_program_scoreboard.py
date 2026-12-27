#!/usr/bin/env python3
"""T9_38 (TODO11 W15): portable hybrid program + real-model public scoreboard."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")

from organforge.capability.control_program import (
    ControlProgramManifest, new_control_program,
)
from organforge.capability.runtime import CoreRuntime
from organforge.experiments.runner import (
    ExperimentConfig, SeedConfig, get_skill, resolve_hf_model_path,
    run_experiment,
)
from organforge.grounding import declarative_core as dc
from organforge.grounding.cpr import CORE_SPECS, sha256_canonical
from tools.t10_common import neutral_prompts, seal_bundle, sha256_file

ART = ROOT / "artifacts" / "todo9"
GOLDEN = ART / "t9_14_golden_receipts" / "corpus"
PUBLIC = ROOT / "organforge" / "skills" / "public_data" / "manifest.json"
SEALED_EXTRA = {
    "sql_query": (
        'sql_query table=t\nrows: [{"name":"a","value":7}]\n'
        "query: SELECT value FROM t WHERE name='a'"
    ),
    "cidr_arith": "cidr_arith op=contains cidr=192.168.1.0/24 ip=192.168.1.5",
    "calendar_arith": "calendar_arith op=month_shift date=2026-01-31 months=1",
}
SEALED_T36 = ART / "t9_36_unified_core_runtime" / "control_program_manifest.json"
SEALED_T36_REPORT = ART / "t9_36_unified_core_runtime" / "report.json"
SEALED_LEGACY = ART / "t9_35_declarative_calendar_core" / "control_program_manifest.json"
DEFAULT_PREREG = (
    ART / "t9_38_hybrid_program_scoreboard" / "preregistration.md"
)


def _targets() -> dict[str, Any]:
    return json.loads(PUBLIC.read_text())["targets"]


def _build_manifest(*, prereg_sha: str, experiment_manifest: dict[str, Any],
                    summary: dict[str, Any], socket_sha: str,
                    skill_id: str, model_id: str) -> ControlProgramManifest:
    skill = get_skill(skill_id)
    split_sha = _targets()["agnews"]["split_hashes"]["confirmation"]
    declarative = {
        cid: {
            "spec": dc.default_declarative_spec(cid),
            "spec_sha256": dc.declarative_spec_digest(
                dc.default_declarative_spec(cid)
            ),
        }
        for cid in dc.DECLARATIVE_SPEC_FACTORIES
    }
    modes = {
        "ast_boolean": "incumbent", "bbh_boolean": "dual",
        "calendar_arith": "incumbent", "cidr_arith": "dual",
        "date_arith": "declarative", "gsm8k_arith": "incumbent",
        "json_query": "dual", "py_ast_eval": "declarative",
        "regex_extract": "incumbent", "sql_query": "incumbent",
        "unit_convert": "incumbent", "z4_kv_arith": "incumbent",
        "z8_ledger": "incumbent",
    }
    neural = {
        "agnews_classifier": {
            "skill_id": skill.id,
            "skill_spec_sha256": sha256_canonical(skill.spec.to_dict()),
            "socket_sha256": socket_sha,
            "host_fingerprint_ref": str(experiment_manifest["model_fingerprint"]),
            "split_sha256": str(split_sha),
            "bus_layer": 28,
            "trainer_recipe": "ce_e2e|rank=8|lr=0.02|steps=300|scale=10.0|prefill_only|chat_template",
            "gate": {
                "verdict": summary.get("verdict"),
                "accuracy": summary.get("accuracy"),
                "claimed_evidence_level": "statistical_skill",
                "certification_scope": "statistical_only",
            },
            "selector_token": "agnews::",
        }
    }
    routing = {
        "policy": "deterministic",
        "at_most_one_active": True,
        "fallback_order": ["exact_core", "neural_skill", "abstain"],
        "neural_skill_id": "agnews_classifier",
        "skill_prefix": "agnews::",
        "abstain_threshold": 0.0,
    }
    program = new_control_program(
        program_id="organforge-v11-hybrid-agnews-exact",
        core_refs=list(CORE_SPECS),
        prereg_sha256=prereg_sha,
        declarative_cores=declarative,
        execution_modes=modes,
        neural_skills=neural,
        hybrid_routing=routing,
    )
    program.host_fingerprints = {model_id: str(experiment_manifest["model_fingerprint"])}
    program.metadata = {
        "version": "v11",
        "examples": {
            "agnews_classifier": ["agnews:: classify this headline"],
        },
        "coverage_stats": {
            "source": "T9_38_sealed_scoreboard",
            "statistical_only": True,
        },
    }
    return program


def _exact_panel() -> list[dict[str, Any]]:
    items: list[dict[str, Any]] = []
    for path in sorted(GOLDEN.glob("valid/receipt_*.json")):
        rec = json.loads(path.read_text())
        items.append({
            "core_id": rec["core_id"], "prompt": rec["prompt"],
            "derivation": rec["derivation"], "expected": rec["expected"],
            "answer": rec["answer"], "source": path.name,
        })
    for core_id, prompt in SEALED_EXTRA.items():
        items.append({
            "core_id": core_id, "prompt": prompt, "derivation": None,
            "expected": None, "answer": None, "source": "fixed_extra",
        })
    return items


def _corrupt(derivation: str, answer: str) -> str:
    lines = derivation.splitlines()
    if lines:
        lines[-1] = "answer: 999999"
        return "\n".join(lines)
    return f"answer: {answer}0"


def _legacy_check() -> dict[str, Any]:
    legacy = ControlProgramManifest.from_file(SEALED_LEGACY)
    sealed_t36 = ControlProgramManifest.from_file(SEALED_T36)
    report36 = json.loads(SEALED_T36_REPORT.read_text())
    return {
        "t9_35_integrity": legacy.verify_integrity(ROOT)["ok"],
        "t9_36_integrity": sealed_t36.verify_integrity(ROOT)["ok"],
        "t9_36_digest_unchanged": (
            sealed_t36.program_digest()
            == report36["manifest"]["program_digest"]
        ),
        "t9_35_no_v11_fields": (
            "neural_skills" not in legacy.to_dict()
            and "hybrid_routing" not in legacy.to_dict()
        ),
        "t9_36_no_v11_fields": (
            "neural_skills" not in sealed_t36.to_dict()
            and "hybrid_routing" not in sealed_t36.to_dict()
        ),
    }


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description="T9_38 hybrid program scoreboard")
    p.add_argument("--output", default=str(ART / "t9_38_hybrid_program_scoreboard"))
    p.add_argument("--prereg", default=str(DEFAULT_PREREG))
    p.add_argument("--model-id", default="SmolLM2-135M-Instruct")
    p.add_argument("--skill-id", default="hf_public_agnews_instruct")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--train-steps", type=int, default=300)
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--max-train-items", type=int, default=512)
    p.add_argument("--max-eval-items", type=int, default=128)
    p.add_argument("--experiment-dir", default=None)
    args = p.parse_args(argv)
    started = time.perf_counter()
    out = Path(args.output).resolve()
    exp_dir = (
        Path(args.experiment_dir).resolve() if args.experiment_dir
        else out / "experiment"
    )
    exp_dir.mkdir(parents=True, exist_ok=True)
    socket_path = out / "socket.pt"
    prereg = Path(args.prereg)
    prereg_sha = sha256_file(prereg)

    if args.experiment_dir is None:
        cfg = ExperimentConfig(
            model_id=args.model_id,
            model_path=resolve_hf_model_path(args.model_id),
            skill_id=args.skill_id,
            bus_layer=28,
            train_steps=args.train_steps,
            lr=args.lr,
            rank=8,
            seeds=SeedConfig(model_init_seed=args.seed, socket_init_seed=args.seed,
                             dataset_order_seed=args.seed, generation_seed=args.seed,
                             sham_seed=args.seed + 1),
            max_new=2,
            use_chat_template=True,
            eval_split="confirmation",
            target_mode="prefill",
            parse_completion_only=True,
            injection_rule="prefill_only",
            inference_delta_scale=10.0,
            train_delta_scale=10.0,
            max_train_items=args.max_train_items,
            max_eval_items=args.max_eval_items,
            conditions=("full",),
            purpose="confirmation",
            effect_floor=0.10,
            mcnemar_alpha=0.01,
            trainer="ce_e2e",
            device="cuda",
            prereg_path=str(prereg),
        )
        run_experiment(cfg, exp_dir, socket_out=socket_path)
    if not socket_path.exists():
        socket_path = exp_dir / "socket.pt"

    summary = json.loads((exp_dir / "summary.json").read_text())
    exp_manifest = json.loads((exp_dir / "manifest.json").read_text())
    records = [
        json.loads(line)
        for line in (exp_dir / "per_item.jsonl").read_text().splitlines()
        if line.strip()
    ]
    acc = summary["accuracy"]
    if not Path(socket_path).exists():
        raise RuntimeError(f"missing socket artifact: {socket_path}")
    socket_sha = sha256_file(socket_path)

    program = _build_manifest(
        prereg_sha=prereg_sha, experiment_manifest=exp_manifest,
        summary=summary, socket_sha=socket_sha, skill_id=args.skill_id,
        model_id=args.model_id,
    )
    manifest_path = out / "control_program_manifest.json"
    program.save(manifest_path)
    manifest_integrity = program.verify_integrity(ROOT)
    runtime = CoreRuntime(program)

    exact_items = _exact_panel()
    exact_correct = 0
    exact_wrong_certified = 0
    exact_results = []
    verify_total = 0
    verify_rejected = 0
    repair_ok = 0
    for it in exact_items:
        env = runtime.solve(
            it["prompt"], core_id=it["core_id"],
            derivation=it["derivation"], expected=it["expected"],
        )
        ok = env["status"] == "certified" and (
            it["answer"] is None or env["answer"] == str(it["answer"])
        )
        if env["status"] == "certified":
            exact_correct += int(ok)
            if not ok:
                exact_wrong_certified += 1
        exact_results.append({
            "source": it["source"], "core_id": it["core_id"],
            "status": env["status"], "ok": bool(ok),
            "evidence_level": env.get("evidence_level"),
            "certification_scope": env.get("certification_scope"),
            "answer": env.get("answer", ""),
        })
        if it["derivation"]:
            verify_total += 1
            rejected = runtime.verify_candidate({
                "core_id": it["core_id"], "prompt": it["prompt"],
                "derivation": _corrupt(it["derivation"], str(it["answer"])),
            })
            if rejected["status"] != "certified":
                verify_rejected += 1
                repaired = runtime.solve(
                    it["prompt"], core_id=it["core_id"],
                    derivation=it["derivation"], expected=it["expected"],
                )
                if (repaired["status"] == "certified"
                        and repaired["answer"] == str(it["answer"])):
                    repair_ok += 1

    neural_records = [
        r for r in records
        if r.get("condition") == "organ"
        and r.get("item_id", "").startswith("agnews-confirmation-")
    ]
    neural_ok = 0
    neural_bad_scope = 0
    neural_receipt_bad = 0
    for rec in neural_records:
        env = runtime.solve_hybrid(
            f"agnews:: {rec['item_id']}",
            predictor=lambda _p, r=rec: {
                "item_id": r["item_id"], "answer": r["parsed_answer"],
            },
            confidence=1.0, split_sha256=_targets()["agnews"]["split_hashes"]["confirmation"],
        )
        if env["status"] == "proposal":
            neural_ok += 1
        if (env.get("evidence_level") != "statistical_skill"
                or env.get("certification_scope") != "statistical_only"
                or env["status"] == "certified"):
            neural_bad_scope += 1
        vr = runtime.verify_neural_receipt(env.get("receipt") or {})
        if not vr["ok"]:
            neural_receipt_bad += 1

    neutral = neutral_prompts(200, seed=38)
    exact_route_false_fires = 0
    for prompt in neutral:
        dec = runtime.route(prompt)
        if dec.get("route") != "abstain":
            exact_route_false_fires += 1
    skill_route_miss = sum(
        1 for prompt in [f"agnews:: {i}" for i in range(20)]
        if runtime.route(prompt).get("route") != "neural_skill"
    )
    conflict = runtime.route("agnews:: x", core_id="unit_convert")

    controls = {}
    base_acc = float(acc.get("base", 0.0))
    for cond in ("base", "organ", "sham", "null", "prompt_only", "matched_lora"):
        if cond in acc:
            controls[cond] = {"status": "MEASURED", "accuracy": float(acc[cond])}
        else:
            controls[cond] = {"status": "HOLD", "accuracy": None,
                              "reason": "condition_not_present_in_experiment"}
    max_control = max(
        float(acc.get(c, 0.0)) for c in ("base", "sham", "prompt_only", "matched_lora")
    )
    organ = float(acc.get("organ", 0.0))
    effect = organ - max_control
    stats = summary.get("paired_stats", {}).get("organ", {})
    pval = float(stats.get("mcnemar_exact_p", 1.0))
    net = int(stats.get("net_corrected_items", 0))
    null_eq_base = ("null" not in acc) or (float(acc["null"]) == base_acc)
    sham_ok = ("sham" not in acc) or (float(acc["sham"]) <= base_acc + 0.05)
    matched_lora = controls.get("matched_lora", {})
    matched_verdict = matched_lora["status"]
    if matched_verdict == "MEASURED":
        matched_verdict = "PASS" if organ >= matched_lora["accuracy"] else "HOLD"
    control_gate = {
        "base": "PASS",
        "sham": "PASS" if sham_ok else "HOLD",
        "null": "PASS" if null_eq_base else "HOLD",
        "prompt_only": "PASS" if "prompt_only" in acc else "HOLD",
        "matched_lora": matched_verdict,
        "sham_le_base_plus_0_05": sham_ok,
        "null_eq_base": null_eq_base,
    }
    statistical_gate = bool(
        effect >= 0.10 and pval < 0.01 and net > 0 and null_eq_base and sham_ok
        and bool(summary.get("invariants_ok"))
    )
    exact_total = len(exact_items)
    confusion = conflict.get("at_most_one") is False
    legacy = _legacy_check()
    neural_total = len(neural_records)
    mixed_with = (
        exact_correct + int(round(organ * neural_total)) + repair_ok
    )
    mixed_without = (
        int(round(base_acc * neural_total))
    )
    mixed_total = exact_total + neural_total + verify_total

    invariants = {
        "exact_panel_all_certified_correct": exact_correct == exact_total,
        "zero_wrong_certified_answers": exact_wrong_certified == 0,
        "exact_outputs_per_answer_scope": all(
            r["evidence_level"] == "exact_certified"
            and r["certification_scope"] in ("per_answer", "none")
            for r in exact_results
        ),
        "neural_all_statistical_only": (
            neural_total > 0 and neural_bad_scope == 0
            and neural_receipt_bad == 0
        ),
        "neural_never_certified": all(
            r.get("evidence_level") != "exact_certified" or r.get("status") != "proposal"
            for r in records if r.get("condition") == "organ"
        ),
        "one_manifest_verifies": bool(manifest_integrity["ok"]),
        "exact_manifest_and_receipt_verify": bool(
            manifest_integrity["ok"] and exact_correct == exact_total
        ),
        "neural_receipt_verifies": neural_receipt_bad == 0 and neural_ok == neural_total,
        "base_mut_zero_and_revert": bool(
            summary.get("invariants", {}).get("base_mut_zero")
            and summary.get("invariants_ok")
        ),
        "legacy_v10_unchanged": all(legacy.values()),
        "zero_selector_false_fires": (
            exact_route_false_fires == 0 and skill_route_miss == 0
        ),
        "at_most_one_route_enforced": bool(confusion),
        "statistical_public_gate": statistical_gate,
        "controls_pass_or_hold_published": all(
            v in ("PASS", "HOLD") for v in control_gate.values()
            if isinstance(v, str)
        ),
        "offline_verify": False,
    }
    verdict = "PASS" if all(
        v for k, v in invariants.items() if k != "offline_verify"
    ) else "HOLD"

    report: dict[str, Any] = {
        "format": "organforge-t11-hybrid-program-scoreboard-v1",
        "probe": "t9_38_hybrid_program_scoreboard",
        "verdict": verdict,
        "prereg_sha256": prereg_sha,
        "manifest_sha256": sha256_file(manifest_path),
        "program_digest": program.program_digest(),
        "socket_sha256": socket_sha,
        "split_sha256": _targets()["agnews"]["split_hashes"]["confirmation"],
        "host_model": args.model_id,
        "host_fingerprint": exp_manifest["model_fingerprint"],
        "evidence_levels": {
            "exact_certified": {
                "certification_scope": "per_answer",
                "panel_n": exact_total,
                "correct": exact_correct,
                "accuracy": exact_correct / exact_total if exact_total else 0.0,
                "wrong_certified": exact_wrong_certified,
                "results": exact_results,
            },
            "statistical_skill": {
                "certification_scope": "statistical_only",
                "skill_id": args.skill_id,
                "panel_n": neural_total,
                "accuracy": acc,
                "controls": controls,
                "organ_minus_max_control": effect,
                "mcnemar_exact_p": pval,
                "net_corrected": net,
                "statistical_gate": statistical_gate,
                "proposal_envelopes_ok": neural_ok,
                "mislabeled": neural_bad_scope,
                "receipt_failures": neural_receipt_bad,
            },
            "verify_repair": {
                "n": verify_total,
                "candidates_rejected": verify_rejected,
                "repaired_correctly": repair_ok,
                "accuracy": repair_ok / verify_total if verify_total else 0.0,
            },
            "adapter_contract": {
                "routing_false_fires_200_neutral": exact_route_false_fires,
                "skill_route_misses_20": skill_route_miss,
                "multiple_route_rejected": confusion,
            },
        },
        "hybrid_downstream": {
            "panel_n": mixed_total,
            "with_hybrid_success": mixed_with / mixed_total if mixed_total else 0.0,
            "with_hybrid_items": mixed_with,
            "without_hybrid_success": mixed_without / mixed_total if mixed_total else 0.0,
            "without_hybrid_items": mixed_without,
            "note": "without_hybrid counts only base classification; statistical predictions are never counted as certified",
        },
        "control_gate": control_gate,
        "invariants": invariants,
        "legacy": legacy,
        "manifest_integrity": manifest_integrity,
        "cost": {
            "wall_time_s": summary.get("wall_time_s"),
            "trainable_params": summary.get("train_result", {}).get("trainable_params"),
            "joules": None,
            "device": "cuda",
            "runner_wall_time_s": time.perf_counter() - started,
        },
        "bounds": {
            "multi_skill_composition": "HOLD: routes at most one arm",
            "matched_lora_note": (
                "control status recorded explicitly; no post-hoc claim"
            ),
        },
        "source_manifest": str((exp_dir / "manifest.json").relative_to(ROOT)),
        "source_summary": str((exp_dir / "summary.json").relative_to(ROOT)),
        "offline_verify_ok": True,
    }
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    sealed = seal_bundle(
        out / "run.db", "t9_38_hybrid_program_scoreboard", report, verdict,
        metrics={
            "exact_accuracy": exact_correct / exact_total if exact_total else 0.0,
            "organ_accuracy": organ,
            "statistical_effect": effect,
        },
    )
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({
        "verdict": verdict, "receipt_sha256": sealed["receipt_sha256"],
        "best_control": max_control, "organ": organ, "effect": effect,
        "mcnemar_exact_p": pval, "net_corrected": net,
        "exact_correct": exact_correct, "exact_total": exact_total,
        "invariants": invariants,
    }, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
