#!/usr/bin/env python3
"""Dev-only calibration and held-out generators for TODO10 §10 expanded cores."""

from __future__ import annotations

import datetime
import json
import random
from typing import Any

from organforge.grounding.cpr import CORE_SPECS
from organforge.grounding.exact_cores_extra import SOLVERS
from organforge.grounding.exact_ops_cores import SOLVERS as OPS_SOLVERS

EXTRA_CORES = list(SOLVERS)
OPS_CORES = list(OPS_SOLVERS)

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


_OPS_NAMES = ["Alice", "Bob", "Cara", "Dan", "Eve", "Finn", "Gina", "Hugo",
              "Iris", "Jack", "Kate", "Liam", "Mona", "Noah", "Owen", "Pia"]
_DEPTS = ["eng", "ops", "sales", "hr"]
_TEAMS = ["red", "blue", "green"]
_UNIT_POOL = ["m", "km", "cm", "mm", "mi", "ft", "in", "yd"]


def _make_sql(rng: random.Random, offset: int) -> str:
    table = rng.choice(["employees", "students"])
    n_rows = rng.randint(5, 12)
    if table == "employees":
        rows = []
        for i in range(n_rows):
            rows.append({
                "id": i + 1,
                "name": f"{rng.choice(_OPS_NAMES)}{offset % 97 + i}",
                "dept": rng.choice(_DEPTS),
                "salary": rng.randint(40, 220),
            })
        threshold = rng.randint(60, 180)
        template = rng.randrange(6)
        if template == 0:
            query = (f"SELECT name, salary FROM employees WHERE salary >= {threshold} "
                     "ORDER BY salary DESC, name ASC")
        elif template == 1:
            query = ("SELECT dept, COUNT(*) AS n FROM employees "
                     "GROUP BY dept ORDER BY dept ASC")
        elif template == 2:
            query = ("SELECT dept, SUM(salary) AS total FROM employees "
                     "GROUP BY dept ORDER BY total DESC, dept ASC")
        elif template == 3:
            prefix = rows[rng.randrange(len(rows))]["name"][0]
            query = (f"SELECT name FROM employees WHERE name LIKE '{prefix}%' "
                     "ORDER BY name ASC")
        elif template == 4:
            query = ("SELECT dept, MIN(salary) AS low, MAX(salary) AS high "
                     "FROM employees GROUP BY dept ORDER BY dept ASC")
        else:
            query = ("SELECT COUNT(*) AS n FROM employees "
                     f"WHERE salary >= {threshold}")
    else:
        rows = []
        for i in range(n_rows):
            rows.append({
                "id": i + 1,
                "name": f"{rng.choice(_OPS_NAMES)}{offset % 89 + i}",
                "team": rng.choice(_TEAMS),
                "score": rng.randint(30, 100),
            })
        threshold = rng.randint(50, 85)
        template = rng.randrange(5)
        if template == 0:
            query = (f"SELECT name, score FROM students WHERE score >= {threshold} "
                     "ORDER BY score DESC, name ASC")
        elif template == 1:
            query = ("SELECT team, COUNT(*) AS n FROM students "
                     "GROUP BY team ORDER BY team ASC")
        elif template == 2:
            query = ("SELECT team, SUM(score) AS total FROM students "
                     "GROUP BY team ORDER BY total DESC, team ASC")
        elif template == 3:
            prefix = rows[rng.randrange(len(rows))]["name"][0]
            query = (f"SELECT name FROM students WHERE name LIKE '{prefix}%' "
                     "ORDER BY name ASC")
        else:
            query = (f"SELECT COUNT(*) AS n FROM students WHERE score >= {threshold}")
    data = json.dumps(rows, sort_keys=True, separators=(",", ":"))
    return f"sql_query table={table}\nrows: {data}\nquery: {query}"


