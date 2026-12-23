"""Repair loop (TODO2 P1-3).

Generate → extract → verify/execute → discrepancy → repair (K≤4).

Every attempt records: prompt hash, candidate, check result, cost, and
termination reason. Feedback exposes exception type/line only — never
hidden assertions or the reference answer — so repair prompts never leak
the held-out test.

Zero third-party dependencies: stdlib + AnswerCheck + Sandbox.
"""

from __future__ import annotations

import hashlib
import time
from dataclasses import dataclass, field
from typing import Any, Callable

from organforge.infer.sandbox import Sandbox, SandboxResult
from organforge.infer.verifier import AnswerCheck, CheckResult


@dataclass(frozen=True)
class RepairAttempt:
    """A single repair-loop attempt."""

    attempt: int  # 1-based
    prompt_hash: str  # sha256 of the prompt sent to the model this turn
    candidate: str  # raw model output
    extracted: str | None  # answer extracted from candidate
    check_result: CheckResult  # verification outcome
    cost: dict[str, Any]  # latency_s, tokens (estimated), etc.
    termination_reason: str | None  # set only on the final attempt

    def to_dict(self) -> dict[str, Any]:
        return {
            "attempt": self.attempt,
            "prompt_hash": self.prompt_hash,
            "candidate": self.candidate,
            "extracted": self.extracted,
            "check_result": self.check_result.to_dict(),
            "cost": self.cost,
            "termination_reason": self.termination_reason,
        }


@dataclass
class RepairResult:
    """Outcome of a repair-loop run."""

    final_answer: str | None
    passed: bool
    attempts: list[RepairAttempt] = field(default_factory=list)
    total_cost: dict[str, Any] = field(default_factory=dict)
    termination_reason: str = ""  # "pass" | "max_iterations" | "halt" | "error"

    def to_dict(self) -> dict[str, Any]:
        return {
            "final_answer": self.final_answer,
            "passed": self.passed,
            "attempts": [a.to_dict() for a in self.attempts],
            "total_cost": self.total_cost,
            "termination_reason": self.termination_reason,
        }


