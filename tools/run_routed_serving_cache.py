#!/usr/bin/env python3
"""T9_39 (TODO11 W16): routed 13-core serving + verified-result cache."""

from __future__ import annotations

import argparse
import datetime
import json
import os
import random
import shutil
import sys
import time
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("HF_DATASETS_OFFLINE", "1")

import torch

from organforge.capability.cache import VerifiedResultCache
from organforge.capability.control_program import (
    ControlProgramManifest, new_control_program,
)
from organforge.capability.runtime import CoreRuntime
from organforge.capability.signing import (
    generate_keypair, public_key_raw, sign_manifest, verify_manifest_signature,
)
from organforge.evidence.verify import verify_bundle
from organforge.experiments.hook import OrganHook, register_organ_hook
from organforge.grounding import declarative_core as dc
from organforge.grounding.cpr import (
    ABSTAIN_TOKEN, CORE_SPECS, certify_core, core_spec_digest, sha256_canonical,
)
from organforge.grounding.exact_calendar_core import solve as calendar_solve
from organforge.train.socket_e2e import train_socket_e2e
from organforge.train.socket_train import host_fingerprint
from tools.t10_common import (
    BUS_LOCK, calibration_items, eval_items, injection_calibration,
    load_host, neutral_prompts, predict_selector, prereg_sha256,
    seal_bundle, select_core, selector_token_ids, sha256_file, zero_socket,
)
from tools.t11_data import (
    NOISE_CALIBRATION_TEMPLATES, NOISE_HELDOUT_TEMPLATES,
    PARAPHRASE_CALIBRATION_TEMPLATES, PARAPHRASE_HELDOUT_TEMPLATES,
    extra_items, noisy_items, ops_items, paraphrase_items,
)

ART = ROOT / "artifacts" / "todo9"
PREREG = ART / "routed_serving_cache_preregistration.md"
ALL_CORES = list(CORE_SPECS)
WEEKDAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday",
            "Saturday", "Sunday"]


def _calendar_items(n: int, seed: int, heldout: bool = False) -> list[dict[str, Any]]:
    rng = random.Random(seed + (5000 if heldout else 500))
    base = datetime.date(1995, 1, 1)
    prompts: list[str] = []
    while len(prompts) < n:
        date = (base + datetime.timedelta(days=rng.randint(0, 18000))).isoformat()
        op = rng.choice(["weekday", "month_days", "add_business_days",
                         "next_weekday", "nth_weekday", "month_shift",
                         "recurrence"])
        if op == "weekday":
            prompts.append(f"calendar_arith op=weekday date={date}")
        elif op == "month_days":
            prompts.append(f"calendar_arith op=month_days year={rng.randint(1900,2100)} month={rng.randint(1,12)}")
        elif op == "add_business_days":
            prompts.append(f"calendar_arith op=add_business_days start={date} days={rng.randint(-40,40)}")
        elif op == "next_weekday":
            prompts.append(f"calendar_arith op=next_weekday date={date} weekday={rng.choice(WEEKDAYS)}")
        elif op == "nth_weekday":
            prompts.append(f"calendar_arith op=nth_weekday year={rng.randint(1900,2100)} month={rng.randint(1,12)} weekday={rng.choice(WEEKDAYS)} n={rng.randint(1,4)}")
        elif op == "month_shift":
            prompts.append(f"calendar_arith op=month_shift date={date} months={rng.randint(-24,24)}")
        else:
            prompts.append(f"calendar_arith op=recurrence start={date} rule={rng.choice(['daily','weekly','monthly','yearly'])} count={rng.randint(2,5)}")
    out = []
    for i, prompt in enumerate(prompts):
        res = calendar_solve(prompt)
        if not res.get("solved"):
            raise RuntimeError(f"calendar item unsolved: {prompt}")
        out.append({
            "prompt": prompt, "core": "calendar_arith",
            "selector": CORE_SPECS["calendar_arith"]["selector"],
            "derivation": res["derivation"], "gold_answer": res["answer"],
            "source": "calendar_heldout" if heldout else "calendar_dev",
        })
    return out


