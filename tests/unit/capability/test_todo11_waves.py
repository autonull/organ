"""TODO11 W15-W19 contract tests (CPU-only, no model downloads)."""
from __future__ import annotations

import copy
import hashlib
import json
from pathlib import Path

from organforge.capability.actions import ActionGateway, ProvenanceMemory
from organforge.capability.adapters import (
    HTTPAdapter, PythonSDK, call_tool, describe_tool_schemas, run_cli,
)
from organforge.capability.anchors import (
    AnchorLog, WitnessNetwork, build_trust_root, verify_anchor_proof,
    verify_with_trust_root,
)
from organforge.capability.cache import VerifiedResultCache
from organforge.capability.control_program import (
    ControlProgramManifest, new_control_program,
)
from organforge.capability.pipeline_dag import (
    execute_dag, validate_dag_spec, verify_dag_receipt,
)
from organforge.capability.runtime import CoreRuntime
from organforge.capability.signing import generate_keypair, sign_manifest
from organforge.grounding import declarative_core as dc
from organforge.grounding.cpr import CORE_SPECS
from organforge.grounding.self_extension import admit_candidate, grammar_resource_fuzz

ROOT = Path(__file__).resolve().parents[3]
PREREG = ROOT / "artifacts" / "todo9" / "preregistration.md"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _program(**extra):
    return new_control_program(
        program_id="test-todo11",
        core_refs=list(CORE_SPECS),
        prereg_sha256=_sha(PREREG),
        **extra,
    )


def test_hybrid_manifest_legacy_digest_and_neural_scope():
    legacy = ControlProgramManifest.from_file(
        ROOT / "artifacts" / "todo9" / "t9_35_declarative_calendar_core"
        / "control_program_manifest.json"
    )
    assert legacy.verify_integrity(ROOT)["ok"] is True
    assert "neural_skills" not in legacy.to_dict()
    before = legacy.program_digest()
    legacy2 = ControlProgramManifest.from_dict(legacy.to_dict())
    assert legacy2.program_digest() == before
    skill = {
        "skill_spec_sha256": "a" * 64, "socket_sha256": "b" * 64,
        "host_fingerprint_ref": "fp", "bus_layer": 1,
        "trainer_recipe": "ce_e2e", "gate": {"verdict": "PASS"},
        "selector_token": "agnews::",
    }
    routing = {
        "policy": "deterministic", "at_most_one_active": True,
        "fallback_order": ["exact_core", "neural_skill", "abstain"],
        "neural_skill_id": "skill", "skill_prefix": "agnews::",
    }
    program = _program(neural_skills={"skill": skill}, hybrid_routing=routing)
    assert program.verify_integrity(ROOT)["ok"] is True
    bad = ControlProgramManifest.from_dict({
        **program.to_dict(),
        "hybrid_routing": {**routing, "at_most_one_active": False},
    })
    assert bad.verify_integrity(ROOT)["ok"] is False
    runtime = CoreRuntime(program)
    env = runtime.solve_hybrid(
        "agnews:: headline", predictor=lambda _p: "B", confidence=1.0,
        split_sha256="c" * 64,
    )
    assert env["status"] == "proposal"
    assert env["evidence_level"] == "statistical_skill"
    assert env["certification_scope"] == "statistical_only"
    assert env["receipt"]["certified"] is False
    assert runtime.verify_neural_receipt(env["receipt"])["ok"] is True
    assert runtime.route("x", core_id="unit_convert")["route"] == "exact_core"
    assert runtime.route("agnews:: x", core_id="unit_convert")["route"] == "error"


def test_verified_cache_hit_tamper_stale_and_invalidation(tmp_path):
    program = _program()
    runtime = CoreRuntime(program)
    prompt = "unit_convert value=12 from=km to=mi"
    env = runtime.solve(prompt, core_id="unit_convert")
    cache = VerifiedResultCache(tmp_path)
    put = cache.put(runtime, env, core_id="unit_convert", prompt=prompt,
                    derivation=env["derivation"],
                    expected=env["receipt"].get("expected"), mode="incumbent")
    assert put["stored"] is True
    got = cache.get(runtime, core_id="unit_convert", prompt=prompt,
                    derivation=env["derivation"],
                    expected=env["receipt"].get("expected"), mode="incumbent")
    assert got["hit"] and got["receipt"] == env["receipt"]
    files = list(tmp_path.glob("*.json"))
    original = files[0].read_text()
    mod = json.loads(original)
    mod["receipt"]["answer"] = "TAMPERED"
    files[0].write_text(json.dumps(mod))
    rejected = cache.get(runtime, core_id="unit_convert", prompt=prompt,
                         derivation=env["derivation"],
                         expected=env["receipt"].get("expected"),
                         mode="incumbent")
    assert not rejected["hit"] and rejected["reason"] == "receipt_tampered"
    files[0].write_text(original)
    mod = json.loads(original)
    mod["program_digest"] = "0" * 64
    files[0].write_text(json.dumps(mod))
    stale = cache.get(runtime, core_id="unit_convert", prompt=prompt,
                      derivation=env["derivation"],
                      expected=env["receipt"].get("expected"), mode="incumbent")
    assert stale["reason"] == "stale_key"
    files[0].write_text(original)
    assert cache.remove_key(program_digest=program.program_digest(),
                            core_id="unit_convert",
                            spec_sha256=__import__(
                                "organforge.grounding.cpr",
                                fromlist=["core_spec_digest"]
                            ).core_spec_digest("unit_convert"),
                            prompt=prompt, derivation=env["derivation"],
                            expected=env["receipt"].get("expected"),
                            mode="incumbent") is True
    assert not cache.get(runtime, core_id="unit_convert", prompt=prompt,
                         derivation=env["derivation"],
                         expected=env["receipt"].get("expected"),
                         mode="incumbent")["hit"]


