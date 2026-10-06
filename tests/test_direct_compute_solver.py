from __future__ import annotations

import json
import threading
import time
from types import SimpleNamespace
from typing import Any

import pytest

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
    ComputeWorkflow,
    _normalize_workflow_result,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import (
    PersistentComputeSolver,
    SYSTEM_PROMPT,
)


def action(kind: str, payload: Any) -> str:
    body = json.dumps(payload) if isinstance(payload, dict) else str(payload)
    return f"<{kind}>{body}</{kind}>"


def patch(old: str, new: str, reason: str = "repair execution failure") -> str:
    return action(
        "patch",
        {"reason": reason, "edits": [{"old": old, "new": new}]},
    )


class Client:
    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    def chat(self, **kwargs: Any) -> Any:
        self.calls.append(kwargs)
        if not self.replies:
            raise AssertionError("unexpected model request")
        reply = self.replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        return {
            "choices": [
                {
                    "message": {"content": reply},
                    "finish_reason": "stop",
                }
            ],
            "usage": {},
        }


def config(**changes: Any) -> SimpleNamespace:
    values = {
        "intern_model": "intern-s2",
        "compute_task_budget_seconds": 10,
        "compute_request_timeout_seconds": 2,
        "compute_recovery_request_timeout_seconds": 1,
        "compute_agent_max_tokens": 4096,
        "compute_max_total_requests": 4,
        "compute_max_same_failures": 2,
        "compute_session_max_chars": 50000,
        "compute_timeout_seconds": 1,
        "compute_max_output_chars": 20000,
    }
    values.update(changes)
    return SimpleNamespace(**values)


def solve(client: Client, **changes: Any) -> dict[str, Any]:
    return PersistentComputeSolver(client, config(**changes)).solve(
        problem="Compute the requested exact finite value.",
        task="Write and run Python that prints the exact result.",
        known_context="NONE",
        done_when="Print RESULT = <value>.",
    )


def test_success_uses_configured_tokens_and_returns_after_one_run() -> None:
    client = Client(action("python_code", 'print("RESULT = 5")'))
    result = solve(client, compute_agent_max_tokens=9000)

    assert result["status"] == "executed"
    assert result["result"] == "RESULT = 5"
    assert result["compute_request_count"] == len(client.calls) == 1
    assert len(result["attempts"]) == 1
    assert client.calls[0]["thinking_mode"] is True
    assert client.calls[0]["max_tokens"] == 9000
    assert client.calls[0]["request_label"] == "compute_direct"
    assert result["verification_performed"] is False


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ("from sympy import binomial\nprint(binomial(10, 3))", "120"),
        ("import numpy as np\nprint(int(np.array([1, 2, 3]).sum()))", "6"),
        ("from scipy.special import comb\nprint(int(comb(6, 2, exact=True)))", "15"),
        ("import pandas as pd\nprint(int(pd.Series([1, 2, 3]).sum()))", "6"),
        ("import networkx as nx\nprint(nx.shortest_path_length(nx.path_graph(5), 0, 4))", "4"),
    ],
)
def test_thinking_codeagent_can_use_advertised_libraries(
    source: str, expected: str,
) -> None:
    client = Client(action("python_code", source))
    result = solve(client, compute_timeout_seconds=30)

    assert result["status"] == "executed", result.get("rejection_reason")
    assert result["result"].strip() == expected
    assert len(client.calls) == 1
    call = client.calls[0]
    assert call["thinking_mode"] is True
    assert call["max_tokens"] == 4096
    system = call["messages"][0]["content"]
    assert system == SYSTEM_PROMPT
    assert "You are CodeAgent, a Python coding expert." in system
    assert "forbidden from doing anything except writing code" in system
    assert "Wrap the complete Python code in <python_code>" in system
    instruction = "直接写代码，禁止思考任何其他的事情"
    user_content = call["messages"][1]["content"]
    assert user_content.endswith(instruction)
    assert set(json.loads(user_content.removesuffix(instruction).strip())) == {
        "problem", "task", "output_spec", "constraints",
    }


