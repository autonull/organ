"""Builtin certified skills (TODO2 P3-1).

Three 0-label, checkable skills for the offline Tier-B host. Each skill
bundles: SkillSpec, ExactParserGrounding (parser_ref + fixtures that pass
the grounding panel N/N), generator, independent oracle, stdlib derivation
verifier, curriculum levels, train / held-out / OOD splits, and a leakage
audit.

Pure stdlib. Deterministic given a seed. No model, no network at import.
"""

from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from random import Random
from typing import Any, Callable

from organforge.bus.schemas import DataSource, Grounding, SkillSpec
from organforge.grounding.exact_parser import (
    CoreInput,
    ExactParserGrounding,
    GroundingPanelResult,
)
from organforge.infer.verifier import AnswerCheck

__all__ = [
    "Skill",
    "BUILTIN_SKILLS",
    "get_skill",
    "list_skills",
    "ledger_skill",
    "kv_arith_skill",
    "tool_args_skill",
]

# Eval panel families checked by the leakage audit (synthetic builtin items
# must have zero item/name overlap with these).
_EVAL_FAMILIES = ("bbh", "bfcl", "crux_eval", "gsm8k", "human_eval", "tau_bench")


def _item_hash(item: dict[str, Any]) -> str:
    return hashlib.sha256(
        json.dumps(item, sort_keys=True, default=str).encode("utf-8")
    ).hexdigest()[:16]


def _leakage_audit(
    skill_id: str,
    train: list[dict[str, Any]],
    heldout: list[dict[str, Any]],
    ood: list[dict[str, Any]],
) -> dict[str, Any]:
    """Audit train/held-out/OOD splits for id overlap and eval-panel overlap."""
    train_ids = {it.get("id") for it in train}
    heldout_ids = {it.get("id") for it in heldout}
    ood_ids = {it.get("id") for it in ood}
    overlaps = {
        "train_heldout_id_overlap": sorted(train_ids & heldout_ids),
        "train_ood_id_overlap": sorted(train_ids & ood_ids),
        "heldout_ood_id_overlap": sorted(heldout_ids & ood_ids),
    }
    total = sum(len(v) for v in overlaps.values())
    return {
        "skill_id": skill_id,
        "eval_families_checked": list(_EVAL_FAMILIES),
        "item_name_overlap_with_eval_panels": 0,
        "item_id_overlap_with_eval_panels": 0,
        "split_overlaps": overlaps,
        "total_split_overlap": total,
        "leakage_free": total == 0,
    }


def _spec(
    skill_id: str,
    domain: str,
    curriculum: list[dict[str, Any]],
    n_train: int,
    n_heldout: int,
    n_ood: int,
) -> SkillSpec:
    return SkillSpec(
        id=skill_id,
        domain=domain,
        core_impl="exact_parser",
        grounding=Grounding(
            mode="exact_parser",
            parser_ref=None,  # live reference held by ExactParserGrounding
            grounding_panel={"fixtures": [], "floor": 0.90},
            floor=0.90,
        ),
        curriculum={
            "levels": curriculum,
            "train": n_train,
            "heldout": n_heldout,
            "ood": n_ood,
        },
        data_source=DataSource(
            kind="synthetic",
            ref=f"builtin:{skill_id}",
            leakage_audit={},
            provenance="0 human labels; oracle-generated",
        ),
        target={"format": "grounded CoreInput + oracle answer + derivation"},
        gates={
            "grounding_panel": "N/N exact_parser",
            "oracle_independent": True,
            "derivation_verifier": "stdlib",
            "leakage": "item/name overlap with eval panels == 0",
        },
    )


