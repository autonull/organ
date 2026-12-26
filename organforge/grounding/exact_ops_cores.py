"""Read-only SQL and CIDR/IP exact cores with independent replay certifiers
(TODO10 W1 C1+C2). Pure stdlib; SQL executes only against an in-memory
database with a read-only authorizer; no host inference or network access.
"""
from __future__ import annotations

import ipaddress
import json
import re
import sqlite3
from typing import Any

_IDENT = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_WRITE_ACTIONS = {
    getattr(sqlite3, name) for name in (
        "SQLITE_INSERT", "SQLITE_UPDATE", "SQLITE_DELETE", "SQLITE_CREATE_INDEX",
        "SQLITE_CREATE_TABLE", "SQLITE_CREATE_TEMP_INDEX", "SQLITE_CREATE_TEMP_TABLE",
        "SQLITE_CREATE_TEMP_TRIGGER", "SQLITE_CREATE_TEMP_VIEW", "SQLITE_CREATE_TRIGGER",
        "SQLITE_CREATE_VIEW", "SQLITE_DROP_INDEX", "SQLITE_DROP_TABLE",
        "SQLITE_DROP_TEMP_INDEX", "SQLITE_DROP_TEMP_TABLE", "SQLITE_DROP_TEMP_TRIGGER",
        "SQLITE_DROP_TEMP_VIEW", "SQLITE_DROP_TRIGGER", "SQLITE_DROP_VIEW",
        "SQLITE_ALTER_TABLE", "SQLITE_REINDEX", "SQLITE_ANALYZE", "SQLITE_CREATE_VTABLE",
        "SQLITE_DROP_VTABLE", "SQLITE_ATTACH", "SQLITE_DETACH", "SQLITE_PRAGMA",
    ) if hasattr(sqlite3, name)
}
_ALLOWED_ACTIONS = {
    getattr(sqlite3, name) for name in (
        "SQLITE_SELECT", "SQLITE_READ", "SQLITE_FUNCTION", "SQLITE_RECURSIVE",
    ) if hasattr(sqlite3, name)
}


def _parse_sql_prompt(prompt: str) -> tuple[str, list[dict[str, Any]], str]:
    lines = [line.strip() for line in prompt.splitlines() if line.strip()]
    if not lines:
        raise ValueError("empty sql prompt")
    table_m = re.search(r"(?<![A-Za-z_])table=([A-Za-z_][A-Za-z0-9_]*)", lines[0])
    if not table_m:
        raise ValueError("missing table name")
    table = table_m.group(1)
    rows_raw = None
    query = None
    for line in lines[1:]:
        if line.startswith("rows:"):
            rows_raw = line[len("rows:"):].strip()
        elif line.startswith("query:"):
            query = line[len("query:"):].strip()
    if rows_raw is None or query is None:
        raise ValueError("missing rows or query")
    rows = json.loads(rows_raw)
    if not isinstance(rows, list) or not rows or not all(isinstance(r, dict) for r in rows):
        raise ValueError("rows must be a non-empty list of objects")
    if not query or ";" in query or not re.match(r"(?is)^\s*(SELECT|WITH)\b", query):
        raise ValueError("only a single read-only SELECT query is allowed")
    return table, rows, query


def _run_sql(table: str, rows: list[dict[str, Any]], query: str) -> tuple[list[str], list[list[Any]]]:
    if not _IDENT.match(table):
        raise ValueError(f"invalid table name: {table!r}")
    columns = list(rows[0])
    for column in columns:
        if not _IDENT.match(str(column)):
            raise ValueError(f"invalid column name: {column!r}")
    if any(list(row) != columns for row in rows):
        raise ValueError("all rows must share the same columns")
    conn = sqlite3.connect(":memory:")
    try:
        col_defs = ", ".join(f'"{c}"' for c in columns)
        conn.execute(f'CREATE TABLE "{table}" ({col_defs})')
        placeholders = ", ".join("?" for _ in columns)
        conn.executemany(
            f'INSERT INTO "{table}" VALUES ({placeholders})',
            [[row[c] for c in columns] for row in rows],
        )

        def authorizer(action: int, arg1, arg2, dbname, source) -> int:  # noqa: ANN001
            if action in _ALLOWED_ACTIONS:
                return sqlite3.SQLITE_OK
            return sqlite3.SQLITE_DENY

        conn.set_authorizer(authorizer)
        try:
            cursor = conn.execute(query)
            result_columns = [d[0] for d in (cursor.description or [])]
            result_rows = [list(row) for row in cursor.fetchall()]
        except sqlite3.DatabaseError as exc:
            raise ValueError(f"sql query rejected: {exc}") from exc
        return result_columns, result_rows
    finally:
        conn.set_authorizer(None)
        conn.close()