@pytest.mark.parametrize(
    ("broken", "fixed"),
    [
        ("print(1/0)", 'print("RESULT = 1")'),
        ("for i in range(2) print(i)", 'print("RESULT = 2")'),
        ("import os\nprint(os.getcwd())", 'print("RESULT = local")'),
        ("answer = 5", 'print("RESULT = 5")'),
        ("while True: pass", 'print("RESULT = 7")'),
    ],
)
def test_execution_failure_is_patched_in_the_same_context(
    broken: str,
    fixed: str,
) -> None:
    client = Client(
        action("python_code", broken),
        action("python_code", fixed),
    )
    timeout = 0.2 if "while True" in broken else 1
    result = solve(client, compute_timeout_seconds=timeout)

    assert result["status"] == "executed"
    assert len(result["attempts"]) == 2
    assert result["code_repair_count"] == 1
    assert result["traceability"]["same_agent_context"] is True
    assert result["patch_history"][0]["kind"] == "complete_code_repair"
    first_messages = client.calls[0]["messages"]
    assert client.calls[1]["messages"][: len(first_messages)] == first_messages
    assert "sandbox_failure" in client.calls[1]["messages"][-1]["content"]


def test_protocol_failure_recovers_without_modeling_or_verifier_requests() -> None:
    client = Client("I will first derive a plan.", action("python_code", "print(8)"))
    result = solve(client)

    assert result["status"] == "executed"
    assert [call["request_label"] for call in client.calls] == [
        "compute_direct",
        "compute_direct",
    ]
    assert all(call["thinking_mode"] for call in client.calls)


def test_first_length_response_gets_direct_code_user_retry() -> None:
    class LengthClient(Client):
        def chat(self, **kwargs: Any) -> Any:
            self.calls.append(kwargs)
            first = len(self.calls) == 1
            return {
                "choices": [
                    {
                        "message": {
                            "content": action(
                                "python_code",
                                'print("RESULT = 13")'
                                if first
                                else 'print("RESULT = 17")',
                            )
                        },
                        "finish_reason": "length" if first else "stop",
                    }
                ],
                "usage": {},
            }

    client = LengthClient()
    result = solve(client, compute_max_same_failures=1)

    assert result["status"] == "executed"
    assert result["result"] == "RESULT = 17"
    assert result["compute_request_count"] == 2
    assert len(result["attempts"]) == 1
    assert client.calls[1]["messages"][-1] == {
        "role": "user",
        "content": "直接写代码禁止任何其他的思考，分析和运算",
    }
    assert any(
        event["event_type"] == "compute_first_length_retry"
        for event in result["events"]
    )


def test_repeated_bad_protocol_fails_closed_without_result() -> None:
    client = Client("analysis", "analysis again", "unused")
    result = solve(client)

    assert result["status"] == "unresolved"
    assert result["result"] == ""
    assert result["compute_request_count"] == 2
    assert "same_failure_loop" in result["rejection_reason"]


def test_provider_exception_is_reported_without_crashing_or_fabricating() -> None:
    class NonRetryableProviderError(RuntimeError):
        retryable = False

    client = Client(NonRetryableProviderError("provider unavailable"))
    result = solve(client)

    assert result["status"] == "unresolved"
    assert result["result"] == ""
    assert "provider unavailable" in result["rejection_reason"]
    assert not result["attempts"]


def test_expired_parent_budget_makes_no_request() -> None:
    client = Client(action("python_code", "print(5)"))
    result = PersistentComputeSolver(client, config()).solve(
        problem="x",
        task="y",
        remaining_seconds=0,
    )

    assert result["status"] == "unresolved"
    assert result["result"] == ""
    assert not client.calls


def test_late_provider_reply_cannot_escape_lifecycle_deadline() -> None:
    finished = threading.Event()

    class SlowClient:
        def chat(self, **_kwargs: Any) -> str:
            time.sleep(0.35)
            finished.set()
            return action("python_code", "print(5)")

    started = time.monotonic()
    result = PersistentComputeSolver(
        SlowClient(),
        config(compute_task_budget_seconds=0.2),
    ).solve(problem="x", task="y")

    assert time.monotonic() - started < 0.35
    assert result["status"] == "unresolved"
    assert result["result"] == ""
    assert finished.wait(0.6)


def test_workflow_uses_direct_solver_and_public_success_protocol() -> None:
    client = Client(action("python_code", 'print("RESULT = 42")'))
    raw = ComputeWorkflow(client, config()).run(problem="x", task="compute 42")
    public = _normalize_workflow_result(
        raw,
        max_output_chars=20000,
        fallback_elapsed=0,
    )

    assert raw["status"] == "executed"
    assert public["status"] == "success"
    assert public["result"] == "RESULT = 42"
    assert len(client.calls) == 1


def test_public_protocol_rejects_unbacked_executed_status() -> None:
    public = _normalize_workflow_result(
        {
            "status": "executed",
            "result": "42",
            "stdout": "42",
            "returncode": 0,
        },
        max_output_chars=20000,
        fallback_elapsed=0,
    )

    assert public["status"] == "error"
    assert public["result"].startswith("COMPUTE_ERROR:")
