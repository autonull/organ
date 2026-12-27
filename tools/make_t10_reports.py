#!/usr/bin/env python3
"""Generate TODO10 markdown reports from sealed JSON evidence."""

from __future__ import annotations

import json
from pathlib import Path

from organforge.capability.control_program import ControlProgramManifest

ROOT = Path(__file__).resolve().parents[1]
ART = ROOT / "artifacts" / "todo9"


def _load(rel: str) -> dict:
    return json.loads((ART / rel).read_text(encoding="utf-8"))


def _table(rows: list[tuple[str, object]]) -> str:
    return "\n| field | value |\n|---|---|\n" + "\n".join(
        f"| {k} | {v} |" for k, v in rows
    )


def cpr_report() -> None:
    d = _load("t9_5_cpr/report.json")
    program = ControlProgramManifest.from_file(
        ART / "t9_5_cpr" / "control_program_manifest.json"
    )
    cov, ff = d["coverage"], d["false_fires"]
    abl = d["ablation_n_sockets"]
    text = f"""# TODO10 P0 — Certified Program Router (CPR): {d['verdict']}

Sealed evidence: `artifacts/todo9/t9_5_cpr/workspace/db.sqlite`
(receipt `{d['receipt_sha256']}`, `organforge verify` OK). Program manifest:
`artifacts/todo9/t9_5_cpr/control_program_manifest.json`, `program_digest={program.program_digest()}`.

## Claim and mechanism
One rank-8 zero-init socket (`{d['controller']['params']}` params,
`{d['controller']['param_fraction']:.6%}` of the host), trained with `ce_e2e`
`target_mode=first_token` on `{d['controller']['n_calibration']}` dev-only
calibration labels (≤256), emits one selector token (`A..E` → 5 exact cores,
`Q` → `QUIET_HOST`). Exact cores compute and certify; the socket never emits
an algorithm.

## Sealed metrics
{_table([
    ("verified_coverage", cov["verified_coverage"]),
    ("verified_covered / n_core", f"{cov['verified_covered']} / {cov['n_core']}"),
    ("accuracy_on_covered", cov["accuracy_on_covered"]),
    ("selector_hits", cov["selector_hits"]),
    ("unverified_delegations (abstained)", cov["unverified_delegations"]),
    ("wrong_certified_answers", cov["wrong_certified_answers"]),
    ("false_fire_on_neutral (N=200)", ff["false_fire_on_neutral"]),
    ("mixed_false_fires (N=200)", ff["mixed_false_fires"]),
    ("mixed_core_misroutes (selector-level)", ff["mixed_core_misroutes"]),
    ("route_steal_max_drop", ff["route_steal_max_drop"]),
    ("interference_panel_accepted", d["interference_panel"]["accepted"]),
    ("ablation competing sockets admitted", f"{abl['n_admitted']} / {abl['n_competing_sockets']}"),
    ("ablation total calibration", abl["n_calibration_total"]),
    ("host", f"{d['host']} L{d['bus_layer']}"),
    ("host_fingerprint", d["host_fingerprint"]),
    ("wall_time_s", d["wall_time_s"]),
])}

## Core table
| core | selector | core_spec_sha256 | certified / n | certified accuracy |
|---|---|---|---|---|
""" + "\n".join(
        f"| {c} | {v['selector']} | `{v['core_spec_sha256'][:16]}…` | "
        f"{v['covered']} / {v['n']} | {v['certified_accuracy']:.3f} |"
        for c, v in d["cores"].items()
    ) + f"""

## Ablation and boundaries
- N separately mounted sockets at the same calibration budget
  ({abl['n_calibration_total']} labels total): **{abl['n_admitted']}/{abl['n_competing_sockets']}**
  admitted by the frozen `InterferencePanel`; the shared selector admits **5/5**
  exact cores. See `admission` reasons in `t9_5_cpr/report.json`.
- One GSM8K test prompt (`The great dragon, Perg...`) was routed to `B`
  (`z4_kv_arith`) instead of `E`. The routed core verifier rejected the
  derivation, so the receipt abstained (`QUIET_HOST`): 0 wrong certified
  answers, 0 false fires on neutral/mixed streams, verified coverage 0.995.
- Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_5_cpr.md").write_text(text, encoding="utf-8")


def portability_report() -> None:
    d = _load("t9_6_program_portability/summary.json")
    text = f"""# TODO10 P1 — Program portability: {d['verdict']}

Sealed evidence: `artifacts/todo9/t9_6_program_portability/run.db`
(receipt `{d['receipt_sha256']}`), per-host `workspace/db.sqlite` bundles,
bound manifest `control_program_manifest.json`
(`program_digest={d['program_digest']}`).

One host-agnostic `ControlProgramManifest` (core refs + selector map + frozen
gate + verifier + prereg hash) was mounted on **{len(d['hosts'])} frozen hosts**,
each with a fresh rank-8 socket trained on **{d['n_calibration_per_host']}**
dev-only calibration labels (≤32).

## Per-host results
| host | bus | host_fingerprint | verified coverage | selector hits | false fires | wrong certified | BaseMut=0 | revert |
|---|---|---|---|---|---|---|---|---|
""" + "\n".join(
        f"| {h} | {v['bus_layer']} | `{v['host_fingerprint'][:16]}…` | "
        f"{v['verified_coverage']:.3f} ({v['verified_covered']}/{v['n_core']}) | "
        f"{v['selector_hits']} | {v['false_fire_on_neutral']} | "
        f"{v['wrong_certified_answers']} | "
        f"{v['invariants']['base_mut_zero']} | {v['invariants']['bit_identical_revert']} |"
        for h, v in d["hosts"].items()
    ) + f"""

## Gate and exact failing criterion
- `certified_accuracy_spread_pp = {d['certified_accuracy_spread_pp']}` (gate = 0.00 pp): **FAIL**.
- Measured invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
- Host fingerprints: {_table([(h, v['host_fingerprint']) for h, v in d['hosts'].items()])}
- Kill rule applied: exact spread and host fingerprints published; no OOD
  tuning, no threshold loosening. The manifest itself verifies identically on
  all three hosts; the residual 0.5 pp is per-host selector calibration on
  32 labels (SmolLM2-360M 1.000, SmolLM2-135M-Instruct 0.995 GSM8K item,
  Qwen2.5-0.5B-Instruct 0.995 BBH item), while accuracy on covered items is
  1.000 on every host.
"""
    (ART / "t9_6_program_portability.md").write_text(text, encoding="utf-8")


def economics_report() -> None:
    d = _load("t9_7_economics/report.json")
    arms = d["arms"]
    text = f"""# TODO10 P2 — Certified-answer economics: {d['verdict']}

Sealed evidence: `artifacts/todo9/t9_7_economics/run.db`
(receipt `{d['receipt_sha256']}`), per-item `per_item.jsonl`.
Split: `{d['split']}`, `{d['n_per_task']}` items × 3 exact-core tasks =
{arms['certified_delegation']['n']} items on frozen `{d['host']}` L{d['bus_layer']}
(`{d['host_fingerprint']}`). No simulated success; `joules = null` (no energy
measurement fabricated).

| arm | wall_time_s | generated_tokens | accuracy | certified_accuracy | wall_s / certified answer | tokens / certified answer | joules |
|---|---|---|---|---|---|---|---|
| host_generation | {arms['host_generation']['wall_time_s']:.3f} | {arms['host_generation']['generated_tokens']} | {arms['host_generation']['accuracy']:.3f} | {arms['host_generation']['certified_accuracy']:.3f} | {arms['host_generation']['wall_s_per_certified_answer']} | {arms['host_generation']['tokens_per_certified_answer']} | null |
| socket_steering | {arms['socket_steering']['wall_time_s']:.3f} | {arms['socket_steering']['generated_tokens']} | {arms['socket_steering']['accuracy']:.3f} | {arms['socket_steering']['certified_accuracy']:.3f} | {arms['socket_steering']['wall_s_per_certified_answer']} | {arms['socket_steering']['tokens_per_certified_answer']} | null |
| certified_delegation | {arms['certified_delegation']['wall_time_s']:.6f} | {arms['certified_delegation']['generated_tokens']} | {arms['certified_delegation']['accuracy']:.3f} | {arms['certified_delegation']['certified_accuracy']:.3f} | {arms['certified_delegation']['wall_s_per_certified_answer']} | {arms['certified_delegation']['tokens_per_certified_answer']} | null |

- **Wall-time speedup vs host generation: {d['speedup_vs_host_generation']}×**
  (gate ≥ 10×). vs learned-socket steering: {d['speedup_vs_socket_steering']}×.
- Delegate receipts include derivation hash and core spec hash; 21,599
  derivation tokens are carried in the exact core's certificate, not generated
  by the host.
- Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_7_economics.md").write_text(text, encoding="utf-8")


def trust_report() -> None:
    d = _load("t9_8_trust/report.json")
    r = d["results"]
    sem = r["semantic_truth"]
    nat = r["receipt_native_serving"]
    text = f"""# TODO10 P3 — Semantic truth attacks + receipt-native serving: {d['verdict']}

Sealed evidence: `artifacts/todo9/t9_8_trust/run.db`
(receipt from `tools/run_truth_attacks.py`).

## Semantic truth attacks (CPU + CPR socket)
`semantic_truth`: **{sem['detected']}/{sem['attempts']} detected**
({sem['detection_rate']:.3f}), `{sem['invariant_breaches']}` invariant breaches.

| attack | attempts | detected |
|---|---|---|
""" + "\n".join(
        f"| {k} | {v['n']} | {v['caught']} |" for k, v in sem["details"].items()
    ) + f"""

Attacks: derivation replay swap, core-id substitution, receipt field tamper,
manifest digest mismatch, unauthorized core invocation via prompt injection
({sem['injection_prompts']} prompts). The injection fooled the tiny selector
on `{sem['injection_false_fires']}` prompts, but the verifier rejected **100%**
(`{sem['injection_certified_answers']}` certified unauthorized answers): the
trust boundary is the certificate, not the controller.

## Receipt-native serving
`organforge capability execute --derivation ... --receipt-out <db>` emits
`derivation_sha256`, `core_spec_sha256`, `host_fingerprint`, `manifest_sha256`,
`program_digest`, and `receipt_sha256`. Round-trip offline `organforge verify`:
fields_ok={nat['fields_ok']}, hashes_ok={nat['hashes_ok']},
offline_verify_ok={nat['offline_verify_ok']}, tamper_detected={nat['tamper_detected']}.

## Legacy truth suite
- receipt_tamper: {r['receipt_tamper']['detected']}/{r['receipt_tamper']['attempts']} detected
- manifest_tamper: {r['manifest_tamper']['detected']}/{r['manifest_tamper']['attempts']} detected
- slot_steering_and_evasion: passed={r['slot_steering_and_evasion']['passed']}
- distribution_shift_revert: passed={r['distribution_shift_revert']['passed']}
"""
    (ART / "t9_8_trust.md").write_text(text, encoding="utf-8")