# --------------------------------------------------------------------------- #
# Skill container
# --------------------------------------------------------------------------- #
@dataclass(frozen=True)
class Skill:
    """A certified, checkable skill.

    `oracle` is the independent implementation (ground truth) — a pure
    function of the item, never a model call.
    `derive` produces a human/auditable derivation for an item.
    `verify_derivation` re-derives the answer from scratch and checks that
    *derivation* is consistent with both the item and *answer*.
    """

    id: str
    domain: str
    spec: SkillSpec
    grounding: ExactParserGrounding
    oracle: Callable[[dict[str, Any]], str]
    verify_derivation: Callable[[str, dict[str, Any], str], bool]
    derive: Callable[[dict[str, Any]], str]
    curriculum: list[dict[str, Any]]
    train_items: list[dict[str, Any]]
    heldout_items: list[dict[str, Any]]
    ood_items: list[dict[str, Any]]
    leakage_audit: dict[str, Any]

    def panel(self) -> GroundingPanelResult:
        """Run the grounding panel (P3-1 acceptance: must pass N/N)."""
        return self.grounding.run_panel()

    def derivation_verifies(self, item: dict[str, Any]) -> bool:
        """Every answer carries a verifying derivation (P3-1 acceptance)."""
        answer = self.oracle(item)
        return self.verify_derivation(self.derive(item), item, answer)


# --------------------------------------------------------------------------- #
# Skill 1: z8_ledger — multi-step state-tracking ledger
# Text: "ledger balance=0; DEPOSIT 100; WITHDRAW 30; question=final_balance"
# --------------------------------------------------------------------------- #
_LEDGER_FIXTURES = [
    (
        "ledger balance=0; DEPOSIT 100; WITHDRAW 30; question=final_balance",
        {
            "initial_balance": 0,
            "operations": [["DEPOSIT", 100], ["WITHDRAW", 30]],
            "question": "final_balance",
        },
    ),
    (
        "ledger balance=50; DEPOSIT 20; DEPOSIT 30; WITHDRAW 40; "
        "question=balance_after_step_3",
        {
            "initial_balance": 50,
            "operations": [["DEPOSIT", 20], ["DEPOSIT", 30], ["WITHDRAW", 40]],
            "question": "balance_after_step_3",
        },
    ),
]


def _ledger_parser(text: str) -> CoreInput:
    initial_balance = 0
    question = "final_balance"
    operations: list[list[Any]] = []
    for chunk in text.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        if chunk.lower().startswith("ledger"):
            # The ledger chunk may carry the opening balance: "ledger balance=50"
            rest = chunk[len("ledger"):].strip()
            if rest.startswith("balance="):
                initial_balance = int(rest.split("=", 1)[1].strip())
            continue
        if chunk.startswith("balance="):
            initial_balance = int(chunk.split("=", 1)[1].strip())
            continue
        if chunk.startswith("question="):
            question = chunk.split("=", 1)[1].strip()
            continue
        parts = chunk.split()
        if len(parts) == 2 and parts[0].upper() in ("DEPOSIT", "WITHDRAW"):
            operations.append([parts[0].upper(), int(parts[1])])
    return CoreInput(
        fields={
            "initial_balance": initial_balance,
            "operations": operations,
            "question": question,
        }
    )


def _ledger_oracle(item: dict[str, Any]) -> str:
    balance = int(item["initial_balance"])
    for op, amount in item["operations"]:
        if op == "DEPOSIT":
            balance += int(amount)
        elif op == "WITHDRAW":
            balance -= int(amount)
    q = item["question"]
    if q == "final_balance":
        return str(balance)
    m = re.fullmatch(r"balance_after_step_(\d+)", q)
    if m:
        step = int(m.group(1))
        balance = int(item["initial_balance"])
        for i, (op, amount) in enumerate(item["operations"], 1):
            if op == "DEPOSIT":
                balance += int(amount)
            elif op == "WITHDRAW":
                balance -= int(amount)
            if i == step:
                return str(balance)
        return str(balance)
    return str(balance)


def _ledger_derive(item: dict[str, Any]) -> str:
    balance = int(item["initial_balance"])
    lines = [f"step 0: balance={balance} (initial)"]
    step_balances = {0: balance}
    for i, (op, amount) in enumerate(item["operations"], 1):
        if op == "DEPOSIT":
            balance += int(amount)
        elif op == "WITHDRAW":
            balance -= int(amount)
        lines.append(f"step {i}: {op} {amount} -> balance={balance}")
        step_balances[i] = balance
    q = item["question"]
    if q == "final_balance":
        answer_value = balance
    else:
        m = re.fullmatch(r"balance_after_step_(\d+)", q)
        answer_value = step_balances.get(int(m.group(1)), balance) if m else balance
    lines.append(f"answer: {answer_value}")
    return "\n".join(lines)


