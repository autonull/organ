"""E3 verified-result cache for TODO11 W16.

Standalone verified envelopes keyed by program/core/spec/prompt/derivation/
expected/mode. Every load re-verifies the stored receipt and key material; a
tampered, stale, or wrong-key entry is rejected and never reused.
"""
from __future__ import annotations

import json
import time
from pathlib import Path
from typing import Any

from organforge.capability.runtime import CoreRuntime
from organforge.grounding.cpr import core_spec_digest, sha256_canonical

CACHE_FORMAT = "organforge-verified-result-cache-v1"


class VerifiedResultCache:
    def __init__(self, root: str | Path):
        self.root = Path(root)
        self.root.mkdir(parents=True, exist_ok=True)
        self.counters = {
            "hits": 0, "misses": 0, "stale": 0, "rejected": 0,
            "stores": 0, "invalidations": 0,
        }
        self.lookup_time_s = 0.0
        self.store_time_s = 0.0

    @staticmethod
    def key_material(*, program_digest: str, core_id: str, spec_sha256: str,
                     prompt: str, derivation: str, expected: str | None,
                     mode: str) -> dict[str, Any]:
        return {
            "program_digest": program_digest,
            "core_id": core_id,
            "spec_sha256": spec_sha256,
            "prompt": prompt,
            "derivation": derivation,
            "expected": expected,
            "mode": mode,
        }

    @staticmethod
    def _key_sha(material: dict[str, Any]) -> str:
        return sha256_canonical(material)

    @staticmethod
    def spec_sha_for(runtime: CoreRuntime, core_id: str, mode: str) -> str:
        program = getattr(runtime, "program", None)
        declarative = getattr(program, "declarative_cores", {}) if program else {}
        entry = declarative.get(core_id) if isinstance(declarative, dict) else None
        if mode in ("declarative", "dual") and isinstance(entry, dict):
            sha = entry.get("spec_sha256")
            if isinstance(sha, str) and sha:
                return sha
        return core_spec_digest(core_id)

    def _path(self, key_sha: str) -> Path:
        return self.root / f"{key_sha}.json"

    def put(self, runtime: CoreRuntime, envelope: dict[str, Any], *,
            core_id: str, prompt: str, derivation: str,
            expected: str | None, mode: str) -> dict[str, Any]:
        started = time.perf_counter()
        if envelope.get("status") != "certified" or not envelope.get("receipt"):
            self.counters["rejected"] += 1
            return {"stored": False, "reason": "not_certified"}
        receipt = envelope["receipt"]
        if not runtime.replay_receipt(receipt).get("verified"):
            self.counters["rejected"] += 1
            return {"stored": False, "reason": "receipt_not_verified"}
        pdig = runtime.program.program_digest() if runtime.program else ""
        spec_sha = self.spec_sha_for(runtime, core_id, mode)
        material = self.key_material(
            program_digest=pdig, core_id=core_id, spec_sha256=spec_sha,
            prompt=prompt, derivation=derivation, expected=expected, mode=mode,
        )
        key_sha = self._key_sha(material)
        entry = {
            "format": CACHE_FORMAT,
            "key": material,
            "key_sha256": key_sha,
            "program_digest": pdig,
            "core_id": core_id,
            "spec_sha256": spec_sha,
            "mode": mode,
            "prompt": prompt,
            "derivation": derivation,
            "expected": expected,
            "answer": envelope.get("answer", ""),
            "receipt": receipt,
            "envelope": envelope,
            "evidence_level": envelope.get("evidence_level"),
            "certification_scope": envelope.get("certification_scope"),
        }
        self._path(key_sha).write_text(
            json.dumps(entry, sort_keys=True, indent=2) + "\n", encoding="utf-8"
        )
        self.counters["stores"] += 1
        self.store_time_s += time.perf_counter() - started
        return {"stored": True, "key_sha256": key_sha, "path": str(self._path(key_sha))}

    def get(self, runtime: CoreRuntime, *, core_id: str, prompt: str,
            derivation: str, expected: str | None,
            mode: str) -> dict[str, Any]:
        started = time.perf_counter()
        pdig = runtime.program.program_digest() if runtime.program else ""
        spec_sha = self.spec_sha_for(runtime, core_id, mode)
        material = self.key_material(
            program_digest=pdig, core_id=core_id, spec_sha256=spec_sha,
            prompt=prompt, derivation=derivation, expected=expected, mode=mode,
        )
        key_sha = self._key_sha(material)
        path = self._path(key_sha)
        if not path.exists():
            self.counters["misses"] += 1
            result = {"hit": False, "verified": False, "reason": "miss"}
            self.lookup_time_s += time.perf_counter() - started
            return result
        try:
            entry = json.loads(path.read_text(encoding="utf-8"))
        except Exception:
            self.counters["rejected"] += 1
            result = {"hit": False, "verified": False, "reason": "corrupt_entry"}
            self.lookup_time_s += time.perf_counter() - started
            return result
        if entry.get("format") != CACHE_FORMAT:
            self.counters["rejected"] += 1
            result = {"hit": False, "verified": False, "reason": "bad_format"}
            self.lookup_time_s += time.perf_counter() - started
            return result
        if (entry.get("key") != material
                or entry.get("key_sha256") != key_sha):
            self.counters["rejected"] += 1
            result = {"hit": False, "verified": False, "reason": "wrong_key"}
            self.lookup_time_s += time.perf_counter() - started
            return result
        if (entry.get("program_digest") != pdig
                or entry.get("spec_sha256") != spec_sha):
            self.counters["stale"] += 1
            result = {"hit": False, "verified": False, "reason": "stale_key"}
            self.lookup_time_s += time.perf_counter() - started
            return result
        if (entry.get("core_id") != core_id or entry.get("mode") != mode
                or entry.get("prompt") != prompt
                or entry.get("derivation") != derivation
                or entry.get("expected") != expected):
            self.counters["rejected"] += 1
            result = {"hit": False, "verified": False, "reason": "key_mismatch"}
            self.lookup_time_s += time.perf_counter() - started
            return result
        receipt = entry.get("receipt")
        if not isinstance(receipt, dict):
            self.counters["rejected"] += 1
            result = {"hit": False, "verified": False, "reason": "missing_receipt"}
            self.lookup_time_s += time.perf_counter() - started
            return result
        if (receipt.get("receipt_sha256") != sha256_canonical({
                k: v for k, v in receipt.items() if k != "receipt_sha256"
            })):
            self.counters["rejected"] += 1
            result = {"hit": False, "verified": False, "reason": "receipt_tampered"}
            self.lookup_time_s += time.perf_counter() - started
            return result
        replay = runtime.replay_receipt(receipt, prompt=prompt,
                                        derivation=derivation, expected=expected)
        if not replay.get("verified"):
            self.counters["rejected"] += 1
            result = {"hit": False, "verified": False,
                      "reason": replay.get("reason", "receipt_invalid")}
            self.lookup_time_s += time.perf_counter() - started
            return result
        if (str(entry.get("answer", "")) != str(receipt.get("answer", ""))
                or receipt.get("manifest_sha256") != pdig):
            self.counters["rejected"] += 1
            result = {"hit": False, "verified": False, "reason": "answer_or_manifest_mismatch"}
            self.lookup_time_s += time.perf_counter() - started
            return result
        self.counters["hits"] += 1
        env = dict(entry.get("envelope") or {})
        env["cache"] = {
            "hit": True, "verified": True, "key_sha256": key_sha,
            "source": "verified_cache",
        }
        self.lookup_time_s += time.perf_counter() - started
        return {"hit": True, "verified": True, "envelope": env,
                "answer": entry.get("answer"), "receipt": receipt,
                "key_sha256": key_sha}

    def remove_key(self, *, program_digest: str, core_id: str,
                   spec_sha256: str, prompt: str, derivation: str,
                   expected: str | None, mode: str) -> bool:
        material = self.key_material(
            program_digest=program_digest, core_id=core_id,
            spec_sha256=spec_sha256, prompt=prompt, derivation=derivation,
            expected=expected, mode=mode,
        )
        path = self._path(self._key_sha(material))
        if path.exists():
            path.unlink()
            self.counters["invalidations"] += 1
            return True
        return False

    def clear(self) -> int:
        removed = 0
        for path in self.root.glob("*.json"):
            path.unlink()
            removed += 1
        self.counters["invalidations"] += removed
        return removed

    def stats(self) -> dict[str, Any]:
        total = self.counters["hits"] + self.counters["misses"]
        return {
            **self.counters,
            "hit_rate": (self.counters["hits"] / total) if total else 0.0,
            "lookup_time_s": self.lookup_time_s,
            "store_time_s": self.store_time_s,
        }


__all__ = ["CACHE_FORMAT", "VerifiedResultCache"]
