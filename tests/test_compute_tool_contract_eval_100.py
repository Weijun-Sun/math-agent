"""Offline checks for the intentionally minimal CodeAgent request gate."""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
    COMPUTE_TOOL_FIELDS,
    ComputeAgentTool,
    ComputeWorkflow,
    _request_contract_issue,
)


def _fields(index: int) -> dict[str, str]:
    return {
        "problem": f"problem-{index}",
        "task": f"task-{index}",
        "output_spec": f"output-{index}",
        "constraints": f"constraints-{index}",
    }


def test_100_case_gate_accepts_every_nonempty_request() -> None:
    cases = [_fields(index) for index in range(100)]
    assert all(_request_contract_issue(case) == "" for case in cases)


@pytest.mark.parametrize("missing_field", COMPUTE_TOOL_FIELDS)
def test_each_empty_field_is_rejected_without_execution(
    monkeypatch: Any,
    missing_field: str,
) -> None:
    request = _fields(1)
    request[missing_field] = "   "

    def fail_run(self: ComputeWorkflow, **kwargs: Any) -> dict[str, Any]:
        del self, kwargs
        raise AssertionError("CodeAgent must not run when a required field is empty")

    monkeypatch.setattr(ComputeWorkflow, "run", fail_run)
    result = ComputeAgentTool(client=object(), config=SimpleNamespace()).execute(request)

    assert result["status"] == "error"
    assert result["rejection_reason"] == "missing_tool_parameters"
    assert result["missing_parameters"] == [missing_field]


def test_extra_fields_are_ignored(monkeypatch: Any) -> None:
    observed: list[dict[str, Any]] = []

    def fake_run(self: ComputeWorkflow, **kwargs: Any) -> dict[str, Any]:
        del self
        observed.append(kwargs)
        return {
            "status": "executed",
            "result": "42",
            "stdout": "42",
            "stderr": "",
            "returncode": 0,
            "execution_ok": True,
        }

    monkeypatch.setattr(ComputeWorkflow, "run", fake_run)
    request: dict[str, Any] = {**_fields(2), "reason": "ignored", "context": "ignored"}
    result = ComputeAgentTool(
        client=object(),
        config=SimpleNamespace(compute_max_output_chars=20000),
    ).execute(request)

    assert result["status"] == "success"
    assert result["result"] == "42"
    assert len(observed) == 1