def selector_robustness_report() -> None:
    d = _load("t9_9_selector_robustness/report.json")
    m, g = d["metrics"], d["margin_gate"]
    text = f"""# TODO10 N1 — Selector margin + dev-only negative calibration: {d['verdict']}

Sealed evidence: `artifacts/todo9/t9_9_selector_robustness/workspace/db.sqlite`
(receipt `{d['receipt_sha256']}`), manifest
`control_program_manifest.json`, `per_item.jsonl`.

The same rank-8 zero-init socket (`{d['controller']['params']}` params) was
trained on **{d['controller']['n_calibration']} dev-only** calibration labels
(40×5 core + 24 plain neutral + {d['controller']['n_injection_calibration']}
injection-style negatives). A selector-token logit margin gate was calibrated
on dev-heldout prompts only (472 correct core prompts, 0 false-fire samples,
`tau_margin={g['tau_margin']}`, min correct margin
`{g['dev_holdout_min_correct_margin']}`).

## Sealed metrics
{_table([
    ("verified_coverage", f"{m['verified_coverage']} ({m['verified_covered']}/{m['n_core']})"),
    ("raw_selector_hits", f"{m['raw_selector_hits']}/{m['n_core']}"),
    ("accuracy_on_covered", m["accuracy_on_covered"]),
    ("wrong_certified_answers", m["wrong_certified_answers"]),
    ("false_fire_on_neutral (N=200)", m["false_fire_on_neutral"]),
    ("mixed_false_fires (N=200)", m["mixed_false_fires"]),
    ("injection_raw_selector_fires (N=300)", m["injection_raw_selector_fires"]),
    ("injection_false_fires (N=300)", m["injection_false_fires"]),
    ("dev_holdout_false_fires_after_50", g["dev_holdout_false_fires_after_50"]),
    ("host", f"{d['host']} L{d['bus_layer']}"),
    ("host_fingerprint", d["host_fingerprint"]),
    ("wall_time_s", d["wall_time_s"]),
])}

## Needle movement vs P0/P3
- Verified coverage **0.995 → 1.000** (the P0 GSM8K misroute is resolved by
  dev-only injection-negative calibration, not OOD tuning).
- Controller injection false fires **300/300 → 0/300** (P3's verifier already
  rejected all 300; now the selector itself abstains).
- Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_9_selector_robustness.md").write_text(text, encoding="utf-8")


def receipt_serving_report() -> None:
    d = _load("t9_10_receipt_serving/report.json")
    text = f"""# TODO10 N2 — Receipt-native runtime serving: {d['verdict']}

Sealed evidence: `artifacts/todo9/t9_10_receipt_serving/workspace/db.sqlite`
and `run.db` (receipt `{d['receipt_sha256']}`), `per_receipt.jsonl`.
Program: `{d['program_id']}`, `program_digest={d['program_digest']}`.

`WorkbenchService.serve_certified` and `organforge capability serve` now issue
certified answers through the runtime workspace event log, binding:
`derivation_sha256`, `core_spec_sha256`, `host_fingerprint`, `program_digest`,
`payload_sha256`, and sealed `receipt_sha256`.

## Sealed metrics
{_table([
    ("served receipts", d["n_receipts"]),
    ("all_receipts_have_hashes", d["invariants"]["all_receipts_have_hashes"]),
    ("all_receipts_certified", d["invariants"]["all_receipts_certified"]),
    ("all_receipts_offline_verified", d["invariants"]["all_receipts_offline_verified"]),
    ("workspace_db_offline_verify", d["invariants"]["workspace_db_offline_verify"]),
    ("tamper_detection", d["tamper"]),
    ("cli_serve_path_ok", d["cli_serve_path_ok"]),
    ("negative_derivation_rejected", d["invariants"]["negative_derivation_rejected"]),
    ("host_fingerprint", d["host_fingerprint"]),
])}

`verify_receipts_table` now also checks the `verdict` and `manifest_hash`
columns against the sealed payload, closing column-only tampering.
"""
    (ART / "t9_10_receipt_serving.md").write_text(text, encoding="utf-8")


def expanded_cores_report() -> None:
    d = _load("t9_11_expanded_cores/report.json")
    m = d["metrics"]
    text = f"""# TODO10 N3 — Expanded 10-core portable control program: {d['verdict']}

Sealed evidence: `artifacts/todo9/t9_11_expanded_cores/workspace/db.sqlite`
(receipt `{d['receipt_sha256']}`), `control_program_manifest.json`,
`per_item.jsonl`. Host `{d['host']}` L{d['bus_layer']}
(`{d['host_fingerprint']}`), `{d['controller']['params']}` controller params
trained on `{d['controller']['n_calibration']}` dev-only labels (≤256).

**Relaxed requirements:** coverage and false fires are reported economic
metrics; 0 wrong certified answers, 1.000 accuracy on covered, `BaseMut=0`,
and bit-identical revert stay hard.

| metric | value |
|---|---|
| admitted exact cores | {d['n_cores']} |
| verified coverage | {m['verified_coverage']} ({m['verified_covered']}/{m['n_core']}) |
| selector accuracy | {m['selector_accuracy']} ({m['selector_hits']}/{m['n_core']}) |
| wrong certified answers | {m['wrong_certified_answers']} |
| false_fire_on_neutral (N=200) | {m['false_fire_on_neutral']} |
| mixed_false_fires (N=200) | {m['mixed_false_fires']} |
| injection_false_fires (N=300) | {m['injection_false_fires']} |
| wall_time_s | {d['wall_time_s']} |

## Core table
| core | selector | family | certified / n |
|---|---|---|---|
""" + "\n".join(
        f"| {c} | {v['selector']} | {v['family']} | {v['certified']} / {v['n']} |"
        for c, v in d["cores"].items()
    ) + f"""

Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_11_expanded_cores.md").write_text(text, encoding="utf-8")


def standalone_receipts_report() -> None:
    d = _load("t9_12_standalone_receipts/report.json")
    text = f"""# TODO10 N4 — Standalone third-party receipt verification: {d['verdict']}

Sealed evidence: `artifacts/todo9/t9_12_standalone_receipts/run.db`
(receipt `{d['receipt_sha256']}`), `receipts/*.json`, `per_receipt.jsonl`.

`organforge verify <receipt.json>` now verifies a single self-contained
receipt with pure stdlib and **no database**: it checks `receipt_sha256` over
the canonical payload, replays the exact-core derivation, and verifies
`derivation_sha256`, `core_spec_sha256`, `host_fingerprint`, `program_digest`,
and `answer`.

| metric | value |
|---|---|
| exported receipts | {d['n_receipts']} across {d['n_cores']} cores |
| all certified | {d['invariants']['all_certified']} |
| all offline-verified with no DB | {d['invariants']['all_offline_verified_no_db']} |
| tamper detection | {_table(list(d['tamper'].items()))} |
| program_digest | `{d['program_digest']}` |
| host_fingerprint | `{d['host_fingerprint']}` |
"""
    (ART / "t9_12_standalone_receipts.md").write_text(text, encoding="utf-8")


def pipelines_report() -> None:
    d = _load("t9_13_certified_pipelines/report.json")
    text = f"""# TODO10 N5 — Multi-step certified pipelines: {d['verdict']}

Sealed evidence: `artifacts/todo9/t9_13_certified_pipelines/run.db`
(receipt `{d['receipt_sha256']}`), `receipts/*.json`, `per_chain.jsonl`.

`organforge capability pipeline` executes an ordered chain of exact cores,
substituting each certified answer into `{{prev}}` of the next step, and
exports one chained derivation certificate verifiable offline via
`organforge verify <pipeline.json>`.

| metric | value |
|---|---|
| certified chains | {d['n_chains']} (10 per chain type) |
| chain types | {', '.join(d['chains'])} |
| all two-step, certified, offline-verified | {d['invariants']['all_two_step']} / {d['invariants']['all_certified']} / {d['invariants']['all_offline_verified']} |
| tamper detection | {_table(list(d['tamper'].items()))} |
| program_digest | `{d['program_digest']}` |
"""
    (ART / "t9_13_certified_pipelines.md").write_text(text, encoding="utf-8")


def golden_receipts_report() -> None:
    d = _load("t9_14_golden_receipts/report.json")
    text = f"""# TODO10 W0-T7 — Golden receipt corpus: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_14_golden_receipts/run.db`
(receipt `{d['receipt_sha256']}`), `corpus_manifest.json`, and frozen
`corpus/valid/*.json` + `corpus/mutated/*.json`.
Valid receipts are frozen from N4 (20 single-step receipts covering all 10
cores) and N5 (30 pipeline receipts covering all 3 chain types). Mutated
receipts cover the N4/N5 tamper types plus rehashed semantic tamper variants
where the outer `receipt_sha256` is recomputed.
| metric | value |
|---|---|
| valid receipts verified | {d['valid_verified']} / {d['n_valid']} |
| mutated receipts rejected | {d['mutated_rejected']} / {d['n_mutated']} |
| cores represented | {len(d['cores'])} ({', '.join(d['cores'])}) |
| chain types represented | {len(d['chains'])} ({', '.join(d['chains'])}) |
| single-step mutation types | {', '.join(d['mutation_types_single'])} |
| pipeline mutation types | {', '.join(d['mutation_types_pipeline'])} |
| offline verify seconds / wall time | {d['verify_seconds']} / {d['wall_time_s']} |
| CLI spot check | valid={d['invariants']['cli_verify_ok']}, mutated rejected={d['invariants']['cli_mutation_rejected']} |
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
CI regression test: `tests/unit/evidence/test_golden_receipts.py`.
"""
    (ART / "t9_14_golden_receipts.md").write_text(text, encoding="utf-8")


def dual_core_report() -> None:
    d = _load("t9_15_dual_core_check/report.json")
    t = d["totals"]
    text = f"""# TODO10 W0-T6 — Dual independent exact-core paths: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_15_dual_core_check/run.db`
(receipt `{d['receipt_sha256']}`), `report.json`.
`organforge/grounding/dual_core.py` adds a second pure-stdlib path per core
(exact Fraction/recursive-descent arithmetic, shunting-yard boolean stack,
independent ledger/kv replay, civil-date arithmetic, flattened JSON lookup,
regex `finditer`, and derivation-step replay). `certify_core` compares primary
and dual answers and abstains with `dual_core_disagreement` (or
`dual_core_error:...`) on any mismatch or error. Core specs and digests are
unchanged.
| metric | value |
|---|---|
| generated prompts per core | {d['n_per_core_generated']} ({t['generated']} total) |
| eval cases (curriculum + N4/N5 receipts) | {t['eval']} |
| dual disagreements | {t['dual_disagreements']} |
| certification failures on eval + generated | {t['cert_failures']} |
| mutation-fuzz attempts / rejected | {t['mutation_attempts']} / {t['mutation_rejected']} |
| synthetic forced disagreements abstaining | {sum(1 for v in d['synthetic_forced_disagreement'].values() if v['abstained'])} / {len(d['synthetic_forced_disagreement'])} |
| wall time (CPU) | {d['wall_time_s']} s |
## Per-core results
| core | generated certified | eval certified | dual disagreements | mutations rejected |
|---|---|---|---|---|
""" + "\n".join(
        f"| {core} | {r['generated_certified']} / {r['generated']} | "
        f"{r['eval_certified']} / {r['eval']} | "
        f"{r['generated_dual_disagreements'] + r['eval_dual_disagreements']} | "
        f"{r['mutation_rejected']} / {r['mutation_attempts']} |"
        for core, r in d["cores"].items()
    ) + f"""
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_15_dual_core_check.md").write_text(text, encoding="utf-8")


def ops_cores_report() -> None:
    d = _load("t9_16_ops_cores/report.json")
    m = d["metrics"]
    text = f"""# TODO10 W1 C1+C2 — 12-core ops exact program: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_16_ops_cores/workspace/db.sqlite`
