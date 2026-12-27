"""Exact calendar/recurrence core (TODO10 W13 C4/R4i).

A hand-written deterministic oracle and replay certifier for calendar
arithmetic: weekday names, month lengths, business-day addition, next/nth
weekday, month shifting with end-of-month clamping, and bounded recurrence
series. Pure stdlib; no host inference or network access.
"""
from __future__ import annotations

import calendar
import datetime
import re
from typing import Any

_FIELD_RE = re.compile(r"([A-Za-z_]+)=([^\s;]+)")
_WEEKDAYS = [
    "Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday",
    "Sunday",
]
_WEEKDAY_INDEX = {name.lower(): i for i, name in enumerate(_WEEKDAYS)}
_RECURRENCE_RULES = {"daily", "weekly", "monthly", "yearly"}
_MAX_BUSINESS_DAYS = 10000


def _fields(prompt: str) -> dict[str, str]:
    lines = prompt.splitlines()
    first = lines[0] if lines else ""
    return dict(_FIELD_RE.findall(first))


def _parse_date(value: str) -> datetime.date:
    if not isinstance(value, str) or not value:
        raise ValueError("missing date")
    return datetime.date.fromisoformat(value)


def _weekday_index(value: str) -> int:
    if not isinstance(value, str):
        raise ValueError("invalid weekday")
    key = value.strip().lower()
    if key not in _WEEKDAY_INDEX:
        raise ValueError(f"invalid weekday: {value!r}")
    return _WEEKDAY_INDEX[key]


def _year_month(year_raw: Any, month_raw: Any) -> tuple[int, int]:
    year = int(str(year_raw).strip())
    month = int(str(month_raw).strip())
    if not (1 <= year <= 9999) or not (1 <= month <= 12):
        raise ValueError("year or month out of range")
    return year, month


def _month_days(year: int, month: int) -> int:
    return calendar.monthrange(year, month)[1]


def _add_business_days(start_raw: str, days_raw: Any) -> str:
    start = _parse_date(start_raw)
    days = int(str(days_raw).strip())
    if abs(days) > _MAX_BUSINESS_DAYS:
        raise ValueError("business day offset out of range")
    step = 1 if days >= 0 else -1
    remaining = abs(days)
    current = start
    while remaining > 0:
        current += datetime.timedelta(days=step)
        if current.weekday() < 5:
            remaining -= 1
    return current.isoformat()


def _next_weekday(date_raw: str, weekday_raw: str) -> str:
    current = _parse_date(date_raw)
    target = _weekday_index(weekday_raw)
    delta = (target - current.weekday()) % 7
    if delta == 0:
        delta = 7
    return (current + datetime.timedelta(days=delta)).isoformat()


def _nth_weekday(
    year_raw: Any, month_raw: Any, weekday_raw: str, n_raw: Any
) -> str:
    year, month = _year_month(year_raw, month_raw)
    target = _weekday_index(weekday_raw)
    n = int(str(n_raw).strip())
    if n < 1:
        raise ValueError("nth weekday must be positive")
    first = datetime.date(year, month, 1)
    offset = (target - first.weekday()) % 7
    day = 1 + offset + 7 * (n - 1)
    if day > _month_days(year, month):
        raise ValueError("nth weekday out of month")
    return datetime.date(year, month, day).isoformat()


def _month_shift(date_raw: str, months_raw: Any) -> str:
    base = _parse_date(date_raw)
    months = int(str(months_raw).strip())
    total = base.year * 12 + (base.month - 1) + months
    year, month_zero = divmod(total, 12)
    month = month_zero + 1
    if not (1 <= year <= 9999):
        raise ValueError("shifted year out of range")
    day = min(base.day, _month_days(year, month))
    return datetime.date(year, month, day).isoformat()


def _recurrence(
    start_raw: str, rule_raw: str, interval_raw: Any, count_raw: Any
) -> list[str]:
    start = _parse_date(start_raw)
    rule = str(rule_raw).strip().lower()
    if rule not in _RECURRENCE_RULES:
        raise ValueError(f"unknown recurrence rule: {rule_raw!r}")
    interval = int(str(interval_raw).strip())
    count = int(str(count_raw).strip())
    if not (1 <= interval <= 1000) or not (1 <= count <= 100):
        raise ValueError("recurrence interval/count out of range")
    dates: list[str] = []
    for index in range(count):
        if rule == "daily":
            dates.append(
                (start + datetime.timedelta(days=interval * index)).isoformat()
            )
        elif rule == "weekly":
            dates.append(
                (start + datetime.timedelta(days=7 * interval * index)).isoformat()
            )
        elif rule == "monthly":
            dates.append(_month_shift(start.isoformat(), interval * index))
        else:
            dates.append(_month_shift(start.isoformat(), 12 * interval * index))
    return dates


def solve(prompt: str) -> dict[str, Any]:
    fields = _fields(prompt)
    op = fields.get("op", "")
    try:
        if op == "weekday":
            result = _WEEKDAYS[_parse_date(fields["date"]).weekday()]
        elif op == "month_days":
            year, month = _year_month(fields["year"], fields["month"])
            result = str(_month_days(year, month))
        elif op == "add_business_days":
            result = _add_business_days(fields["start"], fields["days"])
        elif op == "next_weekday":
            result = _next_weekday(fields["date"], fields["weekday"])
        elif op == "nth_weekday":
            result = _nth_weekday(
                fields["year"], fields["month"], fields["weekday"], fields["n"]
            )
        elif op == "month_shift":
            result = _month_shift(fields["date"], fields["months"])
        elif op == "recurrence":
            result = ",".join(_recurrence(
                fields["start"], fields["rule"],
                fields.get("interval", "1"), fields["count"],
            ))
        else:
            return {"solved": False, "reason": "unknown_op"}
    except (KeyError, ValueError, TypeError) as exc:
        return {"solved": False, "reason": f"calendar_error:{type(exc).__name__}"}
    lines = [f"op: {op}"]
    lines += [f"{key}: {fields[key]}" for key in sorted(fields) if key != "op"]
    lines += [f"result: {result}", f"answer: {result}"]
    return {"solved": True, "answer": result, "derivation": "\n".join(lines)}


def certify(prompt: str, derivation: str, expected: str) -> dict[str, Any]:
    res = solve(prompt)
    base = {"reason": "derivation_rejected", "certified": False, "answer": expected}
    if not res["solved"] or str(res["answer"]).strip() != str(expected).strip():
        return {**base, "reason": "expected_answer_mismatch"}
    lines = {
        ln.split(":", 1)[0].strip(): ln.split(":", 1)[1].strip()
        for ln in derivation.splitlines() if ":" in ln
    }
    expected_lines = {
        ln.split(":", 1)[0].strip(): ln.split(":", 1)[1].strip()
        for ln in res["derivation"].splitlines() if ":" in ln
    }
    ok = (
        lines.get("answer", "") == str(expected).strip()
        and all(lines.get(k) == v for k, v in expected_lines.items())
    )
    return {
        "reason": "exact_replay_certified" if ok else "derivation_rejected",
        "certified": ok,
        "answer": str(expected).strip(),
    }


__all__ = ["certify", "solve"]
