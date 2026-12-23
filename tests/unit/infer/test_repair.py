"""P1-3 unit tests: Repair loop.

- pass on first attempt
- repair succeeds on second attempt
- max_iterations exhaustion (terminates within K)
- halt on generation error
- execution-as-core uses sandbox stdout
- no hidden-test leakage: reference never appears in repair prompts
"""

from __future__ import annotations

from organforge.infer.repair import RepairLoop
from organforge.infer.sandbox import Sandbox, SandboxResult
from organforge.infer.verifier import AnswerCheck


def _make_checker() -> AnswerCheck:
    return AnswerCheck()


def test_pass_on_first_attempt():
    checker = _make_checker()
    calls = []

    def generate(prompt: str) -> str:
        calls.append(prompt)
        return "Answer: 42"

    loop = RepairLoop(generate, checker, max_iterations=4)
    result = loop.run("What is 2+2?", reference="42", strategy="exact")

    assert result.passed is True
    assert result.termination_reason == "pass"
    assert result.final_answer == "42"
    assert len(result.attempts) == 1
    assert result.attempts[0].check_result.passed is True
    # Only the original prompt was sent (no repair prompts leaked).
    assert calls == ["What is 2+2?"]


def test_repair_succeeds_on_second_attempt():
    checker = _make_checker()
    states = {"n": 0}

    def generate(prompt: str) -> str:
        states["n"] += 1
        if states["n"] == 1:
            return "Answer: 7"  # wrong
        return "Answer: 42"  # corrected

    loop = RepairLoop(generate, checker, max_iterations=4)
    result = loop.run("What is 2+2?", reference="42", strategy="exact")

    assert result.passed is True
    assert result.termination_reason == "pass"
    assert len(result.attempts) == 2
    assert result.attempts[0].check_result.passed is False
    assert result.attempts[1].check_result.passed is True
    # The second prompt is a repair prompt, not the original.
    assert result.attempts[1].prompt_hash != result.attempts[0].prompt_hash


def test_no_hidden_test_leakage_in_repair_prompts():
    """The reference answer must never appear in a repair prompt."""
    checker = _make_checker()
    prompts_seen = []

    def generate(prompt: str) -> str:
        prompts_seen.append(prompt)
        return "Answer: wrong"

    loop = RepairLoop(generate, checker, max_iterations=4)
    result = loop.run("task", reference="SECRET_ANSWER_12345", strategy="exact")

    assert result.passed is False  # never gets the secret right
    assert result.termination_reason == "max_iterations"
    # The reference must not appear in any prompt sent to the model.
    for p in prompts_seen:
        assert "SECRET_ANSWER_12345" not in p


def test_terminates_within_k():
    checker = _make_checker()

    def generate(prompt: str) -> str:
        return "Answer: wrong"

    loop = RepairLoop(generate, checker, max_iterations=3)
    result = loop.run("task", reference="right", strategy="exact")

    assert result.passed is False
    assert result.termination_reason == "max_iterations"
    assert len(result.attempts) == 3  # exactly K attempts


def test_max_iterations_must_be_in_range():
    checker = _make_checker()

    def generate(prompt: str) -> str:
        return "x"

    for bad_k in (0, 5, -1):
        try:
            RepairLoop(generate, checker, max_iterations=bad_k)
            assert False, f"expected ValueError for K={bad_k}"
        except ValueError:
            pass


def test_halt_on_generation_error():
    checker = _make_checker()

    def generate(prompt: str) -> str:
        raise RuntimeError("model down")

    loop = RepairLoop(generate, checker, max_iterations=4)
    result = loop.run("task", reference="x", strategy="exact")

    assert result.passed is False
    assert result.termination_reason == "error"
    assert len(result.attempts) == 1
    assert result.attempts[0].check_result.checker == "halt"


def test_execution_as_core_uses_sandbox_stdout():
    """For executable tasks, sandbox stdout is the answer checked."""
    checker = _make_checker()
    sandbox = Sandbox()  # bwrap available

    def generate(prompt: str) -> str:
        return "```python\nprint(42)\n```"

    loop = RepairLoop(generate, checker, sandbox=sandbox, max_iterations=4)
    result = loop.run("compute", task_type="executable",
                      reference="42", strategy="exact")

    assert result.passed is True
    assert result.final_answer == "42"
    assert result.attempts[0].cost["exec"]["ok"] is True


def test_attempts_record_cost_and_hash():
    checker = _make_checker()

    def generate(prompt: str) -> str:
        return "Answer: 42"

    loop = RepairLoop(generate, checker, max_iterations=4)
    result = loop.run("task", reference="42", strategy="exact")

    attempt = result.attempts[0]
    assert attempt.prompt_hash  # non-empty
    assert attempt.candidate == "Answer: 42"
    assert "latency_s" in attempt.cost
    assert "tokens" in attempt.cost
    assert attempt.termination_reason == "pass"


def test_result_to_dict_roundtrip():
    checker = _make_checker()

    def generate(prompt: str) -> str:
        return "Answer: 42"

    loop = RepairLoop(generate, checker, max_iterations=4)
    result = loop.run("task", reference="42", strategy="exact")
    d = result.to_dict()
    assert d["passed"] is True
    assert d["termination_reason"] == "pass"
    assert len(d["attempts"]) == 1
    assert d["attempts"][0]["check_result"]["passed"] is True
