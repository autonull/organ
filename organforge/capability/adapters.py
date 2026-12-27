"""Thin manifest-driven adapters for TODO11 W18 T9_41.

One CoreRuntime contract behind Python SDK, local HTTP handler, CLI, and
OpenAI/MCP-style tool schemas. Adapters translate transport only; they never
invent new statuses or certify statistical skills.
"""
from __future__ import annotations

import json
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

from organforge.capability.runtime import CoreRuntime, describe_capabilities
from organforge.grounding.cpr import CORE_SPECS


class PythonSDK:
    def __init__(self, program: Any):
        self.program = program
        self.runtime = CoreRuntime(program)

    def describe(self) -> dict[str, Any]:
        cards = describe_capabilities(self.program)
        cards["plan_schema"] = {
            "operations": ["solve", "verify", "replay", "describe", "plan"],
            "statuses": ["certified", "abstain", "error", "proposal"],
            "evidence_levels": ["exact_certified", "statistical_skill"],
        }
        return cards

    def solve(self, prompt: str, core_id: str, *, derivation: str | None = None,
              expected: str | None = None, mode: str | None = None) -> dict[str, Any]:
        return self.runtime.solve(prompt, core_id=core_id, derivation=derivation,
                                  expected=expected, mode=mode)

    def verify(self, candidate: dict[str, Any]) -> dict[str, Any]:
        return self.runtime.verify_candidate(candidate)

    def plan(self, goal: str) -> dict[str, Any]:
        cores = [c for c in CORE_SPECS if c in getattr(self.program, "core_refs", [])]
        return {
            "format": "organforge-capability-plan-v1",
            "goal": goal,
            "program_digest": (
                self.program.program_digest() if hasattr(self.program, "program_digest") else ""
            ),
            "steps": [{"operation": "describe", "cores": cores},
                      {"operation": "solve", "requires": "core_id + prompt"}],
            "at_most_one_active": True,
        }

    def replay(self, receipt: dict[str, Any], *, prompt: str | None = None,
               derivation: str | None = None,
               expected: str | None = None) -> dict[str, Any]:
        return self.runtime.replay_receipt(
            receipt, prompt=prompt, derivation=derivation, expected=expected
        )


def describe_tool_schemas(program: Any) -> dict[str, Any]:
    cards = PythonSDK(program).describe()
    tool_names = {t["function"]["name"] for t in cards["tools"]}
    if "organforge_plan" not in tool_names:
        cards["tools"].append({
            "type": "function",
            "function": {
                "name": "organforge_plan",
                "description": "Return a deterministic capability plan for a goal.",
                "parameters": {
                    "type": "object",
                    "properties": {"goal": {"type": "string"}},
                    "required": ["goal"],
                },
            },
        })
    return cards


def call_tool(program: Any, name: str, arguments: dict[str, Any]) -> dict[str, Any]:
    sdk = PythonSDK(program)
    try:
        if name == "organforge_describe_capabilities":
            return sdk.describe()
        if name == "organforge_solve":
            return sdk.solve(
                str(arguments["prompt"]), str(arguments["core_id"]),
                derivation=arguments.get("derivation"),
                expected=arguments.get("expected"), mode=arguments.get("mode"),
            )
        if name == "organforge_verify":
            return sdk.verify(dict(arguments))
        if name == "organforge_plan":
            return sdk.plan(str(arguments.get("goal", "")))
        if name == "organforge_replay_receipt":
            return sdk.replay(dict(arguments.get("receipt") or {}),
                              prompt=arguments.get("prompt"),
                              derivation=arguments.get("derivation"),
                              expected=arguments.get("expected"))
    except KeyError as exc:
        return sdk.runtime.solve("", core_id="__missing__") | {
            "status": "error", "reason": f"missing_argument:{exc.args[0]}",
        }
    return sdk.runtime.solve("", core_id="__missing__") | {
        "status": "error", "reason": f"unknown_tool:{name}",
    }