class RepairLoop:
    """Closed-loop generate → extract → verify → repair.

    Parameters
    ----------
    generate_fn:
        Callable ``(prompt: str) -> str`` that produces a candidate answer.
    checker:
        :class:`AnswerCheck` instance used to verify candidates.
    sandbox:
        Optional :class:`Sandbox` for execution-as-core (executable tasks).
    max_iterations:
        Maximum repair attempts (K). Plan requires K ≤ 4.
    """

    def __init__(
        self,
        generate_fn: Callable[[str], str],
        checker: AnswerCheck,
        sandbox: Sandbox | None = None,
        max_iterations: int = 4,
    ) -> None:
        if not 1 <= max_iterations <= 4:
            raise ValueError("max_iterations (K) must be in [1, 4]")
        self.generate_fn = generate_fn
        self.checker = checker
        self.sandbox = sandbox
        self.max_iterations = max_iterations

    # ------------------------------------------------------------------ #
    # public API
    # ------------------------------------------------------------------ #

    def run(
        self,
        prompt: str,
        *,
        task_type: str = "plain",
        reference: str | None = None,
        strategy: str = "exact",
        **check_kwargs: Any,
    ) -> RepairResult:
        """Run the repair loop.

        Parameters
        ----------
        prompt:
            The user prompt (never contains the reference answer).
        task_type:
            ``"plain"`` (text answer), ``"executable"`` (code run in
            sandbox, stdout used as answer), or ``"halt"`` (immediate
            halt).
        reference:
            Expected answer for verification. Never embedded in repair
            prompts — only compared against the extracted answer.
        strategy:
            AnswerCheck strategy name (exact, numeric, ...).
        check_kwargs:
            Extra kwargs forwarded to the checker (e.g. ``tol`` for
            numeric, ``required``/``forbidden`` for word_boundary).
        """
        attempts: list[RepairAttempt] = []
        total_latency = 0.0
        total_tokens = 0

        current_prompt = prompt
        for attempt in range(1, self.max_iterations + 1):
            start = time.perf_counter()

            # 1. Generate candidate.
            try:
                candidate = self.generate_fn(current_prompt)
            except Exception as exc:  # noqa: BLE001 — generation failure
                attempts.append(
                    RepairAttempt(
                        attempt=attempt,
                        prompt_hash=_hash(current_prompt),
                        candidate="",
                        extracted=None,
                        check_result=AnswerCheck.halt(
                            f"generation error: {type(exc).__name__}"
                        ),
                        cost={"latency_s": time.perf_counter() - start,
                              "tokens": 0},
                        termination_reason="error",
                    )
                )
                return RepairResult(
                    final_answer=None,
                    passed=False,
                    attempts=attempts,
                    total_cost={
                        "latency_s": total_latency,
                        "tokens": total_tokens,
                        "attempts": len(attempts),
                    },
                    termination_reason="error",
                )

            latency = time.perf_counter() - start
            total_latency += latency

            # 2. Extract answer + optionally execute as core.
            extracted, exec_result = self._extract_and_execute(
                candidate, task_type
            )

            # 3. Verify.
            if exec_result is not None:
                # Execution-as-core: sandbox stdout is the answer to check.
                check = self.checker.check(
                    strategy, exec_result.stdout or "", reference,
                    token_probs=None, **check_kwargs,
                )
                cost = {
                    "latency_s": latency,
                    "tokens": _estimate_tokens(candidate),
                    "exec": exec_result.to_dict(),
                }
            else:
                check = self.checker.check(
                    strategy, extracted or "", reference,
                    token_probs=None, **check_kwargs,
                )
                cost = {
                    "latency_s": latency,
                    "tokens": _estimate_tokens(candidate),
                }
            total_tokens += int(cost.get("tokens", 0))

            # 4. Pass → done.
            if check.passed:
                attempts.append(
                    RepairAttempt(
                        attempt=attempt,
                        prompt_hash=_hash(current_prompt),
                        candidate=candidate,
                        extracted=extracted,
                        check_result=check,
                        cost=cost,
                        termination_reason="pass",
                    )
                )
                return RepairResult(
                    final_answer=(exec_result.stdout or "").strip()
                    if exec_result else extracted,
                    passed=True,
                    attempts=attempts,
                    total_cost={
                        "latency_s": total_latency,
                        "tokens": total_tokens,
                        "attempts": len(attempts),
                    },
                    termination_reason="pass",
                )

            # 5. Fail → build repair feedback (exception type/line only,
            #    never the reference or hidden assertions).
            feedback = _build_feedback(check, extracted, candidate, exec_result)
            # Hash the prompt that was actually used to generate this
            # candidate, before current_prompt is overwritten.
            prompt_used_hash = _hash(current_prompt)
            repair_prompt = (
                f"Your previous answer was incorrect. Reason: {feedback}\n"
                f"Original task: {prompt}\n"
                f"Provide a corrected answer."
            )
            current_prompt = repair_prompt

            attempts.append(
                RepairAttempt(
                    attempt=attempt,
                    prompt_hash=prompt_used_hash,
                    candidate=candidate,
                    extracted=extracted,
                    check_result=check,
                    cost=cost,
                    termination_reason=None,
                )
            )

        # Exhausted all iterations without passing.
        return RepairResult(
            final_answer=None,
            passed=False,
            attempts=attempts,
            total_cost={
                "latency_s": total_latency,
                "tokens": total_tokens,
                "attempts": len(attempts),
            },
            termination_reason="max_iterations",
    )

    # ------------------------------------------------------------------ #
    # internals
    # ------------------------------------------------------------------ #

    def _extract_and_execute(
        self, candidate: str, task_type: str
    ) -> tuple[str | None, SandboxResult | None]:
        """Extract the answer from *candidate*.

        For ``"executable"`` tasks, runs the code block in the sandbox and
        returns its stdout as the answer (execution-as-core).
        """
        extracted = _extract_answer(candidate)
        if task_type != "executable" or self.sandbox is None:
            return extracted, None
        code = _extract_code_block(candidate)
        if code is None:
            return extracted, None
        result = self.sandbox.run(
            ["python3", "-c", code],
            check_ast=True,
        )
        return extracted, result


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _estimate_tokens(text: str) -> int:
    """Rough token estimate (4 chars/token). Not a real tokenizer."""
    return max(1, len(text) // 4)


def _extract_answer(candidate: str) -> str | None:
    """Extract the final answer from a candidate.

    Looks for an ``Answer: ...`` marker; falls back to the last non-empty
    line; returns None for empty output.
    """
    if not candidate or not candidate.strip():
        return None
    marker = "Answer:"
    idx = candidate.rfind(marker)
    if idx != -1:
        return candidate[idx + len(marker):].strip()
    lines = [ln for ln in candidate.splitlines() if ln.strip()]
    return lines[-1].strip() if lines else None


def _extract_code_block(candidate: str) -> str | None:
    """Extract a single Python code block (```python ... ```) from *candidate*."""
    start = candidate.find("```python")
    if start == -1:
        start = candidate.find("```")
    if start == -1:
        return None
    start = candidate.find("\n", start)
    if start == -1:
        return None
    end = candidate.find("```", start + 1)
    if end == -1:
        end = len(candidate)
    return candidate[start + 1:end].strip()


def _build_feedback(
    check: CheckResult,
    extracted: str | None,
    candidate: str,
    exec_result: SandboxResult | None,
) -> str:
    """Build repair feedback.

    Exposes exception type/line only — never the reference answer or
    hidden assertions. For execution failures, reports the sandbox error
    type and any traceback line. For checker failures, reports a
    generic outcome without the reference.
    """
    if exec_result is not None and not exec_result.ok:
        parts = [f"execution failed (reason={exec_result.reason})"]
        if exec_result.stderr:
            # Take the last meaningful stderr line (exception type/line).
            lines = [ln for ln in exec_result.stderr.splitlines() if ln.strip()]
            if lines:
                parts.append(f"last error: {lines[-1][:200]}")
        return "; ".join(parts)

    # Checker failure: generic reason only, never the reference.
    reason = (check.reason or "verification failed").lower()
    if check.checker == "exact":
        return "answer did not match expected"
    if check.checker == "numeric":
        return "numeric value outside tolerance"
    if check.checker == "code_output":
        return reason  # syntax error, no reference involved
    if check.checker == "word_boundary":
        return reason  # missing/forbidden words, no reference involved
    if check.checker == "negation_aware":
        return reason  # polarity disagreement, no reference involved
    if check.checker == "halt":
        return reason  # trigger reason, no reference involved
    return reason


__all__ = ["RepairLoop", "RepairAttempt", "RepairResult"]
