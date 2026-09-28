from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import (
    ComputeSolver,
    _runtime_failure_diagnostics,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import CodeSandbox


MODEL = "<modeling_result>Use an exact finite computation.</modeling_result>"
PASS_RESPONSE = (
    "<validation_result><status>PASS</status>"
    "<reason>validated result</reason></validation_result>"
)


class SequenceClient:
    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.labels: list[str] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.labels.append(str(kwargs.get("request_label") or ""))
        if not self.responses:
            raise AssertionError("unexpected model request")
        return {
            "choices": [
                {
                    "message": {"content": self.responses.pop(0)},
                    "finish_reason": "stop",
                }
            ],
            "usage": {},
        }


def config(**overrides: Any) -> SimpleNamespace:
    values = {
        "intern_model": "fake-model",
        "compute_agent_max_tokens": 2048,
        "compute_agent_temperature": 0.1,
        "compute_validator_max_tokens": 1024,
        "compute_validator_temperature": 0.1,
        "compute_timeout_seconds": 1.0,
        "compute_max_output_chars": 20000,
        "compute_max_model_revisions": 0,
        "compute_max_code_repairs": 3,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def code(source: str) -> str:
    return f"<python_code>\n{source.strip()}\n</python_code>"


def key_error_code(key: int) -> str:
    return code(
        f"mapping = {{({key}, {key + 1}): 1}}\n"
        f"path = [{key}]\n"
        "print(mapping[path[0]])"
    )


def fixed_code() -> str:
    return code("answer = 2 + 3\nprint('answer =', answer)")


def test_runtime_signature_ignores_changed_missing_key_values() -> None:
    first = CodeSandbox(timeout_seconds=1).run(
        "mapping = {(0, 1): 1}\npath = [0]\nprint(mapping[path[0]])"
    )
    second = CodeSandbox(timeout_seconds=1).run(
        "mapping = {(7, 8): 1}\npath = [7]\nprint(mapping[path[0]])"
    )

    first_diagnostics = _runtime_failure_diagnostics(first.to_dict())
    second_diagnostics = _runtime_failure_diagnostics(second.to_dict())
    assert first_diagnostics["error_type"] == "KeyError"
    assert second_diagnostics["error_type"] == "KeyError"
    assert first_diagnostics["failure_signature"] == second_diagnostics["failure_signature"]
    assert "Traceback" in first_diagnostics["traceback"]


def test_same_root_cause_keeps_debugging_but_is_marked_as_repeated() -> None:
    client = SequenceClient(
        [MODEL, key_error_code(0), key_error_code(7), fixed_code(), PASS_RESPONSE]
    )
    result = ComputeSolver(
        client=client,
        config=config(),
    ).solve(problem="Compute 2 + 3.", task="Return the exact value.")

    assert result["status"] == "validated"
    assert result["code_repair_count"] == 2
    assert client.labels == [
        "compute_modeling",
        "compute_coding",
        "compute_code_repair",
        "compute_code_repair",
        "compute_validator_agent",
    ]
    repair_events = [
        event
        for event in result["events"]
        if event["event_type"] == "compute_code_repair_started"
    ]
    assert len(repair_events) == 2
    assert repair_events[0]["repeated_feedback"] is False
    assert repair_events[1]["repeated_feedback"] is True
    assert repair_events[0]["failure_signature"] == repair_events[1]["failure_signature"]
    assert all(
        event.get("failure_signature")
        for event in result["events"]
        if event["event_type"] == "compute_sandbox_executed"
        and event.get("returncode") not in (0, None)
    )


def test_same_root_cause_stops_at_repair_budget_instead_of_looping() -> None:
    client = SequenceClient([MODEL, key_error_code(0), key_error_code(7)])
    result = ComputeSolver(
        client=client,
        config=config(compute_max_code_repairs=1),
    ).solve(problem="P", task="T")

    assert result["status"] == "unresolved"
    assert result["rejection_reason"] == "repeated_code_validation_feedback"
    assert result["code_repair_count"] == 1
    assert client.labels == [
        "compute_modeling",
        "compute_coding",
        "compute_code_repair",
    ]
