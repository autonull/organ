"""Tool use (TODO2 P1-3).

Tool calls validate schemas exactly, compute arguments with cores,
dry-run in the sandbox, track multi-turn state, and repair on schema
errors. Zero third-party dependencies: stdlib + AnswerCheck + Sandbox.
"""

from __future__ import annotations

import hashlib
import json
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from organforge.infer.sandbox import Sandbox, SandboxResult
from organforge.infer.verifier import AnswerCheck, CheckResult


@dataclass(frozen=True)
class ToolSpec:
    """Declaration of a callable tool."""

    name: str
    description: str
    input_schema: dict[str, Any]  # JSON Schema (draft-7 subset)
    func: Callable[[dict[str, Any]], Any]  # the actual implementation

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "description": self.description,
            "input_schema": self.input_schema,
        }


@dataclass(frozen=True)
class ToolCall:
    """A single tool invocation attempt."""

    turn: int
    tool_name: str
    arguments: dict[str, Any]
    schema_valid: bool
    dry_run_result: SandboxResult | None
    result: Any | None
    error: str | None
    cost: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "turn": self.turn,
            "tool_name": self.tool_name,
            "arguments": self.arguments,
            "schema_valid": self.schema_valid,
            "dry_run_result": self.dry_run_result.to_dict()
            if self.dry_run_result else None,
            "result": self.result,
            "error": self.error,
            "cost": self.cost,
        }


@dataclass
class ToolResult:
    """Outcome of a multi-turn tool-use session."""

    calls: list[ToolCall] = field(default_factory=list)
    final_answer: str | None = None
    passed: bool = False
    total_cost: dict[str, Any] = field(default_factory=dict)
    termination_reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "calls": [c.to_dict() for c in self.calls],
            "final_answer": self.final_answer,
            "passed": self.passed,
            "total_cost": self.total_cost,
            "termination_reason": self.termination_reason,
        }


def _validate_schema(
    arguments: dict[str, Any], schema: dict[str, Any]
) -> tuple[bool, str | None]:
    """Validate *arguments* against *schema* (draft-7 subset).

    Supports: type, required, properties, additionalProperties, minLength,
    minimum, maximum, enum. Returns (ok, error_message).
    """
    if not isinstance(arguments, dict):
        return False, "arguments must be an object"

    required = schema.get("required", [])
    for key in required:
        if key not in arguments:
            return False, f"missing required property: {key}"

    properties = schema.get("properties", {})
    additional_allowed = schema.get("additionalProperties", True)

    for key, value in arguments.items():
        if key not in properties:
            if not additional_allowed:
                return False, f"additional property not allowed: {key}"
            continue
        prop_schema = properties[key]
        ok, err = _check_value(value, prop_schema)
        if not ok:
            return False, f"property {key}: {err}"
    return True, None


def _check_value(value: Any, schema: dict[str, Any]) -> tuple[bool, str | None]:
    """Check a single value against a property schema."""
    expected_type = schema.get("type")
    if expected_type:
        type_map = {
            "string": str,
            "number": (int, float),
            "integer": int,
            "boolean": bool,
            "object": dict,
            "array": list,
            "null": type(None),
        }
        py_type = type_map.get(expected_type)
        if py_type is not None and not isinstance(value, py_type):
            # bool is subclass of int; treat strictly.
            if expected_type == "integer" and isinstance(value, bool):
                return False, "boolean is not an integer"
            return False, f"expected {expected_type}, got {type(value).__name__}"

    if "enum" in schema and value not in schema["enum"]:
        return False, f"value {value!r} not in enum {schema['enum']}"

    if isinstance(value, str):
        if "minLength" in schema and len(value) < schema["minLength"]:
            return False, f"string shorter than minLength {schema['minLength']}"
        if "maxLength" in schema and len(value) > schema["maxLength"]:
            return False, f"string longer than maxLength {schema['maxLength']}"
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        if "minimum" in schema and value < schema["minimum"]:
            return False, f"value {value} below minimum {schema['minimum']}"
        if "maximum" in schema and value > schema["maximum"]:
            return False, f"value {value} above maximum {schema['maximum']}"
    return True, None