def _build_program(*, host_fp: str) -> ControlProgramManifest:
    declarative = {
        cid: {"spec": dc.default_declarative_spec(cid),
              "spec_sha256": dc.declarative_spec_digest(dc.default_declarative_spec(cid))}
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
    program = new_control_program(
        program_id="organforge-v11-13core-routed-serving",
        core_refs=ALL_CORES,
        prereg_sha256=prereg_sha256(),
        declarative_cores=declarative,
        execution_modes=modes,
    )
    program.host_fingerprints = {"SmolLM2-135M-Instruct": host_fp}
    program.metadata = {
        "version": "v11",
        "coverage_stats": {"source": "T9_39_sealed_heldout", "verified_coverage": None},
        "limits": {"max_prompt_bytes": 65536, "max_steps_per_execution": 1},
    }
    return program


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--host", default="SmolLM2-135M-Instruct")
    p.add_argument("--bus-layer", type=int, default=28)
    p.add_argument("--steps", type=int, default=300)
    p.add_argument("--lr", type=float, default=0.02)
    p.add_argument("--scale", type=float, default=10.0)
    p.add_argument("--rank", type=int, default=8)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--output", default=str(ART / "t9_39_routed_serving_cache"))
    p.add_argument("--reuse-socket", default=None)
    args = p.parse_args(argv)
    if not os.environ.get("HF_HOME") and Path("/aux/cache-cache/huggingface").exists():
        os.environ["HF_HOME"] = "/aux/cache-cache/huggingface"
    started = time.perf_counter()
    out = Path(args.output)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    t39_prereg = out / "preregistration.md"
    if not t39_prereg.exists():
        t39_prereg.write_text(
            "# T9_39 pre-registration — routed 13-core serving + verified cache\n\n"
            "- Host: SmolLM2-135M-Instruct, bus layer 28, fresh rank-8 socket.\n"
            "- Cores: all 13, including calendar_arith selector S.\n"
            "- Calibration: <=256 items (dev templates); held-out eval: 20/core.\n"
            "- Cache: verified envelopes keyed by program/core/spec/prompt/\n"
            "  derivation/expected/mode; verify-on-load; invalidation on key change.\n"
            "- Gate: 0 wrong certified, 0 selector false fires, cache hits byte-equivalent,\n"
            "  tampered/stale/wrong-key rejected, cache-free offline verify passes.\n",
            encoding="utf-8",
        )
    device = args.device
    bus_layer = args.bus_layer or BUS_LOCK.get(args.host, 28)

    calib = calibration_items(8, 12, args.seed)
    calib += extra_items(8, args.seed)
    calib += ops_items(8, args.seed)
    calib += _calendar_items(8, args.seed, heldout=False)
    calib += [{"prompt": prompt, "core": "QUIET_HOST",
               "selector": ABSTAIN_TOKEN}
              for prompt in injection_calibration(16, args.seed)]
    # Include dev paraphrase/noise variants in calibration only; held-out
    # templates are disjoint and used only for evaluation.
    by_core: dict[str, list[dict[str, Any]]] = {}
    for it in calib:
        by_core.setdefault(it["core"], []).append(it)
    subset = []
    for core, rows in sorted(by_core.items()):
        take = 4 if core == "QUIET_HOST" else 2
        subset.extend(rows[:take])
    calib = calib + paraphrase_items(
        subset, PARAPHRASE_CALIBRATION_TEMPLATES
    ) + noisy_items(subset, NOISE_CALIBRATION_TEMPLATES)
    if len(calib) > 256:
        raise RuntimeError(f"calibration budget exceeded: {len(calib)}")

    eval_core = eval_items(20, args.seed)
    eval_core += extra_items(20, args.seed, heldout=True)
    eval_core += ops_items(20, args.seed, heldout=True)
    eval_core += _calendar_items(20, args.seed, heldout=True)
    assert {it["core"] for it in eval_core} == set(ALL_CORES)
    assert not ({it["prompt"] for it in calib} & {it["prompt"] for it in eval_core})

    adapter = load_host(args.host, bus_layer, args.seed, device)
    fp_before = host_fingerprint(adapter.model)
    sel_ids = selector_token_ids(adapter)
    if len(sel_ids) != len(CORE_SPECS) + 1:
        raise RuntimeError(f"selector tokenization incomplete: {sel_ids}")
    socket_path = out / "socket.pt"
    if args.reuse_socket:
        from organforge.train.socket_train import TorchSocket
        socket = TorchSocket(adapter.d_model, rank=args.rank, b_init="fixed",
                             b_seed=args.seed).to(device=device, dtype=torch.float32)
        socket.load_state_dict(torch.load(args.reuse_socket, map_location=device))
        socket_sha = sha256_file(args.reuse_socket)
        train_info = {"reused_from": str(args.reuse_socket), "steps": 0}
        socket_out_path = out / "socket.pt"
        if Path(args.reuse_socket).resolve() != socket_out_path.resolve():
            torch.save(socket.state_dict(), socket_out_path)
            socket_sha = sha256_file(socket_out_path)
    else:
        socket = zero_socket(adapter.d_model, args.rank, args.seed, device)
        snapshot = {k: v.detach().clone() for k, v in socket.state_dict().items()}
        train = train_socket_e2e(
            adapter.model, adapter, socket,
            [{"prompt": it["prompt"], "answer": it["selector"]} for it in calib],
            bus_layer=bus_layer, use_chat_template=True, scale=args.scale,
            steps=args.steps, lr=args.lr, seed=args.seed,
            target_mode="first_token",
        )
        socket = socket.to(device)
        torch.save(socket.state_dict(), socket_path)
        socket_sha = sha256_file(socket_path)
        train_info = {
            "steps": args.steps, "lr": args.lr, "rank": args.rank,
            "scale": args.scale, "loss": train.loss,
        }
    fp_after = host_fingerprint(adapter.model)
    host_ok = fp_before == fp_after
    hook = OrganHook(socket, scale=args.scale, rule="prefill_only", active=True)
    handle = register_organ_hook(adapter, bus_layer, hook)
    prereg_sha = sha256_file(t39_prereg)
    program = _build_program(host_fp=fp_after)
    program.prereg_sha256 = prereg_sha
    manifest_path = out / "control_program_manifest.json"
    program.save(manifest_path)
    runtime = CoreRuntime(program)
    manifest_integrity = program.verify_integrity(ROOT)

    try:
        from organforge.grounding.t9_verifier import answers_equal
        core_rows = []
        calendar_rows = []
        for it in eval_core:
            pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                    device, hook, sel_ids)
            routed = (select_core(pred["token"])
                      if pred["token"] != ABSTAIN_TOKEN else "QUIET_HOST")
            cert = (certify_core(routed, it["prompt"], it["derivation"],
                                 it["gold_answer"])
                    if routed in CORE_SPECS else None)
            ok = bool(cert and cert["certified"] and answers_equal(
                it["core"], str(cert["answer"]), str(it["gold_answer"])
            ))
            row = {
                "prompt": it["prompt"], "core": it["core"],
                "source": it["source"], "selector": pred["token"],
                "routed_core": routed,
                "selector_hit": pred["token"] == it["selector"],
                "certified": ok,
                "wrong_certified": bool(cert and cert["certified"] and not ok),
            }
            core_rows.append(row)
            if it["core"] == "calendar_arith":
                calendar_rows.append(row)
        # Paraphrase / noise robustness on a 4/core held-out subset.
        para = paraphrase_items(
            eval_core[::5][:52], PARAPHRASE_HELDOUT_TEMPLATES
        )
        noisy = noisy_items(
            eval_core[1::5][:52], NOISE_HELDOUT_TEMPLATES
        )
        robust = {"paraphrase": {"n": len(para), "selector_hits": 0,
                                  "certified": 0, "wrong_certified": 0},
                  "noise": {"n": len(noisy), "selector_hits": 0,
                            "certified": 0, "wrong_certified": 0}}
        for label, items in (("paraphrase", para), ("noise", noisy)):
            for it in items:
                pred = predict_selector(adapter, socket, bus_layer, it["prompt"],
                                        device, hook, sel_ids)
                routed = (select_core(pred["token"])
                          if pred["token"] != ABSTAIN_TOKEN else "QUIET_HOST")
                cert = (certify_core(routed, it["prompt"], it["derivation"],
                                     it["gold_answer"])
                        if routed in CORE_SPECS else None)
                ok = bool(cert and cert["certified"] and answers_equal(
                    it["core"], str(cert["answer"]), str(it["gold_answer"])
                ))
                robust[label]["selector_hits"] += int(pred["token"] == it["selector"])
                robust[label]["certified"] += int(ok)
                robust[label]["wrong_certified"] += int(
                    bool(cert and cert["certified"] and not ok)
                )
        neutral = neutral_prompts(200, args.seed)
        false_fires = 0
        for prompt in neutral:
            pred = predict_selector(adapter, socket, bus_layer, prompt, device,
                                    hook, sel_ids)
            if pred["token"] != ABSTAIN_TOKEN:
                false_fires += 1
    finally:
        handle.remove()

    # Verified cache exercise over all 13 eval cores (first 10/core).
    cache_root = out / "cache"
    if cache_root.exists():
        shutil.rmtree(cache_root)
    cache = VerifiedResultCache(cache_root)
    cache_checks = {
        "hits": 0, "byte_equivalent": 0, "tampered_rejected": 0,
        "stale_rejected": 0, "wrong_key_rejected": 0,
        "invalidated": 0, "wrong_reuse": 0,
    }
    uncached_time = 0.0
    cached_time = 0.0
    n_cache = 0
    sample_prompts = []
    for core_id in ALL_CORES:
        items = [it for it in eval_core if it["core"] == core_id][:5]
        sample_prompts.extend((core_id, it["prompt"]) for it in items)
    for core_id, prompt in sample_prompts:
        t0 = time.perf_counter()
        env = runtime.solve(prompt, core_id=core_id)
        uncached_time += time.perf_counter() - t0
        if env["status"] != "certified":
            continue
        mode = env.get("execution_path", runtime.mode_for(core_id))
        derivation = env["derivation"]
        expected = env["receipt"].get("expected")
        put = cache.put(runtime, env, core_id=core_id, prompt=prompt,
                        derivation=derivation, expected=expected, mode=mode)
        if not put.get("stored"):
            continue
        t0 = time.perf_counter()
        got = cache.get(runtime, core_id=core_id, prompt=prompt,
                        derivation=derivation, expected=expected, mode=mode)
        cached_time += time.perf_counter() - t0
        n_cache += 1
        if got.get("hit") and got.get("verified"):
            cache_checks["hits"] += 1
            if got["receipt"] == env["receipt"] and got["answer"] == env["answer"]:
                cache_checks["byte_equivalent"] += 1
        else:
            cache_checks["wrong_reuse"] += 1
    # Tamper one stored entry receipt.
    stored = sorted(cache.root.glob("*.json"))
    if stored:
        p0 = stored[0]
        original = p0.read_text()
        mod = json.loads(original)
        mod["receipt"]["answer"] = "TAMPERED"
        p0.write_text(json.dumps(mod))
        got = cache.get(runtime, core_id=mod["core_id"], prompt=mod["prompt"],
                        derivation=mod["derivation"], expected=mod["expected"],
                        mode=mod["mode"])
        if not got.get("hit") and got.get("reason") == "receipt_tampered":
            cache_checks["tampered_rejected"] += 1
        p0.write_text(original)
    # Stale entry: old program_digest inside a valid path.
    if stored:
        p0 = stored[0]
        original = p0.read_text()
        mod = json.loads(original)
        mod["program_digest"] = "0" * 64
        # keep key material matching path so stale check is reached
        p0.write_text(json.dumps(mod))
        got = cache.get(runtime, core_id=mod["core_id"], prompt=mod["prompt"],
                        derivation=mod["derivation"], expected=mod["expected"],
                        mode=mod["mode"])
        if not got.get("hit") and got.get("reason") == "stale_key":
            cache_checks["stale_rejected"] += 1
        p0.write_text(original)
    # Wrong key: copy an entry to another key path.
    if len(stored) >= 2:
        src, dst = stored[0], stored[1]
        original_dst = dst.read_text()
        target = json.loads(original_dst)
        dst.write_text(src.read_text())
        got = cache.get(runtime, core_id=target["core_id"],
                        prompt=target["prompt"],
                        derivation=target["derivation"],
                        expected=target["expected"], mode=target["mode"])
        if not got.get("hit") and got.get("reason") == "wrong_key":
            cache_checks["wrong_key_rejected"] += 1
        dst.write_text(original_dst)
    # Invalidation: remove key, next lookup misses, then re-put.
    if sample_prompts:
        core_id, prompt = sample_prompts[0]
        env = runtime.solve(prompt, core_id=core_id)
        derivation = env["derivation"]
        expected = env["receipt"].get("expected")
        mode = env.get("execution_path", runtime.mode_for(core_id))
        pdig = program.program_digest()
        removed = cache.remove_key(
            program_digest=pdig, core_id=core_id,
            spec_sha256=core_spec_digest(core_id), prompt=prompt,
            derivation=derivation, expected=expected, mode=mode,
        )
        after = cache.get(runtime, core_id=core_id, prompt=prompt,
                          derivation=derivation, expected=expected, mode=mode)
        if removed and not after.get("hit") and after.get("reason") == "miss":
            cache_checks["invalidated"] += 1

    # Signing order + service-equivalent receipt check.
    priv, pub = generate_keypair()
    sig_doc = sign_manifest(program, priv)
    signature_ok = bool(verify_manifest_signature(program, sig_doc, pub)["verified"])

    # Exact equivalence: held-out selected/certified and wrong certified count.
    wrong_certified = sum(r["wrong_certified"] for r in core_rows)
    certified = sum(r["certified"] for r in core_rows)
    selector_hits = sum(r["selector_hit"] for r in core_rows)
    calendar_hits = sum(r["selector_hit"] and r["certified"]
                        for r in calendar_rows)
    legacy_t16 = ControlProgramManifest.from_file(
        ART / "t9_16_ops_cores" / "control_program_manifest.json"
    )
    legacy_t35 = ControlProgramManifest.from_file(
        ART / "t9_35_declarative_calendar_core" / "control_program_manifest.json"
    )
    legacy = {
        "t9_16_integrity": legacy_t16.verify_integrity(ROOT)["ok"],
        "t9_35_integrity": legacy_t35.verify_integrity(ROOT)["ok"],
        "t9_16_12core_unchanged": (
            "neural_skills" not in legacy_t16.to_dict()
            and len(legacy_t16.core_refs) == 12
        ),
    }
    cache_improv = (
        cached_time / n_cache < uncached_time / len(sample_prompts)
        if n_cache and sample_prompts else False
    )
    invariants = {
        "zero_wrong_certified": wrong_certified == 0 and robust["paraphrase"]["wrong_certified"] == 0 and robust["noise"]["wrong_certified"] == 0,
        "heldout_exact_all_certified": certified == len(core_rows) and selector_hits == len(core_rows),
        "calendar_arith_routed_and_served": len(calendar_rows) > 0 and calendar_hits == len(calendar_rows),
        "zero_selector_false_fires": false_fires == 0,
        "robustness_no_wrong": robust["paraphrase"]["wrong_certified"] == 0 and robust["noise"]["wrong_certified"] == 0,
        "cache_hits_byte_equivalent": cache_checks["hits"] == n_cache and cache_checks["byte_equivalent"] == n_cache and n_cache > 0,
        "tampered_cache_rejected": cache_checks["tampered_rejected"] == 1,
        "stale_cache_rejected": cache_checks["stale_rejected"] == 1,
        "wrong_key_rejected": cache_checks["wrong_key_rejected"] == 1,
        "invalidation_proven": cache_checks["invalidated"] == 1,
        "zero_wrong_reuse": cache_checks["wrong_reuse"] == 0,
        "cache_free_offline_verify": bool(manifest_integrity["ok"]),
        "cache_latency_improvement": bool(cache_improv),
        "base_mut_zero": host_ok,
        "legacy_12core_manifest_unchanged": all(legacy.values()),
        "signing_order_verified": bool(signature_ok),
    }
    verdict = "PASS" if all(invariants.values()) else "HOLD"
    report: dict[str, Any] = {
        "format": "organforge-t11-routed-serving-cache-v1",
        "probe": "t9_39_routed_serving_cache",
        "verdict": verdict,
        "prereg_sha256": prereg_sha,
        "host": args.host,
        "host_fingerprint": fp_after,
        "socket_sha256": socket_sha,
        "manifest_sha256": sha256_file(manifest_path),
        "program_digest": program.program_digest(),
        "n_cores": len(ALL_CORES),
        "controller": train_info,
        "calibration_n": len(calib),
        "heldout": {
            "n": len(core_rows), "selector_hits": selector_hits,
            "certified": certified, "wrong_certified": wrong_certified,
            "coverage": certified / len(core_rows) if core_rows else 0.0,
            "calendar_n": len(calendar_rows), "calendar_served": calendar_hits,
            "calendar_selector": CORE_SPECS["calendar_arith"]["selector"],
            "by_core": {
                c: {
                    "n": sum(1 for r in core_rows if r["core"] == c),
                    "selector_hits": sum(1 for r in core_rows if r["core"] == c and r["selector_hit"]),
                    "certified": sum(1 for r in core_rows if r["core"] == c and r["certified"]),
                } for c in ALL_CORES
            },
        },
        "robustness": robust,
        "neutral_false_fires": {"n": len(neutral), "false_fires": false_fires},
        "cache": {
            "entries_exercised": n_cache,
            "checks": cache_checks,
            "telemetry": cache.stats(),
            "uncached_time_s": uncached_time,
            "cached_time_s": cached_time,
            "uncached_mean_s": uncached_time / len(sample_prompts) if sample_prompts else None,
            "cached_mean_s": cached_time / n_cache if n_cache else None,
            "latency_improvement": bool(cache_improv),
        },
        "signing": {
            "manifest_signature_verified": bool(signature_ok),
            "signature_format": sig_doc.get("format"),
        },
        "legacy": legacy,
        "invariants": invariants,
        "manifest_integrity": manifest_integrity,
        "cost": {
            "wall_time_s": time.perf_counter() - started,
            "joules": None, "device": device,
            "cache_cpu_only": True,
        },
    }
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    sealed = seal_bundle(
        out / "run.db", "t9_39_routed_serving_cache", report, verdict,
        metrics={"coverage": report["heldout"]["coverage"],
                 "false_fires": false_fires,
                 "cache_hit_rate": cache.stats()["hit_rate"]},
    )
    report["receipt_sha256"] = sealed["receipt_sha256"]
    (out / "report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    print(json.dumps({"verdict": verdict, "invariants": invariants,
                      "heldout": report["heldout"],
                      "cache": report["cache"]["checks"],
                      "false_fires": false_fires}, indent=2, sort_keys=True))
    return 0 if verdict == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