class HTTPAdapter:
    """Thin local JSON HTTP handler around PythonSDK."""

    def __init__(self, program: Any):
        self.sdk = PythonSDK(program)

    def handle(self, method: str, path: str, body: bytes | str | dict | None = None
               ) -> tuple[int, dict[str, Any]]:
        if method != "POST":
            return 405, self.sdk.runtime.solve("", core_id="__method__") | {
                "status": "error", "reason": "method_not_allowed",
            }
        if isinstance(body, (bytes, bytearray)):
            raw = body.decode("utf-8")
        elif isinstance(body, str):
            raw = body
        elif isinstance(body, dict):
            raw = json.dumps(body)
        else:
            raw = ""
        try:
            payload = json.loads(raw) if raw else {}
        except json.JSONDecodeError:
            return 400, self.sdk.runtime.solve("", core_id="__json__") | {
                "status": "error", "reason": "malformed_json",
            }
        routes = {
            "/v1/describe": lambda: self.sdk.describe(),
            "/v1/solve": lambda: self.sdk.solve(
                str(payload.get("prompt", "")), str(payload.get("core_id", "")),
                derivation=payload.get("derivation"),
                expected=payload.get("expected"), mode=payload.get("mode"),
            ),
            "/v1/verify": lambda: self.sdk.verify(dict(payload)),
            "/v1/plan": lambda: self.sdk.plan(str(payload.get("goal", ""))),
            "/v1/replay": lambda: self.sdk.replay(
                dict(payload.get("receipt") or {}),
                prompt=payload.get("prompt"),
                derivation=payload.get("derivation"),
                expected=payload.get("expected"),
            ),
            "/v1/tool": lambda: call_tool(
                self.sdk.program, str(payload.get("name", "")),
                dict(payload.get("arguments") or {}),
            ),
        }
        if path not in routes:
            return 404, self.sdk.runtime.solve("", core_id="__path__") | {
                "status": "error", "reason": "unknown_path",
            }
        try:
            return 200, routes[path]()
        except KeyError as exc:
            return 400, self.sdk.runtime.solve("", core_id="__args__") | {
                "status": "error", "reason": f"missing_argument:{exc.args[0]}",
            }

    def serve(self, host: str = "127.0.0.1", port: int = 0):
        adapter = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self):  # noqa: N802
                length = int(self.headers.get("Content-Length", "0"))
                raw = self.rfile.read(length)
                code, result = adapter.handle("POST", self.path, raw)
                data = json.dumps(result, sort_keys=True).encode("utf-8")
                self.send_response(code)
                self.send_header("Content-Type", "application/json")
                self.send_header("Content-Length", str(len(data)))
                self.end_headers()
                self.wfile.write(data)

            def log_message(self, fmt, *args):  # noqa: A003
                return

        server = ThreadingHTTPServer((host, port), Handler)
        return server


def run_cli(program: Any, argv: list[str]) -> tuple[int, dict[str, Any]]:
    """Deterministic CLI adapter: `operation [json-payload]`."""
    sdk = PythonSDK(program)
    if not argv:
        return 2, sdk.runtime.solve("", core_id="__cli__") | {
            "status": "error", "reason": "missing_operation",
        }
    operation = argv[0]
    raw = argv[1] if len(argv) > 1 else "{}"
    try:
        payload = json.loads(raw)
        if not isinstance(payload, dict):
            raise ValueError("payload_not_object")
    except Exception:
        return 2, sdk.runtime.solve("", core_id="__cli__") | {
            "status": "error", "reason": "malformed_json",
        }
    try:
        if operation == "describe":
            return 0, sdk.describe()
        if operation == "solve":
            return 0, sdk.solve(
                str(payload["prompt"]), str(payload["core_id"]),
                derivation=payload.get("derivation"),
                expected=payload.get("expected"), mode=payload.get("mode"),
            )
        if operation == "verify":
            return 0, sdk.verify(payload)
        if operation == "plan":
            return 0, sdk.plan(str(payload.get("goal", "")))
        if operation == "replay":
            return 0, sdk.replay(
                dict(payload.get("receipt") or {}),
                prompt=payload.get("prompt"),
                derivation=payload.get("derivation"),
                expected=payload.get("expected"),
            )
        return 2, sdk.runtime.solve("", core_id="__cli__") | {
            "status": "error", "reason": f"unknown_operation:{operation}",
        }
    except KeyError as exc:
        return 2, sdk.runtime.solve("", core_id="__cli__") | {
            "status": "error", "reason": f"missing_argument:{exc.args[0]}",
        }


__all__ = [
    "HTTPAdapter", "PythonSDK", "call_tool", "describe_tool_schemas", "run_cli",
]
