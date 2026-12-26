#!/usr/bin/env python3
"""Dev-only calibration and held-out generators for TODO10 §10 expanded cores."""

from __future__ import annotations

import datetime
import json
import random
from typing import Any

from organforge.grounding.cpr import CORE_SPECS
from organforge.grounding.exact_cores_extra import SOLVERS

EXTRA_CORES = list(SOLVERS)

_LENGTH_UNITS = ["m", "km", "cm", "mm", "mi", "ft", "in", "yd"]
_MASS_UNITS = ["kg", "g", "mg", "lb", "oz"]
_TIME_UNITS = ["s", "min", "h", "day"]
_TEMP_UNITS = ["c", "f", "k"]
_UNIT_GROUPS = [_LENGTH_UNITS, _MASS_UNITS, _TIME_UNITS, _TEMP_UNITS]
_PATTERNS = ["integer", "iso_date", "hex_color", "email", "word"]


def _make(core: str, rng: random.Random, offset: int) -> dict[str, Any]:
    if core == "unit_convert":
        group = _UNIT_GROUPS[rng.randrange(len(_UNIT_GROUPS))]
        src, dst = rng.sample(group, 2)
        value = rng.randint(1, 500) if group != _TEMP_UNITS else rng.randint(-20, 220)
        prompt = f"unit_convert value={value} from={src} to={dst}"
    elif core == "date_arith":
        start = datetime.date(2020, 1, 1) + datetime.timedelta(days=rng.randint(0, 3600))
        op = rng.choice(["add_days", "sub_days", "days_between"])
        if op == "days_between":
            end = start + datetime.timedelta(days=rng.randint(1, 120))
            prompt = f"date_arith start={start.isoformat()} op={op} end={end.isoformat()}"
        else:
            prompt = (f"date_arith start={start.isoformat()} op={op} "
                      f"value={rng.randint(1, 120)}")
    elif core == "json_query":
        doc = {"alpha": {"beta": [rng.randint(1, 999), {"gamma": rng.randint(1, 999)}]},
               "delta": {"epsilon": rng.choice(["red", "blue", "green"])}}
        path = rng.choice(["alpha.beta.0", "alpha.beta.1.gamma", "delta.epsilon"])
        prompt = f"json_query path={path}\njson: {json.dumps(doc, sort_keys=True)}"
    elif core == "py_ast_eval":
        a, b, c = rng.randint(2, 40), rng.randint(2, 20), rng.randint(2, 12)
        expr = rng.choice([
            f"({a} + {b}) * {c}", f"{a} * {b} - {c}", f"({a} - {b}) / 2",
            f"{a} % {b} + {c}", f"({a} + {b}) // {c}",
        ])
        prompt = f"py_ast_eval expr={expr}"
    elif core == "regex_extract":
        pid = _PATTERNS[rng.randrange(len(_PATTERNS))]
        samples = {
            "integer": lambda r: f"v={r.randint(-99, 999)} and n={r.randint(1, 99)}",
            "iso_date": lambda r: f"on {2020 + r.randint(0, 6)}-0{r.randint(1, 9)}-1{r.randint(0, 9)}",
            "hex_color": lambda r: f"color #{r.randint(0, 0xffffff):06x}",
            "email": lambda r: f"user{r.randint(1, 999)}@example{r.randint(1, 9)}.org",
            "word": lambda r: r.choice(["alpha", "bravo", "delta", "gamma", "sigma"]),
        }
        text = f"{samples[pid](rng)}; {samples[pid](rng)}; item {offset}"
        prompt = f"regex_extract pattern={pid} text={text}"
    else:
        raise ValueError(f"Unknown extra core: {core}")
    res = SOLVERS[core](prompt)
    if not res["solved"]:
        raise RuntimeError(f"generator produced unsolvable prompt: {prompt} -> {res}")
    return {
        "prompt": prompt, "core": core, "selector": CORE_SPECS[core]["selector"],
        "derivation": res["derivation"], "gold_answer": res["answer"],
        "source": "extra_dev" if offset < 10000 else "extra_heldout",
    }


def extra_items(n_per_core: int, seed: int, heldout: bool = False) -> list[dict[str, Any]]:
    rng = random.Random(seed + (9000 if heldout else 100))
    out = []
    for core in EXTRA_CORES:
        for i in range(n_per_core):
            out.append(_make(core, rng, (20000 if heldout else 0) + i))
    return out