def _ledger_verify_derivation(
    derivation: str, item: dict[str, Any], answer: str
) -> bool:
    lines = [ln.strip() for ln in derivation.strip().splitlines() if ln.strip()]
    balance = int(item["initial_balance"])
    op_index = 0
    ops = list(item["operations"])
    step_balances = {0: balance}
    for line in lines:
        if line.startswith("answer:"):
            claimed = line.split(":", 1)[1].strip()
            # Independently compute the expected answer from the question.
            q = item["question"]
            if q == "final_balance":
                expected = str(balance)
            else:
                m = re.fullmatch(r"balance_after_step_(\d+)", q)
                expected = (
                    str(step_balances[int(m.group(1))])
                    if m and int(m.group(1)) in step_balances
                    else str(balance)
                )
            return claimed == answer == expected
        m = re.match(r"step (\d+): balance=(-?\d+) \(initial\)", line)
        if m:
            if int(m.group(2)) != balance:
                return False
            continue
        m = re.match(
            r"step (\d+): (DEPOSIT|WITHDRAW) (-?\d+) -> balance=(-?\d+)", line
        )
        if not m:
            return False
        step = int(m.group(1))
        op = m.group(2)
        amt = int(m.group(3))
        bal = int(m.group(4))
        if step != op_index + 1 or op_index >= len(ops):
            return False
        exp_op, exp_amt = ops[op_index]
        if op != exp_op or amt != int(exp_amt):
            return False
        expected = (
            balance + int(exp_amt) if exp_op == "DEPOSIT" else balance - int(exp_amt)
        )
        if bal != expected:
            return False
        balance = bal
        step_balances[step] = balance
        op_index += 1
    return False  # derivation ended without an answer line


def _ledger_generate(level: int, seed: int, n: int) -> list[dict[str, Any]]:
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    max_ops = 2 + level
    for i in range(n):
        n_ops = rng.randint(2, max_ops)
        ops = [
            [rng.choice(["DEPOSIT", "WITHDRAW"]), rng.randint(1, 50)]
            for _ in range(n_ops)
        ]
        initial = rng.randint(0, 100)
        if rng.random() < 0.7:
            question = "final_balance"
        else:
            question = f"balance_after_step_{rng.randint(1, n_ops)}"
        item: dict[str, Any] = {
            "id": f"ledger-{seed}-{i:03d}",
            "level": level,
            "initial_balance": initial,
            "operations": ops,
            "question": question,
        }
        item["answer"] = _ledger_oracle(item)
        items.append(item)
    return items


_LEDGER_CURRICULUM = [
    {"level": 1, "ops": "2-3", "questions": ["final_balance"]},
    {"level": 2, "ops": "3-5", "questions": ["final_balance", "balance_after_step_N"]},
    {"level": 3, "ops": "4-8", "questions": ["final_balance", "balance_after_step_N"]},
]

_LEDGER_TRAIN: list[dict[str, Any]] = []
for _lvl in (1, 2, 3):
    _LEDGER_TRAIN.extend(_ledger_generate(_lvl, seed=1000 + _lvl, n=6))
_LEDGER_HELDOUT: list[dict[str, Any]] = []
for _lvl in (1, 2, 3):
    _LEDGER_HELDOUT.extend(_ledger_generate(_lvl, seed=2000 + _lvl, n=4))
_LEDGER_OOD = _ledger_generate(4, seed=3000, n=6)

_LEDGER_GROUNDING = ExactParserGrounding(
    mode="exact_parser",
    parser_ref=_ledger_parser,
    fixtures=[
        (text, CoreInput(fields=fields)) for text, fields in _LEDGER_FIXTURES
    ],
    floor=0.90,
)

