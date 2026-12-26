#!/usr/bin/env python3
"""Unified frozen public-slice builder (TODO8 §2).

Builds disjoint train/dev/confirmation/fresh_ood inventories plus full official
test/validation splits for every supported public dataset, writes per-split
SHA-256 hashes and an id/content leakage audit, and publishes a hash manifest
at ``organforge/skills/public_data/manifest.json``.

Default sizes preserve the frozen TODO7 inventories byte-for-byte at the item
level (512 train / 128 dev / 128 confirmation / 128 fresh_ood for agnews/sst2).
"""
from __future__ import annotations

import argparse
from contextlib import contextmanager
import hashlib
import json
import random
import re
from pathlib import Path

from datasets import load_dataset

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "organforge" / "skills" / "public_data"
CORE_SPLITS = ("train", "dev", "confirmation", "fresh_ood")


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _hash(text: str) -> str:
    return hashlib.sha256(_norm(text).encode("utf-8")).hexdigest()


def _canonical_hash(obj) -> str:
    return hashlib.sha256(
        json.dumps(obj, indent=2, sort_keys=True).encode("utf-8")
    ).hexdigest()


def _take(rows, n, seen, seed):
    order = list(range(len(rows)))
    random.Random(seed).shuffle(order)
    out = []
    for idx in order:
        if len(out) >= n:
            break
        row = rows[idx]
        h = _hash(row["content"])
        if h in seen:
            continue
        seen.add(h)
        out.append(row)
    return out


def _audit(splits: dict[str, list[dict]]) -> dict:
    """Id + normalized content overlap across the four core splits."""
    ids = {k: {str(it["id"]) for it in splits[k]} for k in CORE_SPLITS}
    hashes = {
        k: {_hash(str(it.get("content", it["prompt"]))) for it in splits[k]}
        for k in CORE_SPLITS
    }
    overlap = {}
    for i, a in enumerate(CORE_SPLITS):
        for b in CORE_SPLITS[i + 1:]:
            overlap[f"{a}_{b}_id"] = sorted(ids[a] & ids[b])
            overlap[f"{a}_{b}_content"] = sorted(hashes[a] & hashes[b])
    total = sum(len(v) for v in overlap.values())
    return {
        "core_splits": list(CORE_SPLITS),
        "overlaps": overlap,
        "total_split_overlap": total,
        "leakage_free": total == 0,
    }


def _write(name: str, payload: dict) -> dict:
    OUT.mkdir(parents=True, exist_ok=True)
    payload["split_hashes"] = {
        k: _canonical_hash(v) for k, v in payload["splits"].items()
        if isinstance(v, list)
    }
    payload["leakage_audit"] = _audit(payload["splits"])
    path = OUT / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True))
    counts = {k: len(v) for k, v in payload["splits"].items() if isinstance(v, list)}
    info = {
        "file": path.name,
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
        "source": payload["source"],
        "split_sizes": counts,
        "split_hashes": payload["split_hashes"],
        "leakage_free": payload["leakage_audit"]["leakage_free"],
    }
    print(f"{name}: {counts} leakage_free={info['leakage_free']}")
    return info


@contextmanager
def _sizes(train: int, dev: int, confirm: int, ood: int):
    """Temporarily override split sizes (for frozen small-slice inventories)."""
    global N_TRAIN, N_DEV, N_CONFIRM, N_OOD
    saved = (N_TRAIN, N_DEV, N_CONFIRM, N_OOD)
    N_TRAIN, N_DEV, N_CONFIRM, N_OOD = train, dev, confirm, ood
    try:
        yield
    finally:
        N_TRAIN, N_DEV, N_CONFIRM, N_OOD = saved


def _finish(name, source, format_note, splits, prompt_map, id_prefix,
            full_splits=None):
    def build(split, rows):
        out = []
        for i, row in enumerate(rows):
            item = dict(row)
            item["id"] = f"{id_prefix}-{split}-{i:04d}"
            item["prompt"] = prompt_map(row)
            out.append(item)
        return out

    payload = {
        "name": name,
        "source": source,
        "answer_format": format_note,
        "splits": {k: build(k, v) for k, v in splits.items()},
    }
    if full_splits:
        meta = {}
        for split_name, (rows, relation, official_size) in full_splits.items():
            payload["splits"][split_name] = build(split_name, rows)
            meta[split_name] = {
                "relation": relation,
                "official_size": int(official_size or len(rows)),
            }
        payload["full_split_meta"] = meta
    return _write(name, payload)


def _carve_full(official_rows, core_splits, seen_content: set[str]) -> list[dict]:
    """Return official rows disjoint by normalized content from all core splits."""
    excluded = {_hash(str(r["content"])) for split in core_splits.values() for r in split}
    excluded |= seen_content
    return [r for r in official_rows if _hash(str(r["content"])) not in excluded]


N_TRAIN = 512
N_DEV = 128
N_CONFIRM = 128
N_OOD = 128