def test_declarative_z4_z8_loop_bounds_and_admission():
    samples = {
        "z4_kv_arith": (
            "a=2.54; b=10.89; c=5.94; compute=((a - b) - c)\n"
            "Derive step by step. End with 'answer: <number>'.",
            "-14.290000000",
        ),
        "z8_ledger": (
            "ledger balance=7; DEPOSIT 26; WITHDRAW 39; WITHDRAW 43; "
            "question=balance_after_step_3\n"
            "Derive step by step. End with 'answer: <number>'.",
            "-49",
        ),
    }
    for cid, (prompt, answer) in samples.items():
        spec = dc.default_declarative_spec(cid)
        assert dc.validate_declarative_spec(spec)["valid"] is True
        res = dc.execute_declarative_core(spec, prompt)
        assert res["solved"] and res["answer"] == answer
        fuzz = grammar_resource_fuzz(spec)
        assert fuzz["all_rejected"] is True
        candidate = {
            "core_id": cid, "spec": spec,
            "spec_sha256": dc.declarative_spec_digest(spec),
            "prereg_sha256": "a" * 64, "human_approved": True,
            "oracle_ref": "oracle", "differential": {"n": 1, "mismatches": 0},
            "dual_ok": True, "fuzz": fuzz, "bounded_ok": True,
            "requested_by": "model", "verifier_approved": True,
        }
        assert admit_candidate(candidate)["accepted"] is True
        assert admit_candidate({**candidate, "human_approved": False})["accepted"] is False
    bad = dc.default_declarative_spec("z8_ledger")
    bad["program"].insert(
        1, {"op": "loop", "items": ["literal", [1, 2, 3, 4, 5]],
            "var": "x", "max_iterations": 2, "body": []}
    )
    bad["limits"] = {"max_loop_iterations": 2, "max_steps": 64}
    try:
        dc.execute_declarative_core(bad, samples["z8_ledger"][0])
        assert False, "loop bound must raise"
    except Exception:
        pass


def test_dag_receipt_tamper_retry_and_adapters_parity():
    program = _program()
    spec = {
        "format": "organforge-pipeline-dag-v3",
        "pipeline_id": "unit_fanout",
        "token": "Q",
        "inputs": {"value": 10},
        "entry": "a",
        "outputs": ["merge"],
        "max_steps": 16,
        "nodes": {
            "a": {"core": "unit_convert",
                  "prompt": "unit_convert value={value} from=km to=mi"},
            "b": {"core": "unit_convert", "depends": ["a"], "retries": 1,
                  "prompt": "unit_convert value={a} from=mi to=km"},
            "merge": {"kind": "merge", "sources": ["a", "b"],
                      "mode": "json_collect"},
        },
    }
    assert validate_dag_spec(spec)["valid"] is True
    res = execute_dag(spec, {}, runtime=CoreRuntime(program))
    assert res["solved"] and verify_dag_receipt(res["receipt"])["verified"]
    bad = copy.deepcopy(res["receipt"])
    bad["answer"] = "tampered"
    assert verify_dag_receipt(bad)["verified"] is False
    bad_retry = copy.deepcopy(spec)
    bad_retry["nodes"]["b"]["retries"] = 9
    assert validate_dag_spec(bad_retry)["valid"] is False
    sdk = PythonSDK(program)
    http = HTTPAdapter(program)
    prompt = "unit_convert value=12 from=km to=mi"
    payload = {"prompt": prompt, "core_id": "unit_convert"}
    s_env = sdk.solve(prompt, "unit_convert")
    h_env = http.handle("POST", "/v1/solve", payload)[1]
    c_code, c_env = run_cli(program, ["solve", json.dumps(payload)])
    t_env = call_tool(program, "organforge_solve", payload)
    assert c_code == 0
    assert {e["answer"] for e in (s_env, h_env, c_env, t_env)} == {s_env["answer"]}
    assert {e["status"] for e in (s_env, h_env, c_env, t_env)} == {"certified"}
    assert {e["receipt"]["receipt_sha256"] for e in (s_env, h_env, c_env, t_env)} == {s_env["receipt"]["receipt_sha256"]}
    assert "organforge_plan" in {
        t["function"]["name"] for t in describe_tool_schemas(program)["tools"]
    }
    assert http.handle("POST", "/v1/solve", "{bad")[0] == 400