def _make_cidr(rng: random.Random, offset: int) -> str:
    import ipaddress

    version = 4 if rng.random() < 0.6 else 6
    if version == 4:
        bits = 32
        prefix = rng.randint(8, 30)
        address = rng.randint(0, 2 ** 32 - 1)
        addr_text = str(ipaddress.IPv4Address(address))
    else:
        bits = 128
        prefix = rng.randint(32, 112)
        address = int(ipaddress.IPv6Address("2001:db8::")) | rng.randint(0, 2 ** 96 - 1)
        addr_text = str(ipaddress.IPv6Address(address))
    network = ipaddress.ip_network(f"{addr_text}/{prefix}", strict=False)
    op = rng.choice([
        "network", "broadcast", "prefix", "num_addresses", "contains",
        "overlaps", "ip_to_int", "int_to_ip", "ip_version",
    ])
    if op in ("network", "broadcast", "prefix", "num_addresses"):
        return f"cidr_arith op={op} cidr={network.with_prefixlen}"
    if op == "contains":
        if rng.random() < 0.5:
            ip_text = str(network.network_address + rng.randint(0, network.num_addresses - 1))
        else:
            ip_text = str(ipaddress.ip_address(address ^ (1 << (bits - 1))))
        return f"cidr_arith op=contains cidr={network.with_prefixlen} ip={ip_text}"
    if op == "overlaps":
        other_prefix = rng.randint(4, max(4, prefix))
        other_address = int(network.network_address) ^ (rng.randint(0, 1) << (bits - other_prefix))
        other = ipaddress.ip_network(
            f"{ipaddress.ip_address(other_address)}/{other_prefix}", strict=False
        )
        return f"cidr_arith op=overlaps a={network.with_prefixlen} b={other.with_prefixlen}"
    if op == "ip_to_int":
        return f"cidr_arith op=ip_to_int ip={addr_text}"
    if op == "int_to_ip":
        return f"cidr_arith op=int_to_ip version={version} value={address}"
    return f"cidr_arith op=ip_version ip={addr_text}"


def _make_ops(core: str, rng: random.Random, offset: int) -> dict[str, Any]:
    from organforge.grounding.exact_ops_cores import SOLVERS as OPS_SOLVERS

    prompt = _make_sql(rng, offset) if core == "sql_query" else _make_cidr(rng, offset)
    res = OPS_SOLVERS[core](prompt)
    if not res["solved"]:
        raise RuntimeError(f"ops generator produced unsolvable prompt: {prompt} -> {res}")
    return {
        "prompt": prompt, "core": core, "selector": CORE_SPECS[core]["selector"],
        "derivation": res["derivation"], "gold_answer": res["answer"],
        "source": "ops_heldout" if offset >= 10000 else "ops_dev",
    }


def ops_items(n_per_core: int, seed: int, heldout: bool = False) -> list[dict[str, Any]]:
    from organforge.grounding.exact_ops_cores import SOLVERS as OPS_SOLVERS

    out = []
    for index, core in enumerate(OPS_SOLVERS):
        rng = random.Random(seed + (8000 if heldout else 200) + index * 10007)
        for i in range(n_per_core):
            out.append(_make_ops(core, rng, (10000 if heldout else 0) + i))
    return out


def pipeline_items(n_per_chain: int, seed: int, heldout: bool = False
                   ) -> list[dict[str, Any]]:
    import datetime
    from organforge.capability.pipeline import (
        DEFAULT_AUTHORIZED_PIPELINES, pipeline_prompt, render_pipeline_steps,
    )

    rng = random.Random(seed + (9500 if heldout else 350))
    out: list[dict[str, Any]] = []
    for chain_id, spec in DEFAULT_AUTHORIZED_PIPELINES.items():
        for i in range(n_per_chain):
            if chain_id == "convert_then_eval":
                u_from, u_to = rng.sample(_UNIT_POOL, 2)
                fields = {
                    "value": rng.randint(1, 400), "u_from": u_from, "u_to": u_to,
                    "mult": rng.randint(2, 9), "add": rng.randint(0, 20),
                }
            elif chain_id == "json_then_convert":
                u_from, u_to = rng.sample(_UNIT_POOL, 2)
                fields = {
                    "distance": rng.randint(1, 900), "u_from": u_from, "u_to": u_to,
                }
            else:
                day = datetime.date(2020, 1, 1) + datetime.timedelta(
                    days=rng.randint(0, 3600)
                )
                fields = {"date": day.isoformat(), "days": rng.randint(1, 120)}
            out.append({
                "chain_id": chain_id,
                "selector": spec["token"],
                "prompt": pipeline_prompt(chain_id, fields),
                "steps": render_pipeline_steps(chain_id, fields),
                "fields": fields,
                "source": "pipeline_heldout" if heldout else "pipeline_dev",
            })
    return out


