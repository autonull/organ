"""TODO9 §3: CapabilityManifest schema, integrity, and CapabilityProgram lifecycle."""

from __future__ import annotations

import hashlib
import json

import pytest
import torch

from organforge.capability.program import CapabilityManifest, CapabilityProgram
from organforge.cli.capability import _cli_capability
from organforge.train.socket_train import TorchSocket


def _manifest(tmp_path, **overrides):
    from organforge.evidence.event_log import EventLog

    prereg = tmp_path / "prereg.md"
    prereg.write_text("preregistered numbers\n", encoding="utf-8")
    receipt = tmp_path / "run.db"
    with EventLog.open(str(receipt)) as log:
        log.append("experiment", {"capability_id": "cap_test"})
    data = {
        "capability_id": "cap_test",
        "host_fingerprint": {"model_id": "SmolLM2-135M-Instruct"},
        "bus_layer": 28,
        "controller": {
            "rank": 8, "scale": 10.0, "injection_rule": "prefill_only",
            "skill_id": "hf_public_agnews_instruct", "trainer": "ce_e2e",
        },
        "gate": {"effect_floor": 0.10, "mcnemar_alpha": 0.01},
        "core": {"id": "hf_public_agnews_instruct"},
        "data_hashes": {"train": "a" * 64},
        "prereg_sha256": hashlib.sha256(prereg.read_bytes()).hexdigest(),
        "receipt_sha256": hashlib.sha256(receipt.read_bytes()).hexdigest(),
        "evidence": {"prereg": str(prereg), "receipt": str(receipt)},
    }
    data.update(overrides)
    return CapabilityManifest.from_dict(data)


def test_manifest_schema_roundtrip_and_integrity(tmp_path):
    m = _manifest(tmp_path)
    loaded = CapabilityManifest.from_file(m.save(tmp_path / "capability_manifest.json"))
    assert loaded.to_dict() == m.to_dict()
    assert loaded.verify_integrity()["ok"] is True
    with pytest.raises(ValueError, match="missing fields"):
        CapabilityManifest.from_dict({"capability_id": "x"})
    with pytest.raises(ValueError, match="unknown fields"):
        CapabilityManifest.from_dict({**m.to_dict(), "bogus": 1})


def test_manifest_detects_tampered_receipt(tmp_path):
    m = _manifest(tmp_path)
    (tmp_path / "run.db").write_bytes(b"tampered")
    report = m.verify_integrity()
    assert report["ok"] is False
    assert report["checks"]["receipt"] is False


def test_program_mount_execute_revert_bit_identical(tmp_path):
    m = _manifest(tmp_path, core={"id": "z8_ledger", "route_keywords": ["ledger"]})
    socket = TorchSocket(16, rank=4)
    def router(prompt: str, **kwargs):
        return m.capability_id if "ledger" in prompt else None

    program = CapabilityProgram(m, core=lambda p: {"answer": "42"}, router=router)
    program.mount(socket)
    assert program.mounted
    before = [p.detach().clone() for p in socket.parameters()]
    with torch.no_grad():
        for p in socket.parameters():
            p.add_(0.1)
    receipt = program.execute("ledger balance=10; DEPOSIT 32; question=final_balance")
    assert receipt["routed"] is True
    assert receipt["core"] == {"answer": "42"}
    assert program.execute("unrelated chat")["routed"] is False
    assert program.revert() is True
    assert not program.mounted
    for p, orig in zip(socket.parameters(), before):
        assert torch.equal(p, orig)


def test_cli_capability_verify_and_list(tmp_path, capsys):
    m = _manifest(tmp_path)
    path = m.save(tmp_path / "capability_manifest.json")
    assert _cli_capability(["verify", "--manifest", str(path)]) == 0
    assert json.loads(capsys.readouterr().out)["ok"] is True
    assert _cli_capability(["list", "--root", str(tmp_path), "--json"]) == 0
    rows = json.loads(capsys.readouterr().out)
    assert len(rows) == 1 and rows[0]["capability_id"] == "cap_test"
    assert _cli_capability([
        "execute", "--manifest", str(path), "--prompt", "hello"
    ]) == 1  # manifest core hf_public_agnews_instruct has no exact verifier
    capsys.readouterr()
    cert_manifest = _manifest(
        tmp_path, core={"id": "z8_ledger", "route_keywords": ["ledger"]}
    ).save(tmp_path / "ledger_manifest.json")
    prompt = "ledger balance=10; DEPOSIT 5; question=final_balance"
    good = "s0=10;s1=15;answer:15"
    bad = "s0=10;s1=99;answer:99"
    assert _cli_capability([
        "execute", "--manifest", str(cert_manifest),
        "--prompt", prompt, "--derivation", good,
    ]) == 0
    assert json.loads(capsys.readouterr().out)["certified"] is True
    assert _cli_capability([
        "execute", "--manifest", str(cert_manifest),
        "--prompt", prompt, "--derivation", bad,
    ]) == 1
    assert json.loads(capsys.readouterr().out)["certified"] is False