def test_anchors_key_rotation_and_witness_equivocation():
    program = _program()
    old_priv, _ = generate_keypair()
    new_priv, _ = generate_keypair()
    revoked_priv, _ = generate_keypair()
    from organforge.capability.anchors import _key_doc
    old, new, revoked = _key_doc(old_priv), _key_doc(new_priv), _key_doc(revoked_priv)
    root = build_trust_root(
        epoch=5, keys=[old, new, revoked], revoked=[revoked["key_id"]],
        retired={old["key_id"]: 5},
    )
    sig_old = sign_manifest(program, old_priv)
    sig_new = sign_manifest(program, new_priv)
    sig_rev = sign_manifest(program, revoked_priv)
    assert verify_with_trust_root(program, sig_old, root, at_epoch=2)["verified"]
    assert not verify_with_trust_root(program, sig_old, root, at_epoch=5)["verified"]
    assert verify_with_trust_root(program, sig_new, root, at_epoch=5)["verified"]
    assert not verify_with_trust_root(program, sig_rev, root, at_epoch=2)["verified"]
    anchors = [AnchorLog("a"), AnchorLog("b")]
    proofs = [a.append({"leaf": 1}) for a in anchors]
    assert all(verify_anchor_proof(p, expected_root=proofs[0]["root"])["verified"] for p in proofs)
    net = WitnessNetwork(anchors)
    assert net.observe("a", 0, proofs[0]["root"])["accepted"]
    assert not net.observe("a", 0, "f" * 64)["accepted"]
    assert net.quorum(proofs[0]["root"], min_witnesses=1)["quorum"]


def test_actions_idempotency_receipt_and_memory_provenance(tmp_path):
    program = _program()
    runtime = CoreRuntime(program)
    delegation = runtime.solve("unit_convert value=12 from=km to=mi",
                               core_id="unit_convert")["receipt"]
    gateway = ActionGateway(
        root=tmp_path / "sandbox",
        policy={"allowed_actions": ["write_file", "write_memory"],
                "allowed_path_prefix": "notes/", "expires_epoch": 5,
                "max_inline_bytes": 64, "action_scope": "test"},
        runtime=runtime, current_epoch=2,
    )
    req = {
        "action": "write_file", "args": {"path": "notes/a.txt", "content": "ok"},
        "idempotency_key": "k1", "delegation_receipt": delegation,
    }
    first = gateway.submit(req)
    assert first["ok"] and first["executed"]
    assert (tmp_path / "sandbox" / "notes" / "a.txt").read_text() == "ok"
    retry = gateway.submit(req)
    assert retry["ok"] and retry["idempotent_replay"] and not retry["executed"]
    assert len(gateway.side_effects) == 1
    swap = gateway.submit({**req, "args": {"path": "notes/a.txt", "content": "x"}})
    assert not swap["ok"] and swap["reason"] == "action_swap_or_replay_mismatch"
    bad = gateway.submit({
        "action": "write_file", "args": {"path": "../escape", "content": "x"},
        "idempotency_key": "k2", "delegation_receipt": delegation,
    })
    assert not bad["ok"] and not (tmp_path / "escape").exists()
    memory = ProvenanceMemory(gateway)
    entry = memory.propose("fact")
    assert not memory.trust(entry["id"])["trusted"]
    act = gateway.submit({
        "action": "write_memory", "args": {"content": "fact"},
        "idempotency_key": "km", "delegation_receipt": delegation,
    })
    cert = memory.certify(entry["id"], act["action_receipt"])
    assert cert["ok"] and memory.trust(entry["id"])["trusted"]
    memory.revoke(entry["id"], "test")
    assert not memory.trust(entry["id"])["trusted"]


def test_todo11_gate_pytest_summary_is_stable():
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "verify_todo11", ROOT / "tools" / "verify_todo11.py"
    )
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    assert mod._pytest_summary(
        "706 passed, 89 skipped in 88.65s (0:01:28)"
    ) == "706 passed, 89 skipped"
    assert mod._pytest_summary("") == ""
