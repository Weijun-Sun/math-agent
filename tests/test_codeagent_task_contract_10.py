from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
    ComputeAgentTool,
    ComputeWorkflow,
)


INVALID_TASKS = [
    ("NONE", "Compute an exact value.", "problem_is_placeholder"),
    ("A finite sequence.", "NONE", "task_is_placeholder"),
    ("A finite sequence.", "看看前20项有什么规律。", "task_requests_reasoning_instead_of_computation"),
    ("A finite sequence.", "Find a pattern in the first 20 terms.", "task_requests_reasoning_instead_of_computation"),
    ("A finite sequence.", "提出一个闭式公式猜想。", "task_requests_reasoning_instead_of_computation"),
    ("A finite graph.", "Choose an algorithm and solve it.", "task_requests_reasoning_instead_of_computation"),
    ("A proposition.", "Prove that this proposition holds.", "task_requests_reasoning_instead_of_computation"),
    ("A finite integer expression.", "compute", "task_has_no_executable_target"),
    ("A finite candidate set.", "验证", "task_has_no_executable_target"),
    ("A contest object.", "solve", "task_has_no_executable_target"),
]


@pytest.mark.parametrize(
    ("problem", "task", "expected_issue"),
    INVALID_TASKS,
)
def test_non_executable_contract_never_starts_codeagent(
    monkeypatch: Any,
    problem: str,
    task: str,
    expected_issue: str,
) -> None:
    runs: list[dict[str, Any]] = []

    def fail_run(self: ComputeWorkflow, **kwargs: Any) -> dict[str, Any]:
        del self
        runs.append(kwargs)
        raise AssertionError("CodeAgent must not run for a non-executable task")

    monkeypatch.setattr(ComputeWorkflow, "run", fail_run)
    tool = ComputeAgentTool(client=object(), config=SimpleNamespace())
    result = tool.execute(
        {
            "problem": problem,
            "task": task,
            "context": "NONE",
            "constraints": "Return exact output.",
        }
    )

    assert result["status"] == "error"
    assert result["rejection_reason"] == "compute_task_not_executable"
    assert result["remaining_obligations"] == [expected_issue]
    assert "no code was executed" in result["stderr"]
    assert runs == []
