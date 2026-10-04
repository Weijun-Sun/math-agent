from __future__ import annotations

from math_agent.agent_algorithms.agents.thinking.reason_agent import (
    _tool_context_content,
)
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    _merge_tool_trace,
)
from math_agent.agent_algorithms.state import initial_solve_state


def test_failed_tool_message_preserves_the_standalone_request() -> None:
    content = _tool_context_content(
        {
            "status": "error",
            "result": "COMPUTE_ERROR: sandbox_timeout",
            "rejection_reason": "sandbox_timeout",
            "stderr": "execution exceeded the local limit",
            "remaining_obligations": ["compute the exact count"],
        },
        arguments={
            "problem": "A graph with vertices 0, 1, 2.",
            "task": "Enumerate all directed paths from 0 to 2 exactly.",
            "context": "This count is the unresolved numerical subproblem.",
            "constraints": "Do not sample; return an exact integer.",
        },
    )

    assert "COMPUTE_ERROR: sandbox_timeout" in content
    assert "task: Enumerate all directed paths from 0 to 2 exactly." in content
    assert "REMAINING_OBLIGATIONS: compute the exact count" in content
    assert "DIAGNOSTIC: execution exceeded the local limit" in content


def test_tool_integrity_is_cumulative_and_keeps_failed_obligation() -> None:
    state = initial_solve_state({})
    merged = _merge_tool_trace(
        state,
        [
            {
                "call_id": "call-1",
                "arguments": {"task": "count"},
                "result": {
                    "status": "error",
                    "rejection_reason": "sandbox_timeout",
                    "remaining_obligations": ["count exactly"],
                },
            }
        ],
    )

    assert merged["tool_trace"][0]["call_id"] == "call-1"
    assert merged["compute_call_error_count"] == 1
    assert merged["compute_unresolved_obligations"] == ["count exactly"]
    assert merged["compute_call_stability"] == 0.0
