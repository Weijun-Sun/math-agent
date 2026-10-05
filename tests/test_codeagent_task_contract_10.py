from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
    ComputeAgentTool,
    ComputeWorkflow,
)


NONEMPTY_TASKS = [
    ("NONE", "Compute an exact value."),
    ("A finite sequence.", "NONE"),
    ("A finite sequence.", "看看前20项有什么规律。"),
    ("A finite sequence.", "Find a pattern in the first 20 terms."),
    ("A finite sequence.", "提出一个闭式公式猜想。"),
    ("A finite graph.", "Choose an algorithm and solve it."),
    ("A proposition.", "Prove that this proposition holds."),
    ("A finite integer expression.", "compute"),
    ("A finite candidate set.", "验证"),
    ("A contest object.", "solve"),
]


@pytest.mark.parametrize(("problem", "task"), NONEMPTY_TASKS)
def test_nonempty_fields_are_not_semantically_rejected(
    monkeypatch: Any,
    problem: str,
    task: str,
) -> None:
    runs: list[dict[str, Any]] = []

    def fake_run(self: ComputeWorkflow, **kwargs: Any) -> dict[str, Any]:
        del self
        runs.append(kwargs)
        return {
            "status": "executed",
            "result": "ok",
            "stdout": "ok",
            "stderr": "",
            "returncode": 0,
            "execution_ok": True,
        }

    monkeypatch.setattr(ComputeWorkflow, "run", fake_run)
    result = ComputeAgentTool(
        client=object(),
        config=SimpleNamespace(compute_max_output_chars=20000),
    ).execute(
        {
            "problem": problem,
            "task": task,
            "output_spec": "Return the result.",
            "constraints": "Use the supplied request.",
        }
    )

    assert result["status"] == "success"
    assert len(runs) == 1
