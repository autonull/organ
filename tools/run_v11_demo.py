#!/usr/bin/env python3
"""One-command TODO11 demo: manifest-driven adapters + DAG + actions/cache."""
from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from organforge.capability.adapters import PythonSDK, call_tool, describe_tool_schemas
from organforge.capability.anchors import verify_anchor_proof
from organforge.capability.cache import VerifiedResultCache
from organforge.capability.control_program import ControlProgramManifest
from organforge.capability.pipeline_dag import execute_dag, verify_dag_receipt
from organforge.capability.runtime import CoreRuntime
from tools.run_pipeline_dag_adapters import _dag_spec

ART = ROOT / "artifacts" / "todo9"


def main() -> int:
    manifest = ControlProgramManifest.from_file(
        ART / "t9_41_pipeline_dag_adapters" / "control_program_manifest.json"
    )
    sdk = PythonSDK(manifest)
    prompt = "unit_convert value=12 from=km to=mi"
    solved = sdk.solve(prompt, "unit_convert")
    verified = sdk.verify({
        "prompt": prompt, "core_id": "unit_convert",
        "derivation": solved["derivation"], "answer": solved["answer"],
        "expected": solved["answer"],
    })
    replay = sdk.replay(solved["receipt"])
    dag = execute_dag(_dag_spec(), {}, runtime=CoreRuntime(manifest))
    dag_verify = verify_dag_receipt(dag["receipt"])
    cache = VerifiedResultCache("/tmp/opencode/organforge_v11_demo_cache")
    cache.put(CoreRuntime(manifest), solved, core_id="unit_convert",
              prompt=prompt, derivation=solved["derivation"],
              expected=solved["receipt"].get("expected"),
              mode=solved.get("execution_path", "incumbent"))
    hit = cache.get(CoreRuntime(manifest), core_id="unit_convert", prompt=prompt,
                   derivation=solved["derivation"],
                   expected=solved["receipt"].get("expected"),
                   mode=solved.get("execution_path", "incumbent"))
    tool = call_tool(manifest, "organforge_solve",
                     {"prompt": prompt, "core_id": "unit_convert"})
    tool_names = sorted(
        t["function"]["name"] for t in describe_tool_schemas(manifest)["tools"]
    )
    anchor_doc = json.loads(
        (ART / "t9_42_external_anchor_keys" / "anchor_proofs.json").read_text()
    )
    anchors_ok = all(
        verify_anchor_proof(p, expected_root=anchor_doc["proofs"][0]["root"])["verified"]
        for p in anchor_doc["proofs"]
    )
    output = {
        "format": "organforge-t11-demo-v1",
        "manifest": str(
            (ART / "t9_41_pipeline_dag_adapters" /
             "control_program_manifest.json").relative_to(ROOT)
        ),
        "solve_status": solved["status"],
        "solve_answer": solved["answer"],
        "verify_status": verified["status"],
        "replay_verified": bool(replay.get("verified")),
        "dag_verified": bool(dag_verify["verified"]),
        "cache_hit": bool(hit.get("hit") and hit.get("verified")),
        "tool_answer": tool.get("answer"),
        "tool_names": tool_names,
        "anchors_verified": anchors_ok,
    }
    ok = (
        output["solve_status"] == "certified"
        and output["verify_status"] == "certified"
        and output["replay_verified"] and output["dag_verified"]
        and output["cache_hit"] and output["tool_answer"] == output["solve_answer"]
        and output["anchors_verified"]
    )
    output["ok"] = bool(ok)
    print(json.dumps(output, indent=2, sort_keys=True))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