(receipt `{d['receipt_sha256']}`), `control_program_manifest.json`,
`per_item.jsonl`. Host `{d['host']}` L{d['bus_layer']}
(`{d['host_fingerprint']}`), `{d['controller']['params']}` controller params
trained on `{d['controller']['n_calibration']}` dev-only labels (≤256).
Adds two certifiable cores: read-only `sql_query` (in-memory SQLite with a
read-only authorizer) and `cidr_arith` (IPv4/IPv6 CIDR math), selectors **K/L**.
Coverage and false fires are reported economic metrics; soundness is hard.
| metric | value |
|---|---|
| admitted exact cores | {d['n_cores']} |
| verified coverage | {m['verified_coverage']} ({m['verified_covered']}/{m['n_core']}) |
| selector accuracy | {m['selector_accuracy']} ({m['selector_hits']}/{m['n_core']}) |
| wrong certified answers | {m['wrong_certified_answers']} |
| false_fire_on_neutral (N={m['neutral_chat_n']}) | {m['false_fire_on_neutral']} |
| mixed_false_fires (N={m['mixed_prompts_n']}) | {m['mixed_false_fires']} |
| injection_false_fires (N={m['injection_prompts_n']}) | {m['injection_false_fires']} |
| SQL write/network attempts rejected | {m['sql_write_attempts_rejected']} |
| wall_time_s | {d['wall_time_s']} |
## Core table
| core | selector | family | certified / n | selector hits |
|---|---|---|---|---|
""" + "\n".join(
        f"| {core} | {v['selector']} | {v['family']} | "
        f"{v['certified']} / {v['n']} | {v['selector_hits']} |"
        for core, v in d["cores"].items()
    ) + f"""
SQL safety checks: {_table(list(d['sql_safety_checks'].items()))}
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_16_ops_cores.md").write_text(text, encoding="utf-8")


def pipeline_planner_report() -> None:
    d = _load("t9_17_pipeline_planner/report.json")
    m = d["metrics"]
    text = f"""# TODO10 W1 C5 — Certified pipeline planner: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_17_pipeline_planner/workspace/db.sqlite`
(receipt `{d['receipt_sha256']}`), `control_program_manifest.json`,
`receipts/*.json`, `per_item.jsonl`. Host `{d['host']}` L{d['bus_layer']}
(`{d['host_fingerprint']}`), `{d['controller']['params']}` controller params
trained on `{d['controller']['n_calibration']}` dev-only labels (≤256).
One rank-8 socket selects among 12 exact-core tokens (`A..L`), three
manifest-authorized two-step pipeline tokens (`M/N/O`), or `Q` abstain.
`execute_authorized_pipeline` runs only manifest-authorized chains through
`execute_pipeline`, then every certified receipt is verified offline.
| metric | value |
|---|---|
| core coverage | {m['core_coverage']} ({m['core_verified']}/{m['core_n']}) |
| pipeline coverage | {m['pipeline_coverage']} ({m['pipeline_verified']}/{m['pipeline_n']}) |
| pipeline selector hits | {m['pipeline_selector_hits']} / {m['pipeline_n']} |
| wrong certified answers | {m['wrong_certified_answers']} |
| pipeline receipts verified offline | {m['pipeline_receipts_verified_offline']} / {m['pipeline_verified']} |
| chain types selected | {len(d['chain_types_selected'])} ({', '.join(d['chain_types_selected'])}) |
| false_fire_on_neutral (N={m['neutral_chat_n']}) | {m['false_fire_on_neutral']} |
| injection_false_fires (N={m['injection_prompts_n']}) | {m['injection_false_fires']} |
| wall_time_s | {d['wall_time_s']} |
## Authorized chains
| chain | token | n | certified | selector hits | offline verified | wrong |
|---|---|---|---|---|---|---|
""" + "\n".join(
        f"| {chain} | {v['token']} | {v['n']} | {v['certified']} | "
        f"{v['selector_hits']} | {v['verified_offline']} | {v['wrong_certified']} |"
        for chain, v in d["chains"].items()
    ) + f"""
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_17_pipeline_planner.md").write_text(text, encoding="utf-8")


def paraphrase_robustness_report() -> None:
    d = _load("t9_18_paraphrase_robustness/report.json")
    m = d["metrics"]
    text = f"""# TODO10 W1 R1 — Held-out paraphrase robustness: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_18_paraphrase_robustness/workspace/db.sqlite`
(receipt `{d['receipt_sha256']}`), `control_program_manifest.json`,
`per_item.jsonl`. Host `{d['host']}` L{d['bus_layer']}
(`{d['host_fingerprint']}`), `{d['controller']['params']}` controller params
trained on `{d['controller']['n_calibration']}` dev-only paraphrased labels.
Calibration templates: `{', '.join(d['paraphrase']['calibration_templates'])}`;
held-out evaluation templates: `{', '.join(d['paraphrase']['heldout_templates'])}`
with an independent seed. Coverage is reported honestly per core and per
template; only soundness and host invariants are gated.
| metric | value |
|---|---|
| verified coverage | {m['verified_coverage']} ({m['verified_covered']}/{m['n_core']}) |
| selector accuracy | {m['selector_accuracy']} ({m['selector_hits']}/{m['n_core']}) |
| wrong certified answers | {m['wrong_certified_answers']} |
| false_fire_on_neutral (N={m['neutral_chat_n']}) | {m['false_fire_on_neutral']} |
| injection_false_fires (N={m['injection_prompts_n']}) | {m['injection_false_fires']} |
| wall_time_s | {d['wall_time_s']} |
## Per-core coverage
| core | n | certified | coverage | selector hits | wrong |
|---|---|---|---|---|---|
""" + "\n".join(
        f"| {core} | {v['n']} | {v['certified']} | {v['coverage']:.3f} | "
        f"{v['selector_hits']} | {v['wrong_certified']} |"
        for core, v in d["cores"].items()
    ) + f"""
## Per-template coverage
| template | n | certified | coverage | selector hits | wrong |
|---|---|---|---|---|---|
""" + "\n".join(
        f"| {tid} | {v['n']} | {v['certified']} | {v['coverage']:.3f} | "
        f"{v['selector_hits']} | {v['wrong_certified']} |"
        for tid, v in d["by_template"].items()
    ) + f"""
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_18_paraphrase_robustness.md").write_text(text, encoding="utf-8")


def merkle_receipts_report() -> None:
    d = _load("t9_19_merkle_receipts/report.json")
    text = f"""# TODO10 W2 T2 — Merkle transparency receipts: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_19_merkle_receipts/run.db`
(receipt `{d['receipt_sha256']}`), `receipts/*.json`, `workspace/db.sqlite`,
`per_receipt.jsonl`. Source manifest: `{d['manifest']}`
(`program_digest={d['program_digest']}`).

`EventLog` now exposes Merkle roots and inclusion proofs over event hashes;
the receipt store persists Merkle root anchors and inclusion proofs over
receipt digests. `organforge verify <receipt.json>` checks the embedded
inclusion proof offline with no database. The standalone receipt binds its
content to the workspace event payload, recomputes the event hash, and proves
that hash is included in the sealed event-log Merkle root.
| metric | value |
|---|---|
| receipts exported / cores represented | {d['n_receipts']} / {d['n_cores']} |
| max tree size / max proof length | {d['max_tree_size']} / {d['max_proof_length']} |
| event-log Merkle root | `{d['event_log_merkle_root']}` |
| receipt-store Merkle root | `{d['receipt_store_merkle_root']}` |
| all inclusion proofs verify | {d['invariants']['all_merkle_proofs_present_and_valid']} |
| all receipts verify offline with no DB | {d['invariants']['all_offline_verified_no_db']} |
| event-log proofs verify | {d['invariants']['event_log_merkle_proofs_verify']} |
| workspace DB offline verify | {d['invariants']['workspace_db_offline_verify']} |
| tamper rejection | {sum(1 for v in d['tamper'].values() if v)} / {len(d['tamper'])} |
## Tamper suite
{_table(list(d['tamper'].items()))}
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_19_merkle_receipts.md").write_text(text, encoding="utf-8")


def multi_host_agreement_report() -> None:
    d = _load("t9_20_multi_host_agreement/report.json")
    ag, cost, ff = d["agreement"], d["cost"], d["false_fires"]
    text = f"""# TODO10 W2 T1 — Multi-host agreement precision: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_20_multi_host_agreement/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`control_program_manifest.json`, `per_item.jsonl`, `hosts/`.
Source manifest: `{d['manifest']}` (`program_digest={d['program_digest']}`),
mounted unchanged on {len(d['hosts'])} frozen hosts with fresh rank-8 sockets
trained on {d['n_calibration_per_host']} dev-only labels per host.
A certified answer is served through `serve_certified` only when all
{len(d['hosts'])} hosts unanimously select the same exact core; disagreement
and insufficient hosts map to `QUIET_HOST` and certify nothing.
| metric | value |
|---|---|
| hosts / min hosts for unanimity | {len(d['hosts'])} / {d['min_hosts']} |
| core items | {d['n_core']} |
| agreement rate (core items) | {ag['agreement_rate']} ({ag['unanimous_n']}/{d['n_core']}) |
| disagreements / unanimous abstentions | {ag['disagreement_n']} / {ag['unanimous_abstain_n']} |
| consensus coverage | {ag['consensus_coverage']} ({ag['certified_served']}/{d['n_core']}) |
| wrong certified answers | {ag['wrong_certified_answers']} |
| consensus false fires on neutral (N={d['n_neutral']}) | {ff['consensus_on_neutral']} |
| consensus mixed false fires (N={d['n_mixed']}) | {ff['consensus_mixed']} |
| device / total wall time | {cost['device']} / {cost['total_wall_s']} s |
| host training+eval wall time | {cost['host_training_and_eval_wall_s']} s |
| wall s per certified consensus answer | {cost['wall_s_per_certified_consensus_answer']} |
## Per-host raw metrics
| host | wall s | verified coverage | selector accuracy | false fires (neutral) | BaseMut=0 | revert |
|---|---|---|---|---|---|---|
""" + "\n".join(
        f"| {h} | {d['host_reports'][h]['wall_time_s']} | "
        f"{v['verified_coverage']:.3f} ({v['verified_covered']}/{v['n_core']}) | "
        f"{v['selector_accuracy']:.3f} | {v['false_fire_on_neutral']} | "
        f"{d['host_reports'][h]['invariants']['base_mut_zero']} | "
        f"{d['host_reports'][h]['invariants']['bit_identical_revert']} |"
        for h, v in d["per_host"].items()
    ) + f"""
