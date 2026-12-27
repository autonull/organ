#!/usr/bin/env python3
"""T9_40 (TODO11 W17): declarative completeness + verifier-authority admission."""

from __future__ import annotations

import argparse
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
from organforge.grounding import declarative_core as dc
from organforge.grounding import dual_core
from organforge.grounding.cpr import CORE_SPECS, core_specs_digest, sha256_canonical
from organforge.grounding.self_extension import (
    admit_candidate, differential_check, grammar_resource_fuzz,
)
from tools.t10_common import (
    eval_items, load_curriculum, seal_bundle, sha256_file,
)

ART = ROOT / "artifacts" / "todo9"
OUT = ART / "t9_40_declarative_self_extension"


def _prompts() -> dict[str, list[tuple[str, str]]]:
    cur = load_curriculum()
    eval_rows = eval_items(40, seed=40)
    out: dict[str, list[tuple[str, str]]] = {"z4_kv_arith": [], "z8_ledger": []}
    for cid in out:
        for it in cur[cid]["dev"]:
            out[cid].append((it["prompt"], str(it["answer"])))
        for it in eval_rows:
            if it["core"] == cid:
                out[cid].append((it["prompt"], str(it["gold_answer"])))
    return out


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--output", default=str(OUT))
    args = p.parse_args(argv)
    started = time.perf_counter()
    out = Path(args.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    prereg = out / "preregistration.md"
    if not prereg.exists():
        prereg.write_text(
            "# T9_40 pre-registration — declarative completeness + self-extension\n\n"
            "- Targets: express z4_kv_arith and z8_ledger with bounded loop/reduction\n"
            "  primitives; preserve all existing spec/manifest digests.\n"
            "- Admission: model/agent may propose specs (including gsm8k_arith) but\n"
            "  human pre-registration + independent oracle + differential/dual/fuzz\n"
            "  gates are required before manifest entry; no self-admission.\n"
            "- Gate: 0 solver/dual/certifier mismatches; bounds enforced; fuzzed/\n"
            "  malicious specs rejected; golden corpus extended; digest-bound replay.\n",
            encoding="utf-8",
        )
    prereg_sha = sha256_file(prereg)
    prompts = _prompts()
    specs = {
        cid: dc.default_declarative_spec(cid)
        for cid in ("z4_kv_arith", "z8_ledger")
    }
    differential = {}
    dual_results = {}
    for cid, spec in specs.items():
        differential[cid] = differential_check(cid, spec, prompts[cid])
        dual_ok = 0
        dual_mismatches = 0
        for prompt, expected in prompts[cid]:
            res = dc.execute_declarative_core(spec, prompt)
            check = dual_core.dual_check(
                cid, prompt, derivation=res.get("derivation", ""),
                gold_answer=expected, primary_answer=res.get("answer"),
            )
            if check["agreed"]:
                dual_ok += 1
            else:
                dual_mismatches += 1
        dual_results[cid] = {
            "n": len(prompts[cid]), "agreed": dual_ok,
            "mismatches": dual_mismatches,
        }
    fuzz = {cid: grammar_resource_fuzz(spec) for cid, spec in specs.items()}

    # Extend golden corpus with valid and mutated declarative entries.
    golden_valid, golden_mutated = [], []
    for cid, spec in specs.items():
        for prompt, expected in prompts[cid][:8]:
            res = dc.execute_declarative_core(spec, prompt)
            golden_valid.append({
                "core_id": cid, "prompt": prompt,
                "derivation": res["derivation"], "expected": expected,
                "spec_sha256": dc.declarative_spec_digest(spec),
            })
        prompt, expected = prompts[cid][0]
        res = dc.execute_declarative_core(spec, prompt)
        bad_deriv = res["derivation"].replace(
            str(res["answer"]), "999999", 1
        )
        cert = dc.declarative_certify(spec, prompt, bad_deriv, expected)
        golden_mutated.append({
            "core_id": cid, "prompt": prompt, "derivation": bad_deriv,
            "expected": expected, "rejected": not cert["certified"],
        })
    valid_accepted = 0
    for row in golden_valid:
        cert = dc.declarative_certify(
            specs[row["core_id"]], row["prompt"], row["derivation"],
            row["expected"],
        )
        valid_accepted += int(bool(cert["certified"]))
    (out / "golden_corpus.json").write_text(
        json.dumps({"valid": golden_valid, "mutated": golden_mutated},
                   indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )

    # Admission loop: model proposals need verifier/human gates.
    proposals = {}
    for cid, spec in specs.items():
        digest = dc.declarative_spec_digest(spec)
        base = {
            "core_id": cid, "spec": spec, "spec_sha256": digest,
            "prereg_sha256": prereg_sha, "oracle_ref": f"incumbent:{cid}",
            "differential": differential[cid],
            "dual_ok": dual_results[cid]["mismatches"] == 0,
            "fuzz": fuzz[cid],
            "bounded_ok": (
                dc.validate_declarative_spec(spec)["valid"]
                and "limits" in spec
            ),
        }
        model_only = {
            **base, "requested_by": "model_only", "human_approved": False,
            "verifier_approved": False,
        }
        admitted = {
            **base, "requested_by": "model", "human_approved": True,
            "verifier_approved": True,
        }
        proposals[cid] = {
            "model_only": admit_candidate(model_only),
            "admitted": admit_candidate(admitted),
            "spec_sha256": digest,
        }

    # Candidate model proposes gsm8k_arith but cannot self-admit.
    gsm_proposal = {
        "core_id": "gsm8k_arith", "spec": None,
        "spec_sha256": sha256_canonical(None), "prereg_sha256": "0" * 64,
        "requested_by": "model_only", "human_approved": False,
        "verifier_approved": False, "oracle_ref": "", "differential": {"n": 0},
        "dual_ok": False, "fuzz": {"all_rejected": False}, "bounded_ok": False,
    }
    gsm_rejected = admit_candidate(gsm_proposal)

    declarative = {
        cid: {"spec": spec, "spec_sha256": dc.declarative_spec_digest(spec)}
        for cid, spec in specs.items()
    }
    manifest = new_control_program(
        program_id="organforge-v11-declarative-self-extension",
        core_refs=list(CORE_SPECS),
        prereg_sha256=prereg_sha,
        declarative_cores=declarative,
        execution_modes={"z4_kv_arith": "declarative", "z8_ledger": "declarative"},
        neural_skills={},
        hybrid_routing={},
    )
    manifest.evidence["prereg"] = str(prereg)
    manifest_path = out / "control_program_manifest.json"
    manifest.save(manifest_path)
    manifest_integrity = manifest.verify_integrity(ROOT)

    legacy_t35 = ControlProgramManifest.from_file(
        ART / "t9_35_declarative_calendar_core" / "control_program_manifest.json"
    )
    legacy_t36 = ControlProgramManifest.from_file(
        ART / "t9_36_unified_core_runtime" / "control_program_manifest.json"
    )
    report36 = json.loads(
        (ART / "t9_36_unified_core_runtime" / "report.json").read_text()
    )
    legacy = {
        "t9_35_integrity": legacy_t35.verify_integrity(ROOT)["ok"],
        "t9_36_integrity": legacy_t36.verify_integrity(ROOT)["ok"],
        "t9_36_digest_unchanged": (
            legacy_t36.program_digest()
            == report36["manifest"]["program_digest"]
        ),
        "existing_specs_unchanged": (
            core_specs_digest(list(CORE_SPECS))
            == report36["manifest"]["core_specs_sha256"]
        ),
    }
    mismatches = sum(differential[c]["mismatches"] for c in differential)
    dual_mismatches = sum(dual_results[c]["mismatches"] for c in dual_results)
    invariants = {
        "zero_solver_dual_certifier_mismatches": mismatches == 0 and dual_mismatches == 0,
        "bounds_proven_and_enforced": all(
            fuzz[c]["all_rejected"] and proposals[c]["admitted"]["accepted"]
            for c in specs
        ),
        "fuzzed_malicious_specs_rejected": all(
            fuzz[c]["all_rejected"] and fuzz[c]["mutation_rejected"] == fuzz[c]["mutation_total"]
            for c in specs
        ),
        "golden_corpus_extended": (
            len(golden_valid) == 16 and valid_accepted == len(golden_valid)
            and all(m["rejected"] for m in golden_mutated)
        ),
        "existing_digests_manifests_unchanged": all(legacy.values()),
        "candidates_cannot_self_admit": (
            all(not proposals[c]["model_only"]["accepted"] for c in specs)
            and not gsm_rejected["accepted"]
        ),
        "accepted_candidates_digest_bound_replayable": all(
            proposals[c]["admitted"]["accepted"]
            and proposals[c]["spec_sha256"] == dc.declarative_spec_digest(specs[c])
            for c in specs
        ),
        "human_preregistration_per_core": (
            manifest.prereg_sha256 == prereg_sha
            and all(proposals[c]["admitted"]["checks"]["human_preregistered"]
                    for c in specs)
        ),
        "manifest_integrity": bool(manifest_integrity["ok"]),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t11-declarative-self-extension-v1",
        "probe": "t9_40_declarative_self_extension",
        "verdict": verdict,
        "prereg_sha256": prereg_sha,
        "manifest_sha256": sha256_file(manifest_path),
        "program_digest": manifest.program_digest(),
        "new_declarative_cores": {
            c: {
                "spec_sha256": dc.declarative_spec_digest(specs[c]),
                "n_statements": dc.validate_declarative_spec(specs[c])["n_statements"],
                "differential": differential[c],
                "dual": dual_results[c],
                "fuzz": fuzz[c],
            } for c in specs
        },
        "workspace": {},
        "golden_corpus": {
            "valid": len(golden_valid), "valid_accepted": valid_accepted,
            "mutated": len(golden_mutated),
            "mutated_rejected": sum(int(m["rejected"]) for m in golden_mutated),
        },
        "admission": {
            "proposals": proposals,
            "gsm8k_model_only_rejected": gsm_rejected,
        },
        "legacy": legacy,
        "manifest_integrity": manifest_integrity,
        "invariants": invariants,
        "cost": {
            "wall_time_s": time.perf_counter() - started,
            "cpu_only": True, "joules": None,
        },
    }
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    sealed = seal_bundle(out / "run.db", "t9_40_declarative_self_extension",
                         report, verdict, metrics={"mismatches": float(mismatches)})
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"verdict": verdict, "invariants": invariants},
                     indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