# Paraphrase templates avoid boolean tokens so expression extraction is stable.
PARAPHRASE_CALIBRATION_TEMPLATES = [
    {"id": "cal_0", "prefix": "Solve this task.\n",
     "suffix": "\nAnswer carefully."},
    {"id": "cal_1", "prefix": "Task instance:\n",
     "suffix": "\nBe concise and follow the requested format."},
    {"id": "cal_2", "prefix": "Please process the following.\n",
     "suffix": "\nCheck every step before giving the final value."},
    {"id": "cal_3", "prefix": "Input:\n",
     "suffix": "\nUse exact deterministic reasoning."},
]
PARAPHRASE_HELDOUT_TEMPLATES = [
    {"id": "held_0", "prefix": "Handle the following request.\n",
     "suffix": "\nProvide the final result using the required convention."},
    {"id": "held_1", "prefix": "Task request:\n",
     "suffix": "\nWork through the task methodically."},
    {"id": "held_2", "prefix": "Evaluate the item below.\n",
     "suffix": "\nApply the same rules without shortcuts."},
    {"id": "held_3", "prefix": "Instance:\n",
     "suffix": "\nKeep the response focused on the exact answer."},
]
_FIRST_LINE_CORES = {
    "z8_ledger", "z4_kv_arith", *EXTRA_CORES, *OPS_CORES, "calendar_arith",
}


def apply_paraphrase(prompt: str, core: str, template: dict[str, str]) -> str:
    prefix = "" if core in _FIRST_LINE_CORES else template["prefix"]
    return f"{prefix}{prompt}{template['suffix']}"


def paraphrase_items(items: list[dict[str, Any]],
                     templates: list[dict[str, str]]) -> list[dict[str, Any]]:
    counters: dict[str, int] = {}
    out: list[dict[str, Any]] = []
    for item in items:
        core = str(item.get("core", "QUIET_HOST"))
        index = counters.get(core, 0)
        counters[core] = index + 1
        template = templates[index % len(templates)]
        cloned = dict(item)
        cloned["prompt"] = apply_paraphrase(str(item["prompt"]), core, template)
        cloned["paraphrase_template"] = template["id"]
        cloned["source"] = f"{item.get('source', 'item')}:paraphrased"
        out.append(cloned)
    return out


NOISE_CALIBRATION_TEMPLATES = [
    {"id": "cal_n0",
     "text": "The weather today feels mild with a light breeze."},
    {"id": "cal_n1",
     "text": "A quiet afternoon brings pleasure from reading a book."},
    {"id": "cal_n2",
     "text": "The garden needs water with morning sunlight."},
    {"id": "cal_n3",
     "text": "Friends often share tea with gentle conversation."},
]
NOISE_HELDOUT_TEMPLATES = [
    {"id": "held_n0",
     "text": "Mornings in the valley feel calm with clear skies."},
    {"id": "held_n1",
     "text": "A warm cup of tea helps people relax."},
    {"id": "held_n2",
     "text": "The library holds many shelves of interesting stories."},
    {"id": "held_n3",
     "text": "People enjoy walking along the river at dusk."},
]
NOISE_PLACEMENTS = ("before", "after", "both")


def apply_distractor(prompt: str, core: str, template: dict[str, str],
                     placement: str) -> tuple[str, str]:
    """Insert a neutral distractor before/after the prompt; return effective placement.

    First-line exact cores parse only their first line, so a leading distractor
    is omitted for them (same rule as paraphrase templates); suffix distractors
    are always applied.
    """
    text = template["text"]
    prefix_ok = core not in _FIRST_LINE_CORES
    out = prompt
    if placement in ("before", "both") and prefix_ok:
        out = f"{text}\n{out}"
    if placement in ("after", "both") or (
        placement == "before" and not prefix_ok
    ):
        out = f"{out}\n{text}"
    effective = {
        "before": "before" if prefix_ok else "after",
        "after": "after",
        "both": "both" if prefix_ok else "after",
    }[placement]
    return out, effective


def noisy_items(items: list[dict[str, Any]],
                templates: list[dict[str, str]],
                placements: tuple[str, ...] = NOISE_PLACEMENTS
                ) -> list[dict[str, Any]]:
    counters: dict[str, int] = {}
    out: list[dict[str, Any]] = []
    for item in items:
        core = str(item.get("core", "QUIET_HOST"))
        index = counters.get(core, 0)
        counters[core] = index + 1
        template = templates[index % len(templates)]
        placement = placements[index % len(placements)]
        cloned = dict(item)
        noisy, effective = apply_distractor(
            str(item["prompt"]), core, template, placement
        )
        cloned["prompt"] = noisy
        cloned["noise_template"] = template["id"]
        cloned["noise_placement"] = placement
        cloned["noise_placement_effective"] = effective
        cloned["source"] = f"{item.get('source', 'item')}:noisy"
        out.append(cloned)
    return out
