#!/usr/bin/env python3
"""Verify every sealed artifact bundle under artifacts/ offline."""
from __future__ import annotations
import argparse, json, sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from organforge.evidence.verify import verify_bundle


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--root", default="artifacts")
    args = p.parse_args(argv)
    paths = sorted(set(Path(args.root).glob("**/run.db"))
                   | set(Path(args.root).glob("**/db.sqlite")))
    results = []
    failed = 0
    for path in paths:
        try:
            verify_bundle(str(path))
            results.append({"path": str(path), "ok": True})
        except Exception as exc:  # noqa: BLE001
            failed += 1
            results.append({"path": str(path), "ok": False, "error": str(exc)})
    print(json.dumps({"checked": len(paths), "failed": failed, "results": results}, indent=2))
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