def _sql_query(prompt: str) -> dict[str, Any]:
    try:
        table, rows, query = _parse_sql_prompt(prompt)
        columns, result = _run_sql(table, rows, query)
    except (ValueError, KeyError, TypeError, json.JSONDecodeError) as exc:
        return {"solved": False, "reason": f"sql_error:{type(exc).__name__}"}
    answer = json.dumps(result, separators=(",", ":"), ensure_ascii=False)
    derivation = (
        f"query: {query}\n"
        f"columns: {json.dumps(columns, separators=(',', ':'), ensure_ascii=False)}\n"
        f"rows: {answer}\n"
        f"answer: {answer}"
    )
    return {"solved": True, "answer": answer, "derivation": derivation}


def _fields(first_line: str) -> dict[str, str]:
    return dict(re.findall(r"([A-Za-z_]+)=([^\s;]+)", first_line))


def _cidr_arith(prompt: str) -> dict[str, Any]:
    first = prompt.splitlines()[0]
    fields = _fields(first)
    op = fields.get("op", "")
    try:
        if op == "network":
            result = str(ipaddress.ip_network(fields["cidr"], strict=False).network_address)
        elif op == "broadcast":
            result = str(ipaddress.ip_network(fields["cidr"], strict=False).broadcast_address)
        elif op == "prefix":
            result = str(ipaddress.ip_network(fields["cidr"], strict=False).prefixlen)
        elif op == "num_addresses":
            result = str(ipaddress.ip_network(fields["cidr"], strict=False).num_addresses)
        elif op == "contains":
            result = str(ipaddress.ip_address(fields["ip"]) in
                         ipaddress.ip_network(fields["cidr"], strict=False))
        elif op == "overlaps":
            result = str(ipaddress.ip_network(fields["a"], strict=False).overlaps(
                ipaddress.ip_network(fields["b"], strict=False)))
        elif op == "ip_to_int":
            result = str(int(ipaddress.ip_address(fields["ip"])))
        elif op == "int_to_ip":
            value = int(fields["value"])
            version = int(fields.get("version", "4"))
            if version == 4:
                if not (0 <= value < 2 ** 32):
                    raise ValueError("IPv4 integer out of range")
                result = str(ipaddress.IPv4Address(value))
            elif version == 6:
                if not (0 <= value < 2 ** 128):
                    raise ValueError("IPv6 integer out of range")
                result = str(ipaddress.IPv6Address(value))
            else:
                raise ValueError("unsupported IP version")
        elif op == "ip_version":
            result = str(ipaddress.ip_address(fields["ip"]).version)
        else:
            return {"solved": False, "reason": "unknown_op"}
    except (KeyError, ValueError) as exc:
        return {"solved": False, "reason": f"cidr_error:{type(exc).__name__}"}
    lines = [f"op: {op}"]
    lines += [f"{key}: {fields[key]}" for key in sorted(fields) if key != "op"]
    lines += [f"result: {result}", f"answer: {result}"]
    return {"solved": True, "answer": result, "derivation": "\n".join(lines)}


SOLVERS = {
    "sql_query": _sql_query,
    "cidr_arith": _cidr_arith,
}


def solve(core_id: str, prompt: str) -> dict[str, Any]:
    if core_id not in SOLVERS:
        raise ValueError(f"Unknown ops core: {core_id!r}")
    return SOLVERS[core_id](prompt)


def certify(core_id: str, prompt: str, derivation: str, expected: str) -> dict[str, Any]:
    res = solve(core_id, prompt)
    base = {"reason": "derivation_rejected", "certified": False, "answer": expected}
    if not res["solved"] or str(res["answer"]).strip() != str(expected).strip():
        return {**base, "reason": "expected_answer_mismatch"}
    lines = {ln.split(":", 1)[0].strip(): ln.split(":", 1)[1].strip()
             for ln in derivation.splitlines() if ":" in ln}
    expected_lines = {ln.split(":", 1)[0].strip(): ln.split(":", 1)[1].strip()
                      for ln in res["derivation"].splitlines() if ":" in ln}
    ok = (
        lines.get("answer", "") == str(expected).strip()
        and all(lines.get(k) == v for k, v in expected_lines.items())
    )
    return {"reason": "exact_replay_certified" if ok else "derivation_rejected",
            "certified": ok, "answer": str(expected).strip()}


__all__ = ["SOLVERS", "certify", "solve"]
