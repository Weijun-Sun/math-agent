"""Compute failures return actionable feedback without executing or retrying."""

from types import SimpleNamespace
from unittest.mock import patch
import queue

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import (
    PersistentComputeSolver,
    PendingRequestTimeout,
    SANDBOX_EXECUTION_TIMEOUT_MESSAGE,
    SECOND_CODE_ROUND_FAILURE_MESSAGE,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
    _normalize_workflow_result,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import _tool_context_content


def reply(content, finish):
    return {"choices": [{"message": {"content": content}, "finish_reason": finish}]}


def run_solver(responses, execution=None):
    config = SimpleNamespace(compute_max_total_requests=5, compute_max_code_repairs=3)
    solver = PersistentComputeSolver(client=object(), config=config)
    sandbox_result = execution or {
        "accepted": True, "returncode": 0, "stdout": "42\n", "stderr": "",
        "timed_out": False, "elapsed_seconds": 0.01,
    }
    with patch(
        "math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver._chat",
        side_effect=responses,
    ) as chat, patch(
        "math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver.CodeSandbox",
    ) as sandbox:
        sandbox.return_value.run.return_value.to_dict.return_value = sandbox_result
        result = solver.solve(problem="Defined finite model.", task="Compute its target.")
    return result, chat, sandbox


def assert_tool_feedback(result, expected):
    public = _normalize_workflow_result(result, max_output_chars=20000, fallback_elapsed=0)
    assert public["status"] == "error"
    assert result["result"] == ""
    assert public["result"].startswith("COMPUTE_ERROR:")
    assert public["tool_message"] == expected
    assert _tool_context_content(public) == expected


def test_second_round_length_never_runs_even_complete_looking_code():
    for finish in ("length", "token_limit"):
        result, chat, sandbox = run_solver([
            reply("Short draft.", "stop"),
            reply("<python_code>print(42)</python_code>", finish),
        ])
        assert chat.call_count == 2
        sandbox.assert_not_called()
        assert result["rejection_reason"] == "second_code_round_length"
        assert_tool_feedback(result, SECOND_CODE_ROUND_FAILURE_MESSAGE)


def test_second_round_timeout_returns_same_feedback_as_truncation_without_retry():
    for error in (TimeoutError("Request timed out"), queue.Empty(),
                  PendingRequestTimeout("Late reply discarded")):
        result, chat, sandbox = run_solver([
            reply("Short draft.", "stop"), error,
        ])
        assert chat.call_count == 2
        sandbox.assert_not_called()
        assert result["code_repair_count"] == 0
        assert result["rejection_reason"] == "code_generation_timeout"
        assert_tool_feedback(result, SECOND_CODE_ROUND_FAILURE_MESSAGE)


def test_first_round_length_keeps_followup_and_can_succeed():
    result, chat, sandbox = run_solver([
        reply("Short draft.", "length"),
        reply("<python_code>print(42)</python_code>", "stop"),
    ])
    assert chat.call_count == 2
    assert sandbox.return_value.run.call_count == 1
    assert result["execution_ok"]
    assert result["result"] == "42"


def test_sandbox_timeout_returns_feedback_without_automatic_repair():
    result, chat, sandbox = run_solver([
        reply("Short draft.", "length"),
        reply("<python_code>print(42)</python_code>", "stop"),
    ], execution={
        "accepted": True, "returncode": None, "stdout": "partial output\n",
        "stderr": "", "timed_out": True, "elapsed_seconds": 30,
    })
    assert chat.call_count == 2
    assert sandbox.return_value.run.call_count == 1
    assert result["code_repair_count"] == 0
    assert result["rejection_reason"] == "sandbox_execution_timeout"
    assert_tool_feedback(result, SANDBOX_EXECUTION_TIMEOUT_MESSAGE)