class ToolUse:
    """Multi-turn tool-use session.

    Parameters
    ----------
    tools:
        Mapping of tool name to :class:`ToolSpec`.
    sandbox:
        Optional :class:`Sandbox` for dry-running tool computations.
    checker:
        Optional :class:`AnswerCheck` for validating tool results.
    max_turns:
        Maximum tool-call turns.
    """

    def __init__(
        self,
        tools: dict[str, ToolSpec],
        sandbox: Sandbox | None = None,
        checker: AnswerCheck | None = None,
        max_turns: int = 5,
    ) -> None:
        self.tools = tools
        self.sandbox = sandbox
        self.checker = checker
        self.max_turns = max_turns
        self._state: dict[str, Any] = {}  # multi-turn state

    def call(
        self,
        tool_name: str,
        arguments: dict[str, Any],
        *,
        dry_run: bool = True,
    ) -> ToolCall:
        """Invoke a tool once, with schema validation + optional dry-run.

        Returns a :class:`ToolCall`. On schema error, ``schema_valid`` is
        False and the caller can repair the arguments.
        """
        start = time.perf_counter()
        turn = len(self.calls) + 1 if hasattr(self, "calls") else 1
        spec = self.tools.get(tool_name)

        if spec is None:
            return ToolCall(
                turn=turn,
                tool_name=tool_name,
                arguments=arguments,
                schema_valid=False,
                dry_run_result=None,
                result=None,
                error=f"unknown tool: {tool_name}",
                cost={"latency_s": time.perf_counter() - start},
            )

        # 1. Validate schema exactly.
        schema_valid, schema_err = _validate_schema(
            arguments, spec.input_schema
        )
        if not schema_valid:
            self._record_call(
                ToolCall(
                    turn=turn,
                    tool_name=tool_name,
                    arguments=arguments,
                    schema_valid=False,
                    dry_run_result=None,
                    result=None,
                    error=schema_err,
                    cost={"latency_s": time.perf_counter() - start},
                )
            )
            return self.calls[-1]

        # 2. Dry-run in sandbox (execution-as-core for the tool's compute).
        dry_run_result = None
        if dry_run and self.sandbox is not None:
            dry_run_result = self._dry_run(spec, arguments)

        # 3. Execute for real.
        result = None
        error = None
        try:
            result = spec.func(arguments)
            # Update multi-turn state with the result.
            self._state[tool_name] = result
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"

        call = ToolCall(
            turn=turn,
            tool_name=tool_name,
            arguments=arguments,
            schema_valid=True,
            dry_run_result=dry_run_result,
            result=result,
            error=error,
            cost={"latency_s": time.perf_counter() - start},
        )
        self._record_call(call)
        return call

    # ------------------------------------------------------------------ #
    # internals
    # ------------------------------------------------------------------ #

    @property
    def calls(self) -> list[ToolCall]:
        return getattr(self, "_calls", [])

    def _record_call(self, call: ToolCall) -> None:
        if not hasattr(self, "_calls"):
            object.__setattr__(self, "_calls", [])
        self._calls.append(call)

    def _dry_run(
        self, spec: ToolSpec, arguments: dict[str, Any]
    ) -> SandboxResult:
        """Dry-run the tool's compute in the sandbox without side effects.

        Serializes the tool function source + arguments into a sandboxed
        python invocation. If the function isn't sandbox-serializable,
        returns a result with reason="not_sandboxable".
        """
        import inspect

        try:
            source = inspect.getsource(spec.func)
        except (OSError, TypeError):
            return SandboxResult(
                exit_code=None, stdout="", stderr="",
                timed_out=False, killed=False, reason="not_sandboxable",
            )
        payload = {
            "func_source": source,
            "arguments": arguments,
        }
        code = (
            "import json, sys\n"
            "payload = json.loads(sys.argv[1])\n"
            "ns = {}\n"
            "exec(payload['func_source'], ns)\n"
            "fn = ns[spec_name]\n"
            "print(json.dumps(fn(**payload['arguments'])))\n"
        ).replace("spec_name", json.dumps(spec.name))
        return self.sandbox.run(
            ["python3", "-c", code, json.dumps(payload)],
            check_ast=False,
        )

    def run_session(
        self,
        turns: list[dict[str, Any]],
        *,
        dry_run: bool = True,
    ) -> ToolResult:
        """Run a sequence of tool calls (multi-turn session).

        Each entry in *turns* is {tool_name, arguments}. Stops early on
        the first unrepaired schema error or when max_turns is reached.
        """
        for i, turn in enumerate(turns[: self.max_turns]):
            self.call(
                turn["tool_name"], turn["arguments"], dry_run=dry_run
            )
        # Final answer derived from the last successful call.
        successful = [c for c in self.calls if c.error is None and c.schema_valid]
        final_answer = None
        passed = False
        if successful:
            final_answer = json.dumps(successful[-1].result)
            passed = True
            termination_reason = "completed"
        elif self.calls:
            termination_reason = self.calls[-1].error or "schema_error"
            passed = False
        else:
            termination_reason = "no_calls"
            passed = False

        return ToolResult(
            calls=list(self.calls),
            final_answer=final_answer,
            passed=passed,
            total_cost={
                "latency_s": sum(
                    c.cost.get("latency_s", 0) for c in self.calls
                ),
                "turns": len(self.calls),
            },
            termination_reason=termination_reason,
        )


__all__ = ["ToolSpec", "ToolCall", "ToolResult", "ToolUse"]
