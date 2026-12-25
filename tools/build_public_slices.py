#!/usr/bin/env python3
"""Build frozen public-benchmark slices for TODO7 R2.

Reads official public datasets from the HF cache (or downloads once), freezes
disjoint train/dev/confirmation/fresh-OOD inventories under
``organforge/skills/public_data/``, and records source + split metadata.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import re
from pathlib import Path

from datasets import load_dataset

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "organforge" / "skills" / "public_data"


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip().lower())


def _take(rows, n, seen, seed):
    order = list(range(len(rows)))
    random.Random(seed).shuffle(order)
    out = []
    for idx in order:
        if len(out) >= n:
            break
        row = rows[idx]
        h = hashlib.sha256(_norm(row["content"]).encode()).hexdigest()
        if h in seen:
            continue
        seen.add(h)
        out.append(row)
    return out


def _write(name: str, payload: dict) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / f"{name}.json"
    path.write_text(json.dumps(payload, indent=2, sort_keys=True))
    counts = {
        k: len(v) for k, v in payload["splits"].items()
        if isinstance(v, list)
    }
    print(f"{name}: {counts} -> {path}")


N_TRAIN = 64
N_DEV = 64
N_CONFIRM = 64
N_OOD = 64


def _finish(name, source, format_note, splits, prompt_map, id_prefix):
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
    _write(name, payload)


def build_sst2() -> None:
    train = load_dataset("stanfordnlp/sst2", split="train")
    val = load_dataset("stanfordnlp/sst2", split="validation")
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

    _finish(
        "sst2", "stanfordnlp/sst2", "single-letter A=negative B=positive",
        splits, prompt, "sst2",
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

    def prompt(r):
        return (
            f"News: {r['text'].strip()}\n"
            "Classify the topic. Answer A for World, B for Sports, "
            "C for Business, D for Sci/Tech. Answer with one letter."
        )

    _finish(
        "agnews", "ag_news",
        "single-letter A=World B=Sports C=Business D=Sci/Tech",
        splits, prompt, "agnews",
    )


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

    _finish(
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

    _finish(
        "gsm8k_single_token", "openai/gsm8k:main",
        "single-token numeric answer (Qwen2.5-0.5B-Instruct tokenizer); "
        "filtered single-token subset",
        splits, prompt, "gsm8k",
    )


def main(argv=None) -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--train", type=int, default=64)
    p.add_argument("--dev", type=int, default=64)
    p.add_argument("--confirmation", type=int, default=64)
    p.add_argument("--ood", type=int, default=64)
    p.add_argument(
        "--targets", nargs="+",
        default=["sst2", "agnews", "bbh_boolean", "gsm8k_single_token"],
    )
    args = p.parse_args(argv)
    builders = {
        "sst2": build_sst2,
        "agnews": build_agnews,
        "bbh_boolean": build_bbh_boolean,
        "gsm8k_single_token": build_gsm8k,
    }
    global N_TRAIN, N_DEV, N_CONFIRM, N_OOD
    N_TRAIN, N_DEV, N_CONFIRM, N_OOD = args.train, args.dev, args.confirmation, args.ood
    for target in args.targets:
        builders[target]()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