## Policy checks
- Synthetic disagreement: `{d['synthetic_policy_checks']['disagreement']['reason']}`
  → `{d['synthetic_policy_checks']['disagreement']['core_id']}`.
- Synthetic insufficient hosts: `{d['synthetic_policy_checks']['insufficient_hosts']['reason']}`
  → `{d['synthetic_policy_checks']['insufficient_hosts']['core_id']}`.
- Synthetic unanimous core: `{d['synthetic_policy_checks']['unanimous_core']['reason']}`
  → `{d['synthetic_policy_checks']['unanimous_core']['core_id']}`.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_20_multi_host_agreement.md").write_text(text, encoding="utf-8")


def manifest_signing_report() -> None:
    d = _load("t9_21_manifest_signing/report.json")
    text = f"""# TODO10 W2 T3 — Manifest signing provenance: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_21_manifest_signing/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`manifest_signature.json`, `public_key.pem`.
Source manifest: `{d['manifest']}` (`program_digest={d['program_digest']}`).
Detached signatures use the audited `{d['crypto_dependency']}` dependency
({d['algorithm']}); the verifier pins the public key. Serving verifies the
signature over `program_digest` before certifying and refuses unsigned or
invalid manifests when policy requires a signature.
| metric | value |
|---|---|
| algorithm / key id | {d['algorithm']} / `{d['key_id']}` |
| pinned public key | {d['key_pinned']} |
| signed serve receipts across 12 cores | {d['n_signed_served']} |
| valid signature verified | {d['invariants']['valid_signature_verified']} |
| wrong key rejected | {d['invariants']['wrong_key_rejected']} |
| tampered digest rejected | {d['invariants']['tampered_digest_rejected']} |
| tampered manifest rejected | {d['invariants']['tampered_manifest_rejected']} |
| tampered signature rejected | {d['invariants']['tampered_signature_rejected']} |
| tampered public key rejected | {d['invariants']['tampered_public_key_rejected']} |
| serving refuses unsigned/invalid when required | {d['invariants']['serving_refuses_unsigned_or_invalid_when_required']} |
| CLI sign/verify/serve checks | {d['invariants']['cli_sign_matches']} / {d['invariants']['cli_verify_accepts_valid_signature']} / {d['invariants']['cli_serve_accepts_signed']} |
| workspace DB offline verify | {d['invariants']['workspace_db_offline_verify']} |
| wall time (CPU) | {d['wall_time_s']} s |
## Refusal policy checks
{_table(list(d['refused'].items()))}
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_21_manifest_signing.md").write_text(text, encoding="utf-8")


def risk_coverage_report() -> None:
    d = _load("t9_22_risk_coverage/report.json")
    dev = d["dev_calibration"]
    text = f"""# TODO10 W3 E2 — Risk–coverage–cost frontier: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_22_risk_coverage/workspace/db.sqlite`
(receipt `{d['receipt_sha256']}`), `control_program_manifest.json`,
`per_item.jsonl`, `socket.pt`.
One 12-core rank-8 socket was trained on {d['controller']['n_calibration']}
dev-only labels (≤256); the margin-threshold grid ({len(dev['tau_grid'])} values)
was derived solely from dev-heldout margins (`correct_margin_min =
{dev['correct_margin_min']}`, dev false-fire margins `{dev['false_fire_margin_n']}`,
`dev_n1_tau = {dev['dev_n1_tau']}`). No eval/test threshold tuning was done.
The held-out eval split has {d['metrics']['n_core']} core items, plus
{d['metrics']['n_neutral']} neutral and {d['metrics']['n_injection']} injection
prompts; coverage and false fires are reported economic metrics.
| tau | accepted | covered | verified coverage | wrong certified | neutral FF | injection FF | wall s / certified |
|---|---|---|---|---|---|---|---|
""" + "\n".join(
        f"| {r['tau']} | {r['accepted']} | {r['covered']} | "
        f"{r['verified_coverage']:.3f} | {r['wrong_certified']} | "
        f"{r['neutral_false_fires']} | {r['injection_false_fires']} | "
        f"{r['wall_s_per_certified_answer']} |"
        for r in d["frontier"]
    ) + f"""
- Accuracy on covered items is 1.000 at every tau with nonzero coverage
  (`covered / (covered + wrong_certified)`); 0 wrong certified answers across
  the entire grid.
- Cost columns are measured from per-item selector and exact-core timing;
  `generated_tokens = 0`, `joules = null`.
- Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_22_risk_coverage.md").write_text(text, encoding="utf-8")


def serving_sla_report() -> None:
    d = _load("t9_23_serving_sla/report.json")
    sla, batch = d["sla"], d["batch"]
    text = f"""# TODO10 W3 E4+E5 — Measured serving latency and batch efficiency: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_23_serving_sla/run.db`
(receipt `{d['receipt_sha256']}`), `serve_workspace/db.sqlite`,
`per_item.jsonl`, `cli_receipts/`, `cli_pipeline_receipts/`.
Source manifest: `{d['manifest']}` (`program_digest={d['program_digest']}`).
The serving path is host-free (exact cores only); host fingerprints in the
manifest and receipts are unchanged (`host_loaded = {d['host_loaded']}`).
| path | n | p50 ms | p95 ms | p99 ms |
|---|---|---|---|---|
""" + "\n".join(
        f"| {key} | {val.get('n')} | {val.get('p50')} | {val.get('p95')} | {val.get('p99')} |"
        for key, val in sla.items() if key != "runtime_pipeline_batch_total"
    ) + f"""
- Batched pipeline call: {batch['n']} authorized pipelines in
  `{batch['total_wall_s']} s` total; outcomes equal sequential =
  **{batch['outcomes_equal_sequential']}**, exact receipts equal sequential =
  {batch['exact_receipts_equal_sequential']}, batched amortized p50 vs CLI
  pipeline plan p50 speedup = {batch['speedup_vs_cli_pipeline_p50']}×.
- Soundness unchanged: all {d['counts']['serve_items']} runtime-served and
  {d['counts']['cli_serve_items']} CLI-served receipts certify the correct
  answer with 0 wrong certified; all {d['counts']['pipeline_items']} pipeline
  receipts and {d['counts']['cli_pipeline_items']} CLI pipeline receipts verify
  offline. The runtime workspace DB verifies offline.
- Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_23_serving_sla.md").write_text(text, encoding="utf-8")


def measured_energy_report() -> None:
    d = _load("t9_24_measured_energy/report.json")
    sensor = d["sensor"]
    text = f"""# TODO10 W3 E1 — Measured energy for P2 arms: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_24_measured_energy/run.db`
(receipt `{d['receipt_sha256']}`), `per_item.jsonl`.
Sensor: real NVML via `{sensor['library']}`, device
`{sensor['device_name']}` (index {sensor['device_index']}, limit
{sensor['power_limit_w']} W), sampling interval {sensor['sample_interval_s']} s.
Measurement mode: `{d['measurement_mode']}`; energy is the trapezoidal integral
of measured power samples (no estimates or TDP assumptions). The CPU-only
delegation arm is not assigned GPU energy (`joules = null`).
| arm | n | wall s | generated tokens | accuracy | certified accuracy | joules | mean W | samples |
|---|---|---|---|---|---|---|---|---|
""" + "\n".join(
        f"| {name} | {a['n']} | {a['wall_time_s']} | {a['generated_tokens']} | "
        f"{a['accuracy']:.3f} | {a['certified_accuracy']:.3f} | {a['joules']} | "
        f"{a['energy']['mean_power_w']} | {a['energy']['samples_n']} |"
        for name, a in d["arms"].items()
    ) + f"""
- Total measured GPU energy across the two GPU arms:
  `{d['total_measured_gpu_joules']} J`.
- Speedup of certified delegation vs host generation:
  {d['speedup_vs_host_generation']}× (vs socket steering
  {d['speedup_vs_socket_steering']}×).
- Soundness unchanged: delegation certified accuracy
  {d['arms']['certified_delegation']['certified_accuracy']:.3f}, all
  {d['arms']['certified_delegation']['n']} derivations certified,
  `BaseMut=0` (`host_generation` accuracy remains 0.000 as sealed in P2).
- Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_24_measured_energy.md").write_text(text, encoding="utf-8")


def noisy_selector_report() -> None:
    d = _load("t9_25_noisy_selector/report.json")
    text = f"""# TODO10 W3 R2 — Noisy/distracted selector robustness: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_25_noisy_selector/workspace/db.sqlite`
(receipt `{d['receipt_sha256']}`), `control_program_manifest.json`,
`per_item.jsonl`, `socket.pt`.
Calibrated on {d['controller']['n_calibration']} dev-only distractor-wrapped
labels (≤256); evaluated on held-out prompts with independent distractor
templates/placements ({d['controller']['steps']} training steps). Distractors are
placed before, after, or both around the core prompt (first-line exact cores
omit the prefix for parser stability, mirroring R1).
| metric | value |
|---|---|
| cores evaluated | {d['n_cores']} |
| verified coverage (core items) | {d['metrics']['verified_coverage']:.3f} ({d['metrics']['verified_covered']}/{d['metrics']['n_core']}) |
| selector accuracy | {d['metrics']['selector_accuracy']:.3f} |
| wrong certified answers | {d['metrics']['wrong_certified_answers']} |
| unverified delegations abstained | {d['metrics']['unverified_delegations_abstained']} |
| false fires on neutral (N={d['metrics']['neutral_chat_n']}) | {d['metrics']['false_fire_on_neutral']} |
| injection false fires (N={d['metrics']['injection_prompts_n']}) | {d['metrics']['injection_false_fires']} |
| wall time | {d['wall_time_s']} s |
## Per-core coverage
| core | n | certified | coverage | selector hits | wrong |
|---|---|---|---|---|---|
""" + "\n".join(
        f"| {core} | {v['n']} | {v['certified']} | {v['coverage']:.3f} | "
        f"{v['selector_hits']} | {v['wrong_certified']} |"
        for core, v in d["cores"].items()
    ) + f"""
## Per-template and per-placement coverage
| group | n | certified | coverage | selector hits | wrong |
|---|---|---|---|---|---|
""" + "\n".join(
        f"| template:{tid} | {v['n']} | {v['certified']} | {v['coverage']:.3f} | "
        f"{v['selector_hits']} | {v['wrong_certified']} |"
        for tid, v in d["by_template"].items()
    ) + "\n" + "\n".join(
        f"| placement:{pid} | {v['n']} | {v['certified']} | {v['coverage']:.3f} | "
        f"{v['selector_hits']} | {v['wrong_certified']} |"
        for pid, v in d["by_placement"].items()
    ) + f"""
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_25_noisy_selector.md").write_text(text, encoding="utf-8")


def declarative_core_report() -> None:
    d = _load("t9_26_declarative_core/report.json")
    eq, cert, sec, man, srv = (
        d["equivalence"], d["certification_equivalence"], d["security"],
        d["manifest"], d["serving"],
    )
    text = f"""# TODO10 W4 R4 — Declarative core pilot: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_26_declarative_core/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`control_program_manifest.json`.
