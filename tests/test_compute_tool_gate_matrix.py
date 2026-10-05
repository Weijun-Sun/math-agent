from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
    COMPUTE_AGENT_TOOL,
    COMPUTE_TOOL_FIELDS,
    ComputeAgentTool,
    ComputeWorkflow,
    _request_contract_issue,
)


def _request(**overrides: str) -> dict[str, str]:
    request = {
        "problem": "A supplied object.",
        "task": "Compute the requested result.",
        "output_spec": "Return the result.",
        "constraints": "Use the supplied constraints.",
    }
    request.update(overrides)
    return request


@pytest.mark.parametrize(
    "task",
    [
        "Explore this sequence.",
        "Prove the statement.",
        "Verify the conjecture.",
        "Find a pattern.",
        "Run an exact enumeration and a simulation.",
        "compute",
        "NONE",
    ],
)
def test_gate_does_not_classify_nonempty_task_meaning(task: str) -> None:
    assert _request_contract_issue(_request(task=task)) == ""


@pytest.mark.parametrize("field", COMPUTE_TOOL_FIELDS)
@pytest.mark.parametrize("empty_value", ["", " ", "\n\t"])
def test_gate_rejects_only_empty_required_fields(field: str, empty_value: str) -> None:
    request = _request(**{field: empty_value})
    assert _request_contract_issue(request) == f"{field}_is_empty"


def test_nonempty_request_reaches_compute_workflow(monkeypatch: Any) -> None:
    calls: list[dict[str, Any]] = []

    def fake_run(self: ComputeWorkflow, **kwargs: Any) -> dict[str, Any]:
        del self
        calls.append(kwargs)
        return {
            "status": "executed",
            "result": "done",
            "stdout": "done",
            "stderr": "",
            "returncode": 0,
            "execution_ok": True,
        }

    monkeypatch.setattr(ComputeWorkflow, "run", fake_run)
    result = ComputeAgentTool(
        client=object(),
        config=SimpleNamespace(compute_max_output_chars=20000),
    ).execute({**_request(task="Explore and prove."), "unused": "ignored"})

    assert result["status"] == "success"
    assert len(calls) == 1


def test_public_schema_has_only_nonempty_field_requirements() -> None:
    schema = COMPUTE_AGENT_TOOL["function"]["parameters"]
    assert tuple(schema["required"]) == COMPUTE_TOOL_FIELDS
    assert set(schema["properties"]) == set(COMPUTE_TOOL_FIELDS)
    assert "additionalProperties" not in schema
    for field in COMPUTE_TOOL_FIELDS:
        assert schema["properties"][field]["minLength"] == 1
        assert "maxLength" not in schema["properties"][field]