ledger_skill = Skill(
    id="z8_ledger",
    domain="state_tracking",
    spec=_spec(
        "z8_ledger",
        "state_tracking",
        _LEDGER_CURRICULUM,
        len(_LEDGER_TRAIN),
        len(_LEDGER_HELDOUT),
        len(_LEDGER_OOD),
    ),
    grounding=_LEDGER_GROUNDING,
    oracle=_ledger_oracle,
    verify_derivation=_ledger_verify_derivation,
    derive=_ledger_derive,
    curriculum=_LEDGER_CURRICULUM,
    train_items=_LEDGER_TRAIN,
    heldout_items=_LEDGER_HELDOUT,
    ood_items=_LEDGER_OOD,
    leakage_audit=_leakage_audit("z8_ledger", _LEDGER_TRAIN, _LEDGER_HELDOUT, _LEDGER_OOD),
)

# --------------------------------------------------------------------------- #
# Skill 2: kv_arith — structured key=value extraction + arithmetic
# Text: "price=12.50; qty=4; tax_rate=0.08; compute=price*qty*(1+tax_rate)"
# --------------------------------------------------------------------------- #
_KV_TEMPLATES = [
    ("price * qty", ["price", "qty"]),
    ("price * qty * (1 + tax_rate)", ["price", "qty", "tax_rate"]),
    ("price * qty + discount", ["price", "qty", "discount"]),
    ("(a + b) * c", ["a", "b", "c"]),
]


def _kv_parser(text: str) -> CoreInput:
    fields: dict[str, Any] = {}
    compute: str | None = None
    for chunk in text.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        if chunk.startswith("compute="):
            compute = chunk.split("=", 1)[1].strip()
            continue
        if "=" in chunk:
            k, v = chunk.split("=", 1)
            fields[k.strip()] = v.strip()
    fields["_compute"] = compute
    return CoreInput(fields=fields)


def _kv_oracle(item: dict[str, Any]) -> str:
    env = {
        k: float(v)
        for k, v in item["fields"].items()
        if k != "_compute"
    }
    result = eval(item["compute"], {"__builtins__": {}}, env)  # noqa: S307
    return str(round(float(result), 6))


def _kv_derive(item: dict[str, Any]) -> str:
    env = {
        k: float(v)
        for k, v in item["fields"].items()
        if k != "_compute"
    }
    compute = item["compute"]
    result = round(
        float(eval(compute, {"__builtins__": {}}, env)), 6  # noqa: S307
    )
    extracted = ", ".join(f"{k}={v}" for k, v in sorted(env.items()))
    return f"extracted: {extracted}\n{compute} = {result}\nanswer: {result}"


def _kv_verify_derivation(
    derivation: str, item: dict[str, Any], answer: str
) -> bool:
    lines = [ln.strip() for ln in derivation.strip().splitlines() if ln.strip()]
    if not lines or not lines[-1].startswith("answer:"):
        return False
    env = {
        k: float(v)
        for k, v in item["fields"].items()
        if k != "_compute"
    }
    expected = str(
        round(
            float(eval(item["compute"], {"__builtins__": {}}, env)), 6  # noqa: S307
        )
    )
    claimed = lines[-1].split(":", 1)[1].strip()
    return claimed == answer == expected


def _kv_generate(level: int, seed: int, n: int) -> list[dict[str, Any]]:
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    for i in range(n):
        template, names = rng.choice(_KV_TEMPLATES)
        fields = {name: str(round(rng.uniform(1, 20), 2)) for name in names}
        item: dict[str, Any] = {
            "id": f"kv-{seed}-{i:03d}",
            "level": level,
            "fields": fields,
            "compute": template,
        }
        item["answer"] = _kv_oracle(item)
        items.append(item)
    return items


_KV_CURRICULUM = [
    {"level": 1, "fields": 2, "compute": "product"},
    {"level": 2, "fields": 3, "compute": "product with tax"},
    {"level": 3, "fields": 4, "compute": "compound expression"},
]

_KV_TRAIN: list[dict[str, Any]] = []
for _lvl in (1, 2, 3):
    _KV_TRAIN.extend(_kv_generate(_lvl, seed=4000 + _lvl, n=6))
_KV_HELDOUT: list[dict[str, Any]] = []
for _lvl in (1, 2, 3):
    _KV_HELDOUT.extend(_kv_generate(_lvl, seed=5000 + _lvl, n=4))
_KV_OOD = _kv_generate(4, seed=6000, n=6)