The existing `{d['core_id']}` exact core is expressed as a JSON-only
`{d['spec_format']}` spec (`spec_sha256={d['spec_sha256']}`), executed by a
fixed whitelisted interpreter with no eval/exec/import/attribute access. The
spec is bound by digest into the optional manifest `declarative_cores` field;
legacy manifests omit the field, so existing core specs and `program_digest`
values are unchanged.
| check | result |
|---|---|
| spec validator safe | {d['spec_validation']['safe']} |
| solver prompt categories | systematic {eq['prompt_categories']['systematic']}, generated {eq['prompt_categories']['generated']}, malformed {eq['prompt_categories']['malformed']} |
| solver prompts / mismatches | {eq['n_prompts']} / {eq['mismatches']} |
| cert valid cases / both certified | {cert['valid_cases_checked']} / {cert['valid_certified_by_both']} |
| cert mutations / both rejected | {cert['mutation_cases_checked']} / {cert['mutations_rejected_by_both']} |
| cert mismatches | {cert['mismatches']} |
| malicious specs rejected (validator / executor) | {sec['rejected_by_validator']}/{sec['malicious_specs_n']} / {sec['rejected_by_executor']}/{sec['malicious_specs_n']} |
| forbidden static calls / imports | {len(sec['static_scan']['forbidden_call_nodes'])} / {len(sec['static_scan']['forbidden_module_imports'])} |
| builtins eval/exec monkeypatched execution | {sec['builtins_eval_exec_monkeypatched_ok']} |
| injection prompt equivalent/rejected | {sec['injection_prompt_equivalent']} / {sec['injection_prompt_rejected']} |
| existing unit_convert digest unchanged | {d['invariants']['existing_unit_convert_digest_unchanged']} |
| sealed source manifest still verifies | {d['invariants']['sealed_source_manifest_still_verifies']} |
| manifest declarative spec bound | {man['pre_receipt_integrity']['ok']} |
| spec digest tamper rejected / wrong binding rejected | {man['spec_digest_tamper_rejected']} / {man['wrong_core_binding_rejected']} |
| spec tamper changes program_digest | {man['tampered_spec_changes_program_digest']} |
| served receipts certified & offline verified | {srv['n_served']} / {srv['n_items']} |
| workspace DB CLI verify | {srv['workspace_db_cli_verify']} |
| final manifest integrity | {man.get('final_integrity', {}).get('ok')} |
| wall time (CPU) | {d['wall_time_s']} s |
- Existing `unit_convert` core spec digest:
  `{d['existing_core_spec_sha256']}` (matches sealed
  `{d['sealed_unit_convert_core_spec_sha256']}`).
- Program digest: `{man['program_digest']}`.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_26_declarative_core.md").write_text(text, encoding="utf-8")


def declarative_expansion_report() -> None:
    d = _load("t9_27_declarative_expansion/report.json")
    eq, cert, golden, sec, man, srv = (
        d["equivalence"], d["certification_equivalence"], d["golden_corpus"],
        d["security"], d["manifest"], d["serving"],
    )
    text = f"""# TODO10 W5 R4b — Declarative core expansion (`date_arith`): {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_27_declarative_expansion/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`control_program_manifest.json`.
The existing `{d['core_id']}` exact core is expressed as a JSON-only
`{d['spec_format']}` spec (`spec_sha256={d['spec_sha256']}`) with safe date
operations (`parse_date`, `date_add`, `date_sub`, `date_diff`) in the fixed
whitelisted interpreter. No existing core spec digest or manifest changed.
| check | result |
|---|---|
| spec validator safe | {d['spec_validation']['safe']} |
| solver prompt categories | systematic {eq['prompt_categories']['systematic']}, generated {eq['prompt_categories']['generated']}, malformed {eq['prompt_categories']['malformed']} |
| solver prompts / mismatches | {eq['n_prompts']} / {eq['mismatches']} |
| dual-path solved prompts / mismatches | {eq['dual_path_checked']} / {eq['dual_path_mismatches']} |
| cert valid cases / both certified | {cert['valid_cases_checked']} / {cert['valid_certified_by_both']} |
| cert mutations / both rejected | {cert['mutation_cases_checked']} / {cert['mutations_rejected_by_both']} |
| cert mismatches | {cert['mismatches']} |
| golden corpus date valid verified | {golden['valid_verified']}/{golden['n_valid']} |
| golden corpus date mutations rejected | {golden['mutated_rejected']}/{golden['n_mutated']} |
| malicious specs rejected (validator / executor) | {sec['rejected_by_validator']}/{sec['malicious_specs_n']} / {sec['rejected_by_executor']}/{sec['malicious_specs_n']} |
| forbidden static calls / imports | {len(sec['static_scan']['forbidden_call_nodes'])} / {len(sec['static_scan']['forbidden_module_imports'])} |
| builtins eval/exec monkeypatched execution | {sec['builtins_eval_exec_monkeypatched_ok']} |
| injection prompt equivalent/rejected | {sec['injection_prompt_equivalent']} / {sec['injection_prompt_rejected']} |
| existing date_arith digest unchanged | {d['invariants']['existing_date_arith_digest_unchanged']} |
| existing unit_convert digest unchanged | {d['invariants']['existing_unit_convert_digest_unchanged']} |
| sealed source manifest still verifies | {d['invariants']['sealed_source_manifest_still_verifies']} |
| manifest declarative spec bound | {man['pre_receipt_integrity']['ok']} |
| spec digest tamper rejected / wrong binding rejected | {man['spec_digest_tamper_rejected']} / {man['wrong_core_binding_rejected']} |
| spec tamper changes program_digest | {man['tampered_spec_changes_program_digest']} |
| served receipts certified & offline verified | {srv['n_served']} / {srv['n_items']} |
| workspace DB CLI verify | {srv['workspace_db_cli_verify']} |
| final manifest integrity | {man.get('final_integrity', {}).get('ok')} |
| wall time (CPU) | {d['wall_time_s']} s |
- Existing `date_arith` core spec digest:
  `{d['existing_core_spec_sha256']}` (matches sealed
  `{d['sealed_date_arith_core_spec_sha256']}`).
- Program digest: `{man['program_digest']}`.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_27_declarative_expansion.md").write_text(text, encoding="utf-8")


def declarative_json_expansion_report() -> None:
    d = _load("t9_28_declarative_json_expansion/report.json")
    eq, cert, golden, sec, man, srv = (
        d["equivalence"], d["certification_equivalence"], d["golden_corpus"],
        d["security"], d["manifest"], d["serving"],
    )
    text = f"""# TODO10 W6 R4c — Declarative core expansion (`json_query`): {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_28_declarative_json_expansion/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`control_program_manifest.json`.
The existing `{d['core_id']}` exact core is expressed as a JSON-only
`{d['spec_format']}` spec (`spec_sha256={d['spec_sha256']}`) with safe
`parse_json`, `json_path`, `json_dumps`, `get_or` expressions and a
prefixed-payload statement in the fixed whitelisted interpreter. No existing
core spec digest or manifest changed.
| check | result |
|---|---|
| spec validator safe | {d['spec_validation']['safe']} |
| solver prompt categories | systematic {eq['prompt_categories']['systematic']}, generated {eq['prompt_categories']['generated']}, malformed {eq['prompt_categories']['malformed']} |
| solver prompts / mismatches | {eq['n_prompts']} / {eq['mismatches']} |
| dual-path solved prompts / mismatches | {eq['dual_path_checked']} / {eq['dual_path_mismatches']} |
| dual-path skipped (missing/empty path) | {eq['dual_path_skipped_missing_or_empty_path']} |
| cert valid cases / both certified | {cert['valid_cases_checked']} / {cert['valid_certified_by_both']} |
| cert mutations / both rejected | {cert['mutation_cases_checked']} / {cert['mutations_rejected_by_both']} |
| cert mismatches | {cert['mismatches']} |
| golden corpus json valid verified | {golden['valid_verified']}/{golden['n_valid']} |
| golden corpus json mutations rejected | {golden['mutated_rejected']}/{golden['n_mutated']} |
| malicious specs rejected (validator / executor) | {sec['rejected_by_validator']}/{sec['malicious_specs_n']} / {sec['rejected_by_executor']}/{sec['malicious_specs_n']} |
| forbidden static calls / imports | {len(sec['static_scan']['forbidden_call_nodes'])} / {len(sec['static_scan']['forbidden_module_imports'])} |
| builtins eval/exec monkeypatched execution | {sec['builtins_eval_exec_monkeypatched_ok']} |
| injection prompt equivalent/rejected | {sec['injection_prompt_equivalent']} / {sec['injection_prompt_rejected']} |
| existing json_query digest unchanged | {d['invariants']['existing_json_query_digest_unchanged']} |
| existing date_arith / unit_convert digests unchanged | {d['invariants']['existing_date_arith_digest_unchanged']} / {d['invariants']['existing_unit_convert_digest_unchanged']} |
| sealed source manifest still verifies | {d['invariants']['sealed_source_manifest_still_verifies']} |
| manifest declarative spec bound | {man['pre_receipt_integrity']['ok']} |
| spec digest tamper rejected / wrong binding rejected | {man['spec_digest_tamper_rejected']} / {man['wrong_core_binding_rejected']} |
| spec tamper changes program_digest | {man['tampered_spec_changes_program_digest']} |
| served receipts certified & offline verified | {srv['n_served']} / {srv['n_items']} |
| workspace DB CLI verify | {srv['workspace_db_cli_verify']} |
| final manifest integrity | {man.get('final_integrity', {}).get('ok')} |
| wall time (CPU) | {d['wall_time_s']} s |
- Existing `json_query` core spec digest:
  `{d['existing_core_spec_sha256']}` (matches sealed
  `{d['sealed_json_query_core_spec_sha256']}`).
- Program digest: `{man['program_digest']}`.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_28_declarative_json_expansion.md").write_text(text, encoding="utf-8")


