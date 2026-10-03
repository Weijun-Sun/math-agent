from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import (
    ComputeSolver,
    _modeling_semantic_audit,
    _runtime_failure_diagnostics,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import CodeSandbox


MODEL = "<modeling_result>Use an exact finite computation.</modeling_result>"
PASS_RESPONSE = (
    "<verify_result><reason>Execution and task agree.</reason>"
    "<status>PASS</status></verify_result>"
)


class SequenceClient:
    def __init__(self, responses: list[str]) -> None:
        self.responses = list(responses)
        self.labels: list[str] = []
        self.messages: list[list[dict[str, Any]]] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.labels.append(str(kwargs.get("request_label") or ""))
        self.messages.append([dict(message) for message in kwargs["messages"]])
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
        "compute_verify_max_tokens": 768,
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
    return code("assert 2 + 3 == 5\nanswer = 2 + 3\nprint('answer =', answer)")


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


def test_assertion_signature_tracks_the_failing_statement() -> None:
    first = CodeSandbox(timeout_seconds=1).run(
        "def main():\n    assert 1 == 2\nmain()\n"
    )
    second = CodeSandbox(timeout_seconds=1).run(
        "def main():\n    assert 2 == 3\nmain()\n"
    )
    first_signature = _runtime_failure_diagnostics(first.to_dict())["failure_signature"]
    second_signature = _runtime_failure_diagnostics(second.to_dict())["failure_signature"]
    assert first_signature.endswith(":at:assert 1 == 2")
    assert second_signature.endswith(":at:assert 2 == 3")
    assert first_signature != second_signature


def test_repeated_assertion_escalates_to_witness_audit_in_same_session() -> None:
    client = SequenceClient([
        MODEL,
        code("values = [1, 2]\nassert len(values) == 1\nprint(len(values))"),
        code("values = [1, 2, 3]\nassert len(values) == 1\nprint(len(values))"),
        fixed_code(),
        PASS_RESPONSE,
    ])
    result = ComputeSolver(client=client, config=config()).solve(
        problem="Compute 2 + 3.", task="Return the exact value."
    )
    assert result["status"] == "validated"
    repair_events = [
        event for event in result["events"]
        if event["event_type"] == "compute_code_repair_started"
    ]
    assert [event["repeated_feedback"] for event in repair_events] == [False, True]
    # The same assistant retains both code versions and Sandbox replies.
    assert "stop editing it by guesswork" in next(
        message["content"] for message in reversed(client.messages[3])
        if message["role"] == "user"
    )


def test_different_wrong_smoke_assertions_escalate_as_one_verification_failure() -> None:
    client = SequenceClient([
        MODEL,
        code("assert 1 == 2\nprint(5)"),
        code("assert 2 == 3\nprint(5)"),
        fixed_code(),
        PASS_RESPONSE,
    ])
    result = ComputeSolver(client=client, config=config()).solve(
        problem="Compute 2 + 3.", task="Return the exact value."
    )
    assert result["status"] == "validated"
    assert result["code_repair_count"] == 2
    repair_request = next(message["content"] for message in reversed(client.messages[3])
                          if message["role"] == "user")
    assert "ASSERTION ESCALATION" in repair_request
    assert "assert 1 == 2" in repair_request
    assert "assert 2 == 3" in repair_request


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
        "compute_verify",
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


def test_modeling_audit_catches_difference_direction_before_coding() -> None:
    problem = (
        "For adjacent pairs, x_i - x_{i+1} is -1 or 19, with x in {0,...,19}."
    )
    wrong = "The horizontal transition is x -> x-1 mod 20."
    right = "The horizontal transition is x -> x+1 mod 20, including 19 -> 0."
    assert "opposite direction" in _modeling_semantic_audit(problem, wrong)
    assert _modeling_semantic_audit(problem, right) == ""


def test_modeling_audit_accepts_latex_equivalent_forward_transition() -> None:
    problem = r"For adjacent pairs, x_i-x_{i+1}\in\{-1,19\}, with 0<=x_i<=19."
    model = r"x_{i+1}\equiv x_i+1\pmod{20}; the wrap transition is 19\to0."

    assert _modeling_semantic_audit(problem, model) == ""


def test_modeling_audit_requires_direction_evidence_for_difference_edges() -> None:
    problem = "The directed condition is x_i-x_{i+1} in {-1,19}."
    assert "has not been audited" in _modeling_semantic_audit(problem, "A directed graph.")


def test_direction_audit_revises_model_in_same_session_before_coding() -> None:
    wrong_model = (
        "<modeling_result>The horizontal transition is x -> x-1 mod 20.</modeling_result>"
    )
    right_model = (
        "<modeling_result>The horizontal transition is x -> x+1 mod 20; "
        "ordinary 3 -> 4 and wrap-around 19 -> 0.</modeling_result>"
    )
    client = SequenceClient([wrong_model, right_model, fixed_code(), PASS_RESPONSE])
    result = ComputeSolver(
        client=client,
        config=config(compute_max_model_revisions=1),
    ).solve(
        problem="The edge condition is x_i-x_{i+1} in {-1,19}.",
        task="Compute 2 + 3 after preserving the edge direction.",
    )
    assert result["status"] == "validated"
    assert result["model_revision_count"] == 1
    assert client.labels == [
        "compute_modeling",
        "compute_model_revision",
        "compute_coding",
        "compute_verify",
    ]