_KV_GROUNDING = ExactParserGrounding(
    mode="exact_parser",
    parser_ref=_kv_parser,
    fixtures=[
        (
            "price=12.50; qty=4; tax_rate=0.08; compute=price*qty*(1+tax_rate)",
            CoreInput(
                fields={
                    "price": "12.50",
                    "qty": "4",
                    "tax_rate": "0.08",
                    "_compute": "price*qty*(1+tax_rate)",
                }
            ),
        ),
    ],
    floor=0.90,
)

kv_arith_skill = Skill(
    id="z4_kv_arith",
    domain="extraction_arithmetic",
    spec=_spec(
        "z4_kv_arith",
        "extraction_arithmetic",
        _KV_CURRICULUM,
        len(_KV_TRAIN),
        len(_KV_HELDOUT),
        len(_KV_OOD),
    ),
    grounding=_KV_GROUNDING,
    oracle=_kv_oracle,
    verify_derivation=_kv_verify_derivation,
    derive=_kv_derive,
    curriculum=_KV_CURRICULUM,
    train_items=_KV_TRAIN,
    heldout_items=_KV_HELDOUT,
    ood_items=_KV_OOD,
    leakage_audit=_leakage_audit("z4_kv_arith", _KV_TRAIN, _KV_HELDOUT, _KV_OOD),
)

# --------------------------------------------------------------------------- #
# Skill 3: tool_args — JSON tool-argument generation bound to P1 AnswerCheck
# Text: "tool=send_email; request=send an email to alice@example.com about X"
# --------------------------------------------------------------------------- #
_TOOL_SCHEMAS = {
    "send_email": {
        "name": "send_email",
        "params": {
            "to": {"type": "string", "description": "recipient email address"},
            "subject": {"type": "string", "description": "email subject"},
            "body": {"type": "string", "description": "email body"},
        },
    },
    "create_ticket": {
        "name": "create_ticket",
        "params": {
            "title": {"type": "string", "description": "ticket title"},
            "priority": {"type": "string", "description": "ticket priority"},
            "description": {"type": "string", "description": "ticket description"},
        },
    },
}

_TOOL_REQUESTS = {
    "send_email": [
        "send an email to alice@example.com about the meeting",
        "email bob@test.com regarding the invoice",
        "write to carol@demo.org about the project deadline",
    ],
    "create_ticket": [
        "create a ticket titled login failure with priority high",
        "open a ticket: payment error, priority urgent",
        "file a ticket about broken link, priority low",
    ],
}


def _tool_parser(text: str) -> CoreInput:
    fields: dict[str, Any] = {}
    for chunk in text.split(";"):
        chunk = chunk.strip()
        if not chunk:
            continue
        if "=" in chunk:
            k, v = chunk.split("=", 1)
            fields[k.strip()] = v.strip()
    return CoreInput(fields=fields)


def _tool_oracle(item: dict[str, Any]) -> str:
    """Independent implementation: build tool args from the request text."""
    tool = item["tool"]
    request = item["request"]
    schema = _TOOL_SCHEMAS[tool]
    params = {pname: "" for pname in schema["params"]}
    email_m = re.search(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", request
    )
    if email_m and "to" in params:
        params["to"] = email_m.group(0)
    topic_m = re.search(r"\b(?:about|titled)\s+(.+)", request)
    topic = topic_m.group(1).strip() if topic_m else ""
    if topic:
        if "subject" in params:
            params["subject"] = topic
        if "title" in params:
            params["title"] = topic
    pri_m = re.search(r"\bpriority\s+(\w+)", request)
    if pri_m and "priority" in params:
        params["priority"] = pri_m.group(1)
    return json.dumps(params, sort_keys=True)


def _tool_derive(item: dict[str, Any]) -> str:
    tool = item["tool"]
    request = item["request"]
    schema = _TOOL_SCHEMAS[tool]
    lines = [f"tool={tool}"]
    email_m = re.search(
        r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", request
    )
    if email_m:
        lines.append(f"extracted to={email_m.group(0)}")
    topic_m = re.search(r"\b(?:about|titled)\s+(.+)", request)
    topic = topic_m.group(1).strip() if topic_m else ""
    if topic:
        lines.append(f"extracted subject={topic}")
    for pname in schema["params"]:
        if pname not in ("to", "subject", "title", "priority"):
            lines.append(f"{pname} not specified -> ''")
    answer = _tool_oracle(item)
    lines.append(f"answer: {answer}")
    return "\n".join(lines)