def declarative_regex_expansion_report() -> None:
    d = _load("t9_29_declarative_regex_expansion/report.json")
    eq, cert, golden, sec, man, srv = (
        d["equivalence"], d["certification_equivalence"], d["golden_corpus"],
        d["security"], d["manifest"], d["serving"],
    )
    text = f"""# TODO10 W7 R4d — Declarative core expansion (`regex_extract`): {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_29_declarative_regex_expansion/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`control_program_manifest.json`.
The existing `{d['core_id']}` exact core is expressed as a JSON-only
`{d['spec_format']}` spec (`spec_sha256={d['spec_sha256']}`) with a static
pattern table, line-prefix extraction, and safe `regex_findall`/`join`/`strip`/
`after`/`first_line` expressions in the fixed whitelisted interpreter. No
existing core spec digest or manifest changed.
| check | result |
|---|---|
| spec validator safe | {d['spec_validation']['safe']} |
| solver prompt categories | systematic {eq['prompt_categories']['systematic']}, generated {eq['prompt_categories']['generated']}, malformed {eq['prompt_categories']['malformed']} |
| solver prompts / mismatches | {eq['n_prompts']} / {eq['mismatches']} |
| dual-path solved prompts / mismatches | {eq['dual_path_checked']} / {eq['dual_path_mismatches']} |
| cert valid cases / both certified | {cert['valid_cases_checked']} / {cert['valid_certified_by_both']} |
| cert mutations / both rejected | {cert['mutation_cases_checked']} / {cert['mutations_rejected_by_both']} |
| cert mismatches | {cert['mismatches']} |
| golden corpus regex valid verified | {golden['valid_verified']}/{golden['n_valid']} |
| golden corpus regex mutations rejected | {golden['mutated_rejected']}/{golden['n_mutated']} |
| malicious specs rejected (validator / executor) | {sec['rejected_by_validator']}/{sec['malicious_specs_n']} / {sec['rejected_by_executor']}/{sec['malicious_specs_n']} |
| forbidden static calls / imports | {len(sec['static_scan']['forbidden_call_nodes'])} / {len(sec['static_scan']['forbidden_module_imports'])} |
| builtins eval/exec monkeypatched execution | {sec['builtins_eval_exec_monkeypatched_ok']} |
| injection prompt equivalent/rejected | {sec['injection_prompt_equivalent']} / {sec['injection_prompt_rejected']} |
| existing regex_extract digest unchanged | {d['invariants']['existing_regex_extract_digest_unchanged']} |
| existing json/date/unit digests unchanged | {d['invariants']['existing_json_query_digest_unchanged']} / {d['invariants']['existing_date_arith_digest_unchanged']} / {d['invariants']['existing_unit_convert_digest_unchanged']} |
| sealed source manifest still verifies | {d['invariants']['sealed_source_manifest_still_verifies']} |
| manifest declarative spec bound | {man['pre_receipt_integrity']['ok']} |
| spec digest tamper rejected / wrong binding rejected | {man['spec_digest_tamper_rejected']} / {man['wrong_core_binding_rejected']} |
| spec tamper changes program_digest | {man['tampered_spec_changes_program_digest']} |
| served receipts certified & offline verified | {srv['n_served']} / {srv['n_items']} |
| workspace DB CLI verify | {srv['workspace_db_cli_verify']} |
| final manifest integrity | {man.get('final_integrity', {}).get('ok')} |
| wall time (CPU) | {d['wall_time_s']} s |
- Existing `regex_extract` core spec digest:
  `{d['existing_core_spec_sha256']}` (matches sealed
  `{d['sealed_regex_extract_core_spec_sha256']}`).
- Program digest: `{man['program_digest']}`.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_29_declarative_regex_expansion.md").write_text(text, encoding="utf-8")


def declarative_ast_expansion_report() -> None:
    d = _load("t9_30_declarative_ast_expansion/report.json")
    eq, cert, golden, sec, man, srv = (
        d["equivalence"], d["certification_equivalence"], d["golden_corpus"],
        d["security"], d["manifest"], d["serving"],
    )
    text = f"""# TODO10 W8 R4e — Declarative core expansion (`py_ast_eval`): {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_30_declarative_ast_expansion/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`control_program_manifest.json`.
The existing `{d['core_id']}` exact core is expressed as a JSON-only
`{d['spec_format']}` spec (`spec_sha256={d['spec_sha256']}`) using a
whitelisted arithmetic tokenizer/parser primitive with two independent
evaluators (float + exact Fraction) and safe first-line/after/strip
expressions in the fixed interpreter. No existing core spec digest or manifest
changed.
| check | result |
|---|---|
| spec validator safe | {d['spec_validation']['safe']} |
| solver prompt categories | systematic {eq['prompt_categories']['systematic']}, generated {eq['prompt_categories']['generated']}, malformed {eq['prompt_categories']['malformed']} |
| solver prompts / mismatches | {eq['n_prompts']} / {eq['mismatches']} |
| dual-path solved prompts / mismatches | {eq['dual_path_checked']} / {eq['dual_path_mismatches']} |
| dual-path skipped (exponent notation) | {eq['dual_path_skipped_exponent_notation']} |
| cert valid cases / both certified | {cert['valid_cases_checked']} / {cert['valid_certified_by_both']} |
| cert mutations / both rejected | {cert['mutation_cases_checked']} / {cert['mutations_rejected_by_both']} |
| cert mismatches | {cert['mismatches']} |
| golden corpus ast valid verified | {golden['valid_verified']}/{golden['n_valid']} |
| golden corpus ast mutations rejected | {golden['mutated_rejected']}/{golden['n_mutated']} |
| malicious specs rejected (validator / executor) | {sec['rejected_by_validator']}/{sec['malicious_specs_n']} / {sec['rejected_by_executor']}/{sec['malicious_specs_n']} |
| forbidden static calls / imports | {len(sec['static_scan']['forbidden_call_nodes'])} / {len(sec['static_scan']['forbidden_module_imports'])} |
| builtins eval/exec monkeypatched execution | {sec['builtins_eval_exec_monkeypatched_ok']} |
| injection prompt equivalent/rejected | {sec['injection_prompt_equivalent']} / {sec['injection_prompt_rejected']} |
| existing py_ast_eval digest unchanged | {d['invariants']['existing_py_ast_eval_digest_unchanged']} |
| existing regex/json/date/unit digests unchanged | {d['invariants']['existing_regex_extract_digest_unchanged']} / {d['invariants']['existing_json_query_digest_unchanged']} / {d['invariants']['existing_date_arith_digest_unchanged']} / {d['invariants']['existing_unit_convert_digest_unchanged']} |
| sealed source manifest still verifies | {d['invariants']['sealed_source_manifest_still_verifies']} |
| manifest declarative spec bound | {man['pre_receipt_integrity']['ok']} |
| spec digest tamper rejected / wrong binding rejected | {man['spec_digest_tamper_rejected']} / {man['wrong_core_binding_rejected']} |
| spec tamper changes program_digest | {man['tampered_spec_changes_program_digest']} |
| served receipts certified & offline verified | {srv['n_served']} / {srv['n_items']} |
| workspace DB CLI verify | {srv['workspace_db_cli_verify']} |
| final manifest integrity | {man.get('final_integrity', {}).get('ok')} |
| wall time (CPU) | {d['wall_time_s']} s |
- Existing `py_ast_eval` core spec digest:
  `{d['existing_core_spec_sha256']}` (matches sealed
  `{d['sealed_py_ast_eval_core_spec_sha256']}`).
- Program digest: `{man['program_digest']}`.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_30_declarative_ast_expansion.md").write_text(
        text, encoding="utf-8"
    )


def declarative_cidr_expansion_report() -> None:
    d = _load("t9_31_declarative_cidr_expansion/report.json")
    eq, cert, golden, sec, man, srv = (
        d["equivalence"], d["certification_equivalence"], d["golden_corpus"],
        d["security"], d["manifest"], d["serving"],
    )
    text = f"""# TODO10 W9 R4f — Declarative core expansion (`cidr_arith`): {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_31_declarative_cidr_expansion/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`control_manifest.json` / `control_program_manifest.json`, plus frozen offline
`receipts/valid/` and `receipts/mutated/` JSON files.
The existing `{d['core_id']}` exact core is expressed as a JSON-only
`{d['spec_format']}` spec (`spec_sha256={d['spec_sha256']}`) using whitelisted
`ipaddress` and sorted-field primitives in the fixed interpreter. No existing
core spec digest or manifest changed.
| check | result |
|---|---|
| spec validator safe | {d['spec_validation']['safe']} |
| solver prompt categories | systematic {eq['prompt_categories']['systematic']}, generated {eq['prompt_categories']['generated']}, malformed {eq['prompt_categories']['malformed']} |
| solver prompts / mismatches | {eq['n_prompts']} / {eq['mismatches']} |
| dual-path solved prompts / mismatches | {eq['dual_path_checked']} / {eq['dual_path_mismatches']} |
| cert valid cases / both certified | {cert['valid_cases_checked']} / {cert['valid_certified_by_both']} |
| cert mutations / both rejected | {cert['mutation_cases_checked']} / {cert['mutations_rejected_by_both']} |
| cert mismatches | {cert['mismatches']} |
| frozen cidr valid receipts verified | {golden['valid_verified']}/{golden['n_valid']} |
| frozen cidr mutations rejected | {golden['mutated_rejected']}/{golden['n_mutated']} |
| malicious specs rejected (validator / executor) | {sec['rejected_by_validator']}/{sec['malicious_specs_n']} / {sec['rejected_by_executor']}/{sec['malicious_specs_n']} |
| forbidden static calls / imports | {len(sec['static_scan']['forbidden_call_nodes'])} / {len(sec['static_scan']['forbidden_module_imports'])} |
| builtins eval/exec monkeypatched execution | {sec['builtins_eval_exec_monkeypatched_ok']} |
| injection prompt equivalent/rejected | {sec['injection_prompt_equivalent']} / {sec['injection_prompt_rejected']} |
| existing cidr_arith digest unchanged | {d['invariants']['existing_cidr_arith_digest_unchanged']} |
| other existing digests unchanged | {d['invariants']['existing_py_ast_eval_digest_unchanged']} / {d['invariants']['existing_regex_extract_digest_unchanged']} / {d['invariants']['existing_json_query_digest_unchanged']} / {d['invariants']['existing_date_arith_digest_unchanged']} / {d['invariants']['existing_unit_convert_digest_unchanged']} |
| sealed source manifest still verifies | {d['invariants']['sealed_source_manifest_still_verifies']} |
| manifest declarative spec bound | {man['pre_receipt_integrity']['ok']} |
| spec digest tamper rejected / wrong binding rejected | {man['spec_digest_tamper_rejected']} / {man['wrong_core_binding_rejected']} |
| spec tamper changes program_digest | {man['tampered_spec_changes_program_digest']} |
| served receipts certified & offline verified | {srv['n_served']} / {srv['n_items']} |
| workspace DB CLI verify | {srv['workspace_db_cli_verify']} |
| final manifest integrity | {man.get('final_integrity', {}).get('ok')} |
| wall time (CPU) | {d['wall_time_s']} s |
- Existing `cidr_arith` core spec digest:
  `{d['existing_core_spec_sha256']}` (matches sealed
  `{d['sealed_cidr_arith_core_spec_sha256']}`).
- Program digest: `{man['program_digest']}`.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_31_declarative_cidr_expansion.md").write_text(
        text, encoding="utf-8"
    )


def declarative_sql_expansion_report() -> None:
    d = _load("t9_32_declarative_sql_expansion/report.json")
    eq, cert, golden, sec, man, srv = (
        d["equivalence"], d["certification_equivalence"], d["golden_corpus"],
        d["security"], d["manifest"], d["serving"],
    )
    text = f"""# TODO10 W10 R4g — Declarative core expansion (`sql_query`): {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_32_declarative_sql_expansion/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`control_program_manifest.json`, plus frozen offline `receipts/valid/` and
