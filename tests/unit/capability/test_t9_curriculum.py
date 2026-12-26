"""TODO9 T9-1: oracle curriculum leakage/dual-agreement and tamper-evident verifiers."""

from __future__ import annotations

import json
from pathlib import Path

from organforge.grounding.t9_verifier import certify, certified_answer

ROOT = Path(__file__).resolve().parents[3]
CURriculum = ROOT / "artifacts" / "todo9" / "t9_1_curriculum"


def test_curriculum_manifest_and_leakage_free():
    manifest = json.loads((CURriculum / "manifest.json").read_text())
    assert manifest["format"] == "organforge-oracle-curriculum-v1"
    assert sum(v["splits"]["ood"] for v in manifest["tasks"].values()) >= 1000
    for task, spec in manifest["tasks"].items():
        assert spec["leakage_audit"]["ok"] is True
        assert spec["leakage_audit"]["leakage_count"] == 0
        splits = json.loads((ROOT / spec["path"]).read_text())
        assert set(splits) == {"train", "dev", "ood"}
        for split, items in splits.items():
            for item in items:
                assert item["oracle_agreement"] is True
                assert certify(task, item["prompt"], item["derivation"], item["answer"])["certified"]
                assert certify(task, item["prompt"], item["compact_derivation"], item["answer"])["certified"]
                oracle_ans = certified_answer(task, item["prompt"])
                if task == "z4_kv_arith":
                    assert abs(float(oracle_ans) - float(item["answer"])) <= 1e-4
                else:
                    assert oracle_ans == item["answer"]


def test_verifiers_reject_tampered_derivations():
    for task in ("z8_ledger", "z4_kv_arith", "ast_boolean"):
        item = json.loads((CURriculum / f"{task}.json").read_text())["ood"][0]
        bad_compact = item["compact_derivation"].replace("answer:", "answer: 999999 #")
        bad = certify(task, item["prompt"], bad_compact, item["answer"])
        assert bad["certified"] is False