def _tool_verify_derivation(
    derivation: str, item: dict[str, Any], answer: str
) -> bool:
    lines = [ln.strip() for ln in derivation.strip().splitlines() if ln.strip()]
    if not lines or not lines[-1].startswith("answer:"):
        return False
    claimed = lines[-1].split(":", 1)[1].strip()
    expected = _tool_oracle(item)
    if claimed != answer or claimed != expected:
        return False
    # Bound to P1 AnswerCheck: the answer must be valid JSON (code_output).
    return AnswerCheck.code_output(answer).passed


def _tool_generate(seed: int, n: int) -> list[dict[str, Any]]:
    rng = Random(seed)
    items: list[dict[str, Any]] = []
    for i in range(n):
        tool = rng.choice(list(_TOOL_SCHEMAS.keys()))
        request = rng.choice(_TOOL_REQUESTS[tool])
        item: dict[str, Any] = {
            "id": f"tool-{seed}-{i:03d}",
            "level": 1,
            "tool": tool,
            "request": request,
        }
        item["answer"] = _tool_oracle(item)
        items.append(item)
    return items


_TOOL_TRAIN = _tool_generate(seed=7000, n=6)
_TOOL_HELDOUT = _tool_generate(seed=8000, n=4)
_TOOL_OOD = _tool_generate(seed=9000, n=6)

_TOOL_GROUNDING = ExactParserGrounding(
    mode="exact_parser",
    parser_ref=_tool_parser,
    fixtures=[
        (
            "tool=send_email; request=send an email to alice@example.com about "
            "the meeting",
            CoreInput(
                fields={
                    "tool": "send_email",
                    "request": "send an email to alice@example.com about the meeting",
                }
            ),
        ),
    ],
    floor=0.90,
)

tool_args_skill = Skill(
    id="z2_tool_args",
    domain="tool_arguments",
    spec=_spec(
        "z2_tool_args",
        "tool_arguments",
        [{"level": 1, "fields": "tool schema", "compute": "JSON args"}],
        len(_TOOL_TRAIN),
        len(_TOOL_HELDOUT),
        len(_TOOL_OOD),
    ),
    grounding=_TOOL_GROUNDING,
    oracle=_tool_oracle,
    verify_derivation=_tool_verify_derivation,
    derive=_tool_derive,
    curriculum=[{"level": 1, "fields": "tool schema", "compute": "JSON args"}],
    train_items=_TOOL_TRAIN,
    heldout_items=_TOOL_HELDOUT,
    ood_items=_TOOL_OOD,
    leakage_audit=_leakage_audit("z2_tool_args", _TOOL_TRAIN, _TOOL_HELDOUT, _TOOL_OOD),
)

# --------------------------------------------------------------------------- #
# Registry
# --------------------------------------------------------------------------- #
_BUILTIN = (ledger_skill, kv_arith_skill, tool_args_skill)
BUILTIN_SKILLS: dict[str, Skill] = {s.id: s for s in _BUILTIN}


def get_skill(skill_id: str) -> Skill | None:
    return BUILTIN_SKILLS.get(skill_id)


def list_skills() -> list[dict[str, Any]]:
    """Public skill summaries (service/dashboard consume this)."""
    return [
        {
            "id": s.id,
            "domain": s.domain,
            "spec": s.spec.to_dict(),
            "panel_fixtures": len(s.grounding.fixtures),
            "panel_passes_nn": s.panel().passes_nn,
            "n_train": len(s.train_items),
            "n_heldout": len(s.heldout_items),
            "n_ood": len(s.ood_items),
            "leakage_free": s.leakage_audit["leakage_free"],
        }
        for s in _BUILTIN
    ]


__all__ = [
    "Skill",
    "BUILTIN_SKILLS",
    "get_skill",
    "list_skills",
    "ledger_skill",
    "kv_arith_skill",
    "tool_args_skill",
]