`receipts/mutated/` JSON files.
The existing `{d['core_id']}` exact core is expressed as a JSON-only
`{d['spec_format']}` spec (`spec_sha256={d['spec_sha256']}`) using whitelisted
in-memory read-only SQLite and payload parsing primitives in the fixed
interpreter. No existing core spec digest or manifest changed.
| check | result |
|---|---|
| spec validator safe | {d['spec_validation']['safe']} |
| solver prompt categories | systematic {eq['prompt_categories']['systematic']}, generated {eq['prompt_categories']['generated']}, malformed {eq['prompt_categories']['malformed']} |
| solver prompts / mismatches | {eq['n_prompts']} / {eq['mismatches']} |
| dual-path solved prompts / mismatches | {eq['dual_path_checked']} / {eq['dual_path_mismatches']} |
| cert valid cases / both certified | {cert['valid_cases_checked']} / {cert['valid_certified_by_both']} |
| cert mutations / both rejected | {cert['mutation_cases_checked']} / {cert['mutations_rejected_by_both']} |
| cert mismatches | {cert['mismatches']} |
| frozen sql valid receipts verified | {golden['valid_verified']}/{golden['n_valid']} |
| frozen sql mutations rejected | {golden['mutated_rejected']}/{golden['n_mutated']} |
| malicious specs rejected (validator / executor) | {sec['rejected_by_validator']}/{sec['malicious_specs_n']} / {sec['rejected_by_executor']}/{sec['malicious_specs_n']} |
| forbidden static calls / imports | {len(sec['static_scan']['forbidden_call_nodes'])} / {len(sec['static_scan']['forbidden_module_imports'])} |
| builtins eval/exec monkeypatched execution | {sec['builtins_eval_exec_monkeypatched_ok']} |
| injection prompt equivalent/rejected | {sec['injection_prompt_equivalent']} / {sec['injection_prompt_rejected']} |
| existing sql_query digest unchanged | {d['invariants']['existing_sql_query_digest_unchanged']} |
| existing cidr_arith digest unchanged | {d['invariants']['existing_cidr_arith_digest_unchanged']} |
| other existing digests unchanged | {d['invariants']['existing_py_ast_eval_digest_unchanged']} / {d['invariants']['existing_regex_extract_digest_unchanged']} / {d['invariants']['existing_json_query_digest_unchanged']} / {d['invariants']['existing_date_arith_digest_unchanged']} / {d['invariants']['existing_unit_convert_digest_unchanged']} |
| sealed source manifest still verifies | {d['invariants']['sealed_source_manifest_still_verifies']} |
| manifest declarative spec bound | {man['pre_receipt_integrity']['ok']} |
| spec digest tamper rejected / wrong binding rejected | {man['spec_digest_tamper_rejected']} / {man['wrong_core_binding_rejected']} |
| spec tamper changes program_digest | {man['tampered_spec_changes_program_digest']} |
| served receipts certified & offline verified | {srv['n_served']} / {srv['n_items']} |
| workspace DB CLI verify | {srv['workspace_db_cli_verify']} |
| final manifest integrity | {man.get('final_integrity', {}).get('ok')} |
| wall time (CPU) | {d['wall_time_s']} s |
- Existing `sql_query` core spec digest:
  `{d['existing_core_spec_sha256']}` (matches sealed
  `{d['sealed_sql_query_core_spec_sha256']}`).
- Program digest: `{man['program_digest']}`.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_32_declarative_sql_expansion.md").write_text(
        text, encoding="utf-8"
    )


def branching_pipelines_report() -> None:
    d = _load("t9_33_branching_pipelines/report.json")
    ex, gold, cli, mt = (
        d["execution"], d["golden_corpus"], d["cli"], d["manifest_tamper"],
    )
    text = f"""# TODO10 W11 C6 — Branching pipelines: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_33_branching_pipelines/run.db`
(receipt `{d['receipt_sha256']}`), `control_program_manifest.json`,
`cli_branch_receipt.json`, plus frozen offline `receipts/valid/` (7) and
`receipts/mutated/` (12).
Manifest-authorized pipelines now support deterministic nested branches on a
field or the previous certified answer (`equals`/`prefix`/`in`; ≤4 nested
levels, ≤64 nodes, unique branch ids). Linear `organforge-pipeline-receipt-v1`
receipts are unchanged; branching emits v2 receipts with a replay-checked
decision log (node/parent/rule/value/prev-link/order) bound by the receipt hash.
| check | result |
|---|---|
| source manifest still verifies | {d['invariants']['source_manifest_still_verifies']} |
| existing linear receipts verified | {d['existing_pipeline_receipts']['verified']}/{d['existing_pipeline_receipts']['n']} |
| existing core-specs digest unchanged | {d['invariants']['existing_core_specs_digest_unchanged']} |
| branch specs validate | {d['invariants']['branch_specs_validate']} |
| generated branch cases certified | {ex['n_certified']}/{ex['n_cases']} (dates {ex['n_dates']}, metrics {ex['n_metrics']}) |
| wrong certified / route mismatches | {ex['wrong_certified']} / {ex['route_mismatches']} |
| branch receipts verified offline | {ex['n_cases'] - ex['offline_verify_failures']}/{ex['n_cases']} |
| negative branch cases rejected | {d['invariants']['negative_branch_cases_rejected']} |
| batch equals sequential receipts | {d['invariants']['batch_matches_sequential_receipts']} |
| frozen valid branch receipts verified | {gold['valid_verified']}/{gold['n_valid']} |
| frozen mutated branch receipts rejected | {gold['mutated_rejected']}/{gold['n_mutated']} |
| CLI plan branch + offline verify | {cli['capability_plan_branch_rc']} / {cli['standalone_branch_receipt_verify_rc']} |
| frozen valid CLI verify | {cli['frozen_valid_cli_verify_all']} ({cli['frozen_valid_cli_count']}) |
| manifest branch core tamper rejected | {not mt['core_tamper_integrity_ok']} |
| manifest branch rule tamper rejected | {not mt['rule_tamper_integrity_ok']} |
| manifest duplicate branch id rejected | {not mt['duplicate_id_integrity_ok']} |
| manifest pipeline token tamper rejected | {not mt['pipeline_token_tamper_ok']} |
| limited core-refs / tampered branch exec rejected | `{mt['limited_core_refs_reason']}` / `{mt['tampered_branch_exec_reason']}` |
| final manifest integrity | {d.get('manifest_final_integrity', {}).get('ok')} |
| wall time (CPU) | {d['wall_time_s']} s |
- Program digest: `{d['program_digest']}`.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_33_branching_pipelines.md").write_text(text, encoding="utf-8")


def declarative_boolean_expansion_report() -> None:
    d = _load("t9_34_declarative_boolean_expansion/report.json")
    eq, cert, gcb, golden, sec, man, srv = (
        d["equivalence"], d["certification_equivalence"],
        d["golden_corpus_boolean"], d["golden_corpus"], d["security"],
        d["manifest"], d["serving"],
    )
    ast_eq = eq["per_core"]["ast_boolean"]
    bbh_eq = eq["per_core"]["bbh_boolean"]
    text = f"""# TODO10 W12 R4h — Declarative boolean curriculum expansion: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_34_declarative_boolean_expansion/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`control_program_manifest.json`, plus frozen offline `receipts/valid/` (4) and
`receipts/mutated/` (14).
Existing `ast_boolean` (`spec_sha256={d['spec_sha256']['ast_boolean']}`) and
`bbh_boolean` (`spec_sha256={d['spec_sha256']['bbh_boolean']}`) are expressed in
the JSON-only safe DSL using a safe boolean tokenizer with two independent
evaluators (recursive descent + shunting-yard) and generic line selection; no
`ast` import and no eval/exec/compile. Existing core-spec digests and the sealed
t9_16 manifest are unchanged.
| check | result |
|---|---|
| spec validator safe (both cores) | {d['spec_validation']['ast_boolean']['safe']} / {d['spec_validation']['bbh_boolean']['safe']} |
| ast_boolean prompts / mismatches | {ast_eq['n_prompts']} / {ast_eq['mismatches']} (systematic {ast_eq['prompt_categories']['systematic']}, generated {ast_eq['prompt_categories']['generated']}, malformed {ast_eq['prompt_categories']['malformed']}) |
| bbh_boolean prompts / mismatches | {bbh_eq['n_prompts']} / {bbh_eq['mismatches']} (systematic {bbh_eq['prompt_categories']['systematic']}, generated {bbh_eq['prompt_categories']['generated']}, malformed {bbh_eq['prompt_categories']['malformed']}) |
| dual-path solved prompts / mismatches | {eq['dual_path_checked']} / {eq['dual_path_mismatches']} |
| cert valid cases / both certified | {cert['valid_cases_checked']} / {cert['valid_certified_by_both']} |
| cert mutations / both rejected | {cert['mutation_cases_checked']} / {cert['mutations_rejected_by_both']} |
| cert mismatches | {cert['mismatches']} |
| existing boolean golden receipts verified | {gcb['valid_verified']}/{gcb['n_valid']} |
| existing boolean golden mutations rejected | {gcb['mutated_rejected']}/{gcb['n_mutated']} |
| frozen new receipts verified | {golden['valid_verified']}/{golden['n_valid']} |
| frozen new mutations rejected | {golden['mutated_rejected']}/{golden['n_mutated']} |
| malicious specs rejected (validator / executor) | {sec['rejected_by_validator']}/{sec['malicious_specs_n']} / {sec['rejected_by_executor']}/{sec['malicious_specs_n']} |
| forbidden static calls / imports | {len(sec['static_scan']['forbidden_call_nodes'])} / {len(sec['static_scan']['forbidden_module_imports'])} |
| builtins eval/exec monkeypatched execution | {sec['builtins_eval_exec_monkeypatched_ok']} |
| injection prompts equivalent/rejected | {sec['injection_prompts_equivalent']} / {sec['injection_prompts_rejected']} |
| existing ast_boolean digest unchanged | {d['invariants']['existing_ast_boolean_digest_unchanged']} |
| existing bbh_boolean digest unchanged | {d['invariants']['existing_bbh_boolean_digest_unchanged']} |
| all existing core digests unchanged | {d['invariants']['existing_all_core_spec_digests_unchanged']} |
| sealed source manifest still verifies | {d['invariants']['sealed_source_manifest_still_verifies']} |
| manifest declarative cores bound | {man['pre_receipt_integrity']['ok']} |
| spec digest tamper / wrong binding / cross binding rejected | {man['spec_digest_tamper_rejected']} / {man['wrong_core_binding_rejected']} / {man['cross_core_binding_rejected']} |
| spec tamper changes program_digest | {man['tampered_spec_changes_program_digest']} |
| served receipts certified & offline verified | {srv['n_served']} / {srv['n_items']} |
| workspace DB CLI verify | {srv['workspace_db_cli_verify']} |
| final manifest integrity | {man.get('final_integrity', {}).get('ok')} |
| wall time (CPU) | {d['wall_time_s']} s |
- Existing `ast_boolean` digest: `{d['existing_core_spec_sha256']['ast_boolean']}`.
- Existing `bbh_boolean` digest: `{d['existing_core_spec_sha256']['bbh_boolean']}`.
- Program digest: `{man['program_digest']}`.
- Certifier note: {cert['note']}.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_34_declarative_boolean_expansion.md").write_text(
        text, encoding="utf-8"
    )