def build_sst2() -> None:
    train = load_dataset("stanfordnlp/sst2", split="train")
    val = load_dataset("stanfordnlp/sst2", split="validation")
    test = load_dataset("stanfordnlp/sst2", split="test")
    seen: set[str] = set()

    def rows(ds):
        return [
            {"content": r["sentence"], "sentence": r["sentence"],
             "label": int(r["label"])}
            for r in ds if int(r["label"]) in (0, 1)
        ]

    splits = {
        "train": _take(rows(train), N_TRAIN, seen, 7001),
        "dev": _take(rows(val), N_DEV, seen, 7002),
        "confirmation": _take(rows(val), N_CONFIRM, seen, 7003),
        "fresh_ood": _take(rows(val), N_OOD, seen, 7004),
    }

    def prompt(r):
        return (
            f"Review: {r['sentence'].strip()}\n"
            "Classify the sentiment. Answer A for negative or B for positive. "
            "Answer with one letter."
        )

    return _finish(
        "sst2", "stanfordnlp/sst2", "single-letter A=negative B=positive",
        splits, prompt, "sst2",
        full_splits={
            "full_validation": (
                rows(val),
                "all 872 labeled official validation rows (superset of "
                "dev/confirmation/fresh_ood); HF test split of 1,821 is unlabeled",
                872,
            ),
        },
    )


def build_agnews() -> None:
    train = load_dataset("ag_news", split="train")
    test = load_dataset("ag_news", split="test")
    seen: set[str] = set()

    def rows(ds):
        return [
            {"content": r["text"], "text": r["text"], "label": int(r["label"])}
            for r in ds
        ]

    splits = {
        "train": _take(rows(train), N_TRAIN, seen, 7101),
        "dev": _take(rows(train), N_DEV, seen, 7102),
        "confirmation": _take(rows(test), N_CONFIRM, seen, 7103),
        "fresh_ood": _take(rows(test), N_OOD, seen, 7104),
    }
    full = _carve_full(rows(test), splits, seen)

    def prompt(r):
        return (
            f"News: {r['text'].strip()}\n"
            "Classify the topic. Answer A for World, B for Sports, "
            "C for Business, D for Sci/Tech. Answer with one letter."
        )

    return _finish(
        "agnews", "ag_news",
        "single-letter A=World B=Sports C=Business D=Sci/Tech",
        splits, prompt, "agnews",
        full_splits={
            "full_test": (
                full,
                "official 7,600 test minus 256 carved confirmation/fresh_ood "
                "and any content duplicates",
                7600,
            )
        },
    )


def build_trec() -> None:
    train = load_dataset("CogComp/trec", revision="refs/convert/parquet", split="train")
    test = load_dataset("CogComp/trec", revision="refs/convert/parquet", split="test")
    labels = ["ABBR", "DESC", "ENTY", "HUM", "LOC", "NUM"]
    names = train.features["coarse_label"].names
    seen: set[str] = set()

    def rows(ds):
        out = []
        for r in ds:
            name = names[int(r["coarse_label"])]
            if name not in labels:
                continue
            out.append({
                "content": r["text"], "question": r["text"],
                "label": labels.index(name),
            })
        return out

    splits = {
        "train": _take(rows(train), N_TRAIN, seen, 7401),
        "dev": _take(rows(test), N_DEV, seen, 7402),
        "confirmation": _take(rows(test), N_CONFIRM, seen, 7403),
        "fresh_ood": _take(rows(test), N_OOD, seen, 7404),
    }
    full = _carve_full(rows(test), splits, seen)

    def prompt(r):
        return (
            f"Question: {r['question'].strip()}\n"
            "Classify the question type. Answer A for ABBR, B for DESC, "
            "C for ENTY, D for HUM, E for LOC, F for NUM. Answer with one letter."
        )

    return _finish(
        "trec", "CogComp/trec:coarse_label",
        "single-letter A=ABBR B=DESC C=ENTY D=HUM E=LOC F=NUM",
        splits, prompt, "trec",
        full_splits={
            "full_test": (
                full,
                "official 500 test rows minus carved confirmation/fresh_ood",
                500,
            )
        },
    )


def build_dbpedia() -> None:
    train = load_dataset("dbpedia_14", split="train")
    test = load_dataset("dbpedia_14", split="test")
    letters = "ABCDEFGHIJKLMN"
    seen: set[str] = set()

    def rows(ds):
        return [
            {"content": r["content"], "title": r["title"],
             "text": r["content"], "label": int(r["label"])}
            for r in ds if int(r["label"]) < 14
        ]

    splits = {
        "train": _take(rows(train), N_TRAIN, seen, 7501),
        "dev": _take(rows(test), N_DEV, seen, 7502),
        "confirmation": _take(rows(test), N_CONFIRM, seen, 7503),
        "fresh_ood": _take(rows(test), N_OOD, seen, 7504),
    }
    def prompt(r):
        opts = ", ".join(f"{letters[i]} for class {i}" for i in range(14))
        return (
            f"Article: {r['title'].strip()} — {r['text'].strip()[:400]}\n"
            f"Classify the topic. Answer {opts}. Answer with one letter."
        )

    return _finish(
        "dbpedia", "dbpedia_14",
        "single-letter A..N for classes 0..13",
        splits, prompt, "dbpedia",
    )


