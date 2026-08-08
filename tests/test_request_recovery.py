from __future__ import annotations

from llm_client import classify_error
from math_agent.math_tools.discrete_mathematics.discrete_tools import graph_spanning_tree_count


def test_rate_limit_is_not_a_math_error() -> None:
    assert classify_error(RuntimeError("provider error -20048 request too frequent")) == "rate_limit"


def test_invalid_provider_tool_arguments_are_protocol_errors() -> None:
    error = RuntimeError(
        "Error code: 400 code=-20133 messages.tool_calls.function.arguments must be strict JSON"
    )

    assert classify_error(error) == "protocol_error"


def test_matrix_tree_tool_returns_checked_exact_result() -> None:
    report = graph_spanning_tree_count(
        6,
        removed_edges=[[1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 1]],
    )
    assert report["spanning_tree_count"] == 75
    assert all(report["checks"].values())
