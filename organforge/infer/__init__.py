"""Inference subsystem (README §10; TODO2 P1).

Guarded generation, router bus, closed-loop repair and tool-use.

    from organforge.infer.repair import RepairLoop
    from organforge.infer.tools import ToolUse, ToolSpec
    from organforge.infer.sandbox import Sandbox
    from organforge.infer.verifier import AnswerCheck
"""

from organforge.infer.repair import RepairAttempt, RepairLoop, RepairResult
from organforge.infer.sandbox import Sandbox, SandboxResult, SandboxUnavailable
from organforge.infer.tools import ToolCall, ToolResult, ToolSpec, ToolUse
from organforge.infer.verifier import AnswerCheck, CheckResult

__all__ = [
    "RepairAttempt",
    "RepairLoop",
    "RepairResult",
    "Sandbox",
    "SandboxResult",
    "SandboxUnavailable",
    "ToolCall",
    "ToolResult",
    "ToolSpec",
    "ToolUse",
    "AnswerCheck",
    "CheckResult",
]