@_sizes(64, 64, 64, 64)
def build_bbh_boolean() -> None:
    ds = load_dataset("lukaemon/bbh", "boolean_expressions", split="test")
    rows = [
        {"content": r["input"], "input": r["input"],
         "answer": str(r["target"]).strip()}
        for r in ds
    ]
    random.Random(7201).shuffle(rows)
    chunks = {
        "train": rows[:N_TRAIN],
        "dev": rows[N_TRAIN:N_TRAIN + N_DEV],
        "confirmation": rows[N_TRAIN + N_DEV:N_TRAIN + N_DEV + N_CONFIRM],
        "fresh_ood": rows[N_TRAIN + N_DEV + N_CONFIRM:],
    }

    def prompt(r):
        return (
            "Evaluate the boolean expression and answer True or False.\n"
            f"{r['input']}\nAnswer with one word."
        )

    return _finish(
        "bbh_boolean", "lukaemon/bbh:boolean_expressions",
        "single-word True/False", chunks, prompt, "bbh-bool",
    )


def _single_token_answers(ans: str, tokenizer) -> bool:
    if not re.fullmatch(r"-?\d+(?:\.\d+)?", ans):
        return False
    try:
        ids = tokenizer.encode(ans, add_special_tokens=False)
    except Exception:
        return False
    return len(ids) == 1


@_sizes(64, 64, 64, 64)
def build_gsm8k() -> None:
    from transformers import AutoTokenizer
    from organforge.experiments.runner import resolve_hf_model_path

    tok = AutoTokenizer.from_pretrained(
        resolve_hf_model_path("Qwen2.5-0.5B-Instruct"),
        local_files_only=True,
    )
    train = load_dataset("openai/gsm8k", "main", split="train")
    test = load_dataset("openai/gsm8k", "main", split="test")

    def rows(ds):
        out = []
        for r in ds:
            m = re.search(r"####\s*([^\s]+)", r["answer"])
            if not m:
                continue
            ans = m.group(1).replace(",", "")
            if not _single_token_answers(ans, tok):
                continue
            out.append({
                "content": r["question"], "question": r["question"],
                "answer": ans,
            })
        return out

    seen: set[str] = set()
    splits = {
        "train": _take(rows(train), N_TRAIN, seen, 7301),
        "dev": _take(rows(train), N_DEV, seen, 7302),
        "confirmation": _take(rows(test), N_CONFIRM, seen, 7303),
        "fresh_ood": _take(rows(test), N_OOD, seen, 7304),
    }

    def prompt(r):
        return (
            "Solve the problem and answer with only the final number.\n"
            f"{r['question'].strip()}\nAnswer:"
        )

    return _finish(
        "gsm8k_single_token", "openai/gsm8k:main",
        "single-token numeric answer (Qwen2.5-0.5B-Instruct tokenizer); "
        "filtered single-token subset",
        splits, prompt, "gsm8k",
    )


BUILDERS = {
    "sst2": build_sst2,
    "agnews": build_agnews,
    "trec": build_trec,
    "dbpedia": build_dbpedia,
    "bbh_boolean": build_bbh_boolean,
    "gsm8k_single_token": build_gsm8k,
}


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--train", type=int, default=512)
    p.add_argument("--dev", type=int, default=128)
    p.add_argument("--confirmation", type=int, default=128)
    p.add_argument("--ood", type=int, default=128)
    p.add_argument("--targets", nargs="+", default=list(BUILDERS))
    args = p.parse_args(argv)
    global N_TRAIN, N_DEV, N_CONFIRM, N_OOD
    N_TRAIN, N_DEV, N_CONFIRM, N_OOD = (
        args.train, args.dev, args.confirmation, args.ood
    )
    entries = {}
    for target in args.targets:
        if target not in BUILDERS:
            raise SystemExit(f"Unknown target: {target}")
        before = (OUT / f"{target}.json").stat().st_mtime if (OUT / f"{target}.json").exists() else 0
        info = BUILDERS[target]()
        after = (OUT / f"{target}.json").stat().st_mtime
        entries[target] = info
        _ = (before, after)
    manifest_path = OUT / "manifest.json"
    manifest = {
        "format": "organforge-public-slices-v1",
        "split_sizes_requested": {
            "train": N_TRAIN, "dev": N_DEV,
            "confirmation": N_CONFIRM, "fresh_ood": N_OOD,
        },
        "targets": entries,
    }
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True))
    print(f"manifest -> {manifest_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