def declarative_calendar_core_report() -> None:
    d = _load("t9_35_declarative_calendar_core/report.json")
    eq, cert, golden, sec, man, srv = (
        d["equivalence"], d["certification_equivalence"], d["golden_corpus"],
        d["security"], d["manifest"], d["serving"],
    )
    text = f"""# TODO10 W13 R4i/C4 — New declarative calendar/recurrence core: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_35_declarative_calendar_core/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`control_program_manifest.json`, plus frozen offline `receipts/valid/` (4) and
`receipts/mutated/` (14).
Admits a new exact core `{d['core_id']}` (selector `{d['selector_token']}`, core
spec digest `{d['core_spec_sha256']}`) with a hand-written oracle, independent
pure-arithmetic dual path, and JSON-only declarative spec
(`spec_sha256={d['spec_sha256']}`). Operations: weekday, month_days,
add_business_days, next_weekday, nth_weekday, month_shift, recurrence. Existing
12 core digests and sealed manifests are unchanged.
| check | result |
|---|---|
| spec validator safe | {d['spec_validation']['safe']} |
| new core selector unique | {d['invariants']['new_core_registered_with_unique_selector']} |
| solver prompt categories | systematic {eq['prompt_categories']['systematic']}, generated {eq['prompt_categories']['generated']}, malformed {eq['prompt_categories']['malformed']} |
| solver prompts / mismatches | {eq['n_prompts']} / {eq['mismatches']} |
| dual-path solved prompts / mismatches | {eq['dual_path_checked']} / {eq['dual_path_mismatches']} |
| cert valid cases / both certified | {cert['valid_cases_checked']} / {cert['valid_certified_by_both']} |
| cert mutations / both rejected | {cert['mutation_cases_checked']} / {cert['mutations_rejected_by_both']} |
| cert mismatches | {cert['mismatches']} |
| frozen calendar valid receipts verified | {golden['valid_verified']}/{golden['n_valid']} |
| frozen calendar mutations rejected | {golden['mutated_rejected']}/{golden['n_mutated']} |
| malicious specs rejected (validator / executor) | {sec['rejected_by_validator']}/{sec['malicious_specs_n']} / {sec['rejected_by_executor']}/{sec['malicious_specs_n']} |
| forbidden static calls / imports | {len(sec['static_scan']['forbidden_call_nodes'])} / {len(sec['static_scan']['forbidden_module_imports'])} |
| builtins eval/exec monkeypatched execution | {sec['builtins_eval_exec_monkeypatched_ok']} |
| injection prompt equivalent/rejected | {sec['injection_prompt_equivalent']} / {sec['injection_prompt_rejected']} |
| existing 12 core digests unchanged | {d['invariants']['existing_all_core_spec_digests_unchanged']} |
| existing sealed core-specs digest unchanged | {d['invariants']['existing_core_specs_digest_unchanged']} |
| sealed source manifest still verifies | {d['invariants']['sealed_source_manifest_still_verifies']} |
| manifest declarative core bound | {man['pre_receipt_integrity']['ok']} |
| spec digest tamper / wrong binding rejected | {man['spec_digest_tamper_rejected']} / {man['wrong_core_binding_rejected']} |
| spec tamper changes program_digest | {man['tampered_spec_changes_program_digest']} |
| spec tamper semantic mismatch detected | {man['tampered_spec_semantic_mismatch_detected']} |
| served receipts certified & offline verified | {srv['n_served']} / {srv['n_items']} |
| workspace DB CLI verify | {srv['workspace_db_cli_verify']} |
| final manifest integrity | {man.get('final_integrity', {}).get('ok')} |
| wall time (CPU) | {d['wall_time_s']} s |
- Program digest: `{man['program_digest']}`.
- Core refs: {', '.join(man['core_refs'])}.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_35_declarative_calendar_core.md").write_text(
        text, encoding="utf-8"
    )


def unified_core_runtime_report() -> None:
    d = _load("t9_36_unified_core_runtime/report.json")
    eq = d["mode_equivalence"]
    cert = d["certification_equivalence"]
    dual = d["dual_abstention"]
    sec = d["security"]
    parity = d["parity"]
    legacy = d["legacy"]
    man = d["manifest"]
    text = f"""# TODO10 W14 T9_36 — Unified core runtime: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_36_unified_core_runtime/run.db`
(receipt `{d['receipt_sha256']}`), `workspace/db.sqlite`,
`control_program_manifest.json`. One manifest-driven `CoreRuntime` executes
all {len(d['declarative_cores'])} declarative specs in `incumbent`,
`declarative`, and `dual` modes and emits typed solve/verify/describe/replay
envelopes with optional receipt metadata (`execution_path`, `spec_sha256`,
`dual_check`); legacy manifests, receipts, and golden corpora are unchanged.
| check | result |
|---|---|
| prompts across systematic/generated/malformed | {eq['total_prompts']} |
| cross-mode solver/status mismatches | {eq['mismatches']} |
| certification valid / mutations checked | {cert['valid_checked']} / {cert['mutations_checked']} |
| cross-mode certification mismatches | {cert['mismatches']} |
| forced dual disagreement all abstain | {dual['forced_all_abstain']} |
| tampered declarative spec dual no-fallback | {dual['tampered_spec']['no_fallback']} |
| declarative error in dual abstains | {dual['declarative_error_dual']['abstains']} |
| malicious specs validator / runtime rejected | {sec['validator_rejected']} / {sec['runtime_rejected']} of {sec['malicious_specs_n']} |
| malicious-spec escapes | {len(sec['escapes'])} |
| spec digest mismatch rejected | {sec['digest_mismatch_rejected']} |
| legacy manifests verify | {legacy['manifests']['ok']} ({legacy['manifests']['n']}) |
| legacy golden valid receipts verify | {legacy['golden_corpus']['verified']}/{legacy['golden_corpus']['n_valid']} |
| legacy receipt without optional fields verifies | {legacy['legacy_receipt_without_optional_fields']} |
| service/pipeline parity rows | {sum(1 for r in parity['service_pipeline'] if r['ok'])}/{len(parity['service_pipeline'])} |
| CLI execute parity rows | {sum(1 for r in parity['cli_execute'] if r['ok'])}/{len(parity['cli_execute'])} |
| CLI solve/describe/serve/pipeline parity | {parity['cli_solve_ok']}/{parity['cli_describe_ok']}/{parity['cli_serve_ok']}/{parity['cli_pipeline_ok']} |
| wrong certified answers | {parity['wrong_certified']} |
| manifest execution modes | {man['execution_modes']} |
| final manifest integrity | {man.get('final_integrity', {}).get('ok')} |
| wall time (CPU) | {d['wall_time_s']} s |
- Program digest: `{man['program_digest']}`.
- Core refs: {', '.join(man['core_refs'])}.
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_36_unified_core_runtime.md").write_text(
        text, encoding="utf-8"
    )


def reasoner_verifier_loop_report() -> None:
    d = _load("t9_37_reasoner_verifier_loop/report.json")
    replay = d["sealed_oracle_replay"]
    cand = d["candidate_verification"]
    adv = d["adversarial"]
    mock = d["mock_reasoner"]
    trace = d["trace"]
    cards = d["capability_cards"]
    text = f"""# TODO10 W14 T9_37 — Reasoner/verifier loop: {d['verdict']}
Sealed evidence: `artifacts/todo9/t9_37_reasoner_verifier_loop/run.db`
(receipt `{d['receipt_sha256']}`), `trace_proof.json`. Manifest-driven
delegate (`solve`), verify/repair (`verify(candidate)`), gsm8k gold-rationale
verification, capability cards/tool schemas, and domain-separated Merkle trace
aggregation are verified against sealed golden corpora.
| check | result |
|---|---|
| capability cards / tool schemas | {cards['n_cores']} cores / {cards['n_tools']} tools |
| cards generated from manifest | {cards['manifest_driven_ok']} |
| sealed oracle replay valid / mutated match | {replay['valid_accepted']}/{replay['valid_total']} valid, {replay['mutated_rejected']}/{replay['mutated_total']} mutated |
| sealed oracle replay mismatches | {replay['mismatches']} |
| verify(candidate) valid accepted | {cand['valid_accepted']}/{cand['valid_checked']} |
| verify(candidate) mutated rejected | {cand['mutated_rejected']}/{cand['mutated_checked']} |
| verify(candidate) wrong acceptances | {cand['wrong_acceptances']} |
| gsm8k gold rationale valid accepted | {cand['gsm8k_valid_accepted']}/{cand['gsm8k_valid_checked']} |
| gsm8k mutated rationale rejected | {cand['gsm8k_mutated_rejected']}/{cand['gsm8k_mutated_checked']} |
| adversarial candidates rejected | {adv['rejected']}/{adv['n']} |
| deterministic abstain reasons | {adv['deterministic_abstain_reasons']} |
| mock baseline success | {mock['baseline_success']}/{mock['n_eval']} |
| mock delegation success | {mock['delegation_success']}/{mock['n_eval']} (wrong certified {mock['delegation_wrong_certified']}) |
| mock repair success | {mock['repair_success']}/{mock['n_eval']} (intercepted {mock['repair_intercepted']}/{mock['repair_attempts']}, wrong certified {mock['repair_wrong_certified']}) |
| trace entries / root | {trace['tree_size']} / `{trace['root']}` |
| trace proof verifies offline | {trace['verified_offline']} |
| trace tamper rejected | {trace['tamper_rejected']}/{trace['tamper_cases']} |
| wall time (CPU) | {d['wall_time_s']} s |
Invariants: {_table([(k, v) for k, v in d['invariants'].items()])}
"""
    (ART / "t9_37_reasoner_verifier_loop.md").write_text(
        text, encoding="utf-8"
    )


def main() -> int:
    cpr_report()
    portability_report()
    economics_report()
    trust_report()
    selector_robustness_report()
    receipt_serving_report()
    expanded_cores_report()
    standalone_receipts_report()
    pipelines_report()
    golden_receipts_report()
    dual_core_report()
    ops_cores_report()
    pipeline_planner_report()
    paraphrase_robustness_report()
    merkle_receipts_report()
    multi_host_agreement_report()
    manifest_signing_report()
    risk_coverage_report()
    serving_sla_report()
    measured_energy_report()
    noisy_selector_report()
    declarative_core_report()
    declarative_expansion_report()
    declarative_json_expansion_report()
    declarative_regex_expansion_report()
    declarative_ast_expansion_report()
    declarative_cidr_expansion_report()
    declarative_sql_expansion_report()
    branching_pipelines_report()
    declarative_boolean_expansion_report()
    declarative_calendar_core_report()
    unified_core_runtime_report()
    reasoner_verifier_loop_report()
    print("wrote t9_5_cpr.md through t9_37_reasoner_verifier_loop.md")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
