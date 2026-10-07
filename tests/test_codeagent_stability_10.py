from __future__ import annotations

from copy import deepcopy
import json
from types import SimpleNamespace
from typing import Any

import pytest

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import (
    PersistentComputeSolver,
    SECOND_CODE_ROUND_LENGTH_MESSAGE,
)


def code(source: str) -> str:
    return f"<python_code>{source}</python_code>"


class ProviderUnavailable(RuntimeError):
    retryable = False


class ScriptedClient:
    def __init__(self, *replies: Any) -> None:
        self.replies = list(replies)
        self.calls: list[dict[str, Any]] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.calls.append(deepcopy(kwargs))
        reply = self.replies.pop(0)
        if isinstance(reply, BaseException):
            raise reply
        if isinstance(reply, tuple):
            content, finish_reason = reply
        else:
            content, finish_reason = reply, "stop"
        return {
            "choices": [{
                "message": {"content": content},
                "finish_reason": finish_reason,
            }],
            "usage": {},
        }


def config(timeout: float) -> SimpleNamespace:
    return SimpleNamespace(
        intern_model="intern-s2",
        compute_task_budget_seconds=5.0,
        compute_request_timeout_seconds=2.0,
        compute_recovery_request_timeout_seconds=1.0,
        compute_agent_max_tokens=4096,
        compute_max_total_requests=4,
        compute_max_same_failures=3,
        compute_session_max_chars=50000,
        compute_timeout_seconds=timeout,
        compute_max_output_chars=20000,
    )


STABILITY_CASES = [
    pytest.param(
        [code('print("RESULT = 5")')], 1.0, "", "executed", "RESULT = 5",
        id="first-run-success",
    ),
    pytest.param(
        [code("for i in range(2) print(i)"), code('print("RESULT = 2")')],
        1.0, "", "executed", "RESULT = 2", id="syntax-recovery",
    ),
    pytest.param(
        [code("print(1/0)"), code('print("RESULT = 7")')],
        1.0, "", "executed", "RESULT = 7", id="runtime-recovery",
    ),
    pytest.param(
        [code("answer = 11"), code('print("RESULT = 11")')],
        1.0, "", "executed", "RESULT = 11", id="empty-output-recovery",
    ),
    pytest.param(
        [code("import os\nprint(os.getcwd())"), code('print("RESULT = local")')],
        1.0, "", "executed", "RESULT = local", id="sandbox-rejection-recovery",
    ),
    pytest.param(
        [code("while True: pass"), code('print("RESULT = 13")')],
        0.05, "", "executed", "RESULT = 13", id="timeout-recovery",
    ),
    pytest.param(
        ["I will analyze the mathematics first.", code('print("RESULT = 17")')],
        1.0, "", "executed", "RESULT = 17", id="protocol-recovery",
    ),
    pytest.param(
        [("<python_code>print(", "length"), code('print("RESULT = 19")')],
        1.0, "", "unresolved", "", id="second-round-length-stops",
    ),
    pytest.param(
        [code('print("RESULT = 23")')], 1.0,
        json.dumps({"current_code": "print(1/0)"}),
        "executed", "RESULT = 23", id="seeded-code-recovery",
    ),
    pytest.param(
        [ProviderUnavailable("provider unavailable")], 1.0, "",
        "unresolved", "", id="provider-failure-contained",
    ),
]


@pytest.mark.parametrize(
    ("replies", "timeout", "known_context", "expected_status", "expected_result"),
    STABILITY_CASES,
)
def test_codeagent_stability_gate(
    replies: list[Any],
    timeout: float,
    known_context: str,
    expected_status: str,
    expected_result: str,
) -> None:
    seeded_code = bool(known_context and "current_code" in known_context)
    scripted_replies = list(replies)
    if not seeded_code:
        scripted_replies.insert(0, ("initial implementation draft", "length"))
    client = ScriptedClient(*scripted_replies)
    result = PersistentComputeSolver(client, config(timeout)).solve(
        problem="A complete standalone finite computation with explicit data.",
        task="Write and run Python that prints the requested exact result.",
        known_context=known_context,
        done_when="Print RESULT = <value>.",
    )

    assert result["status"] == expected_status
    assert result["result"] == expected_result
    assert result["traceability"]["same_agent_context"] is True
    assert not (result["status"] == "unresolved" and result["result"])
    if result["rejection_reason"] == "second_code_round_length":
        assert result["tool_message"] == SECOND_CODE_ROUND_LENGTH_MESSAGE
    assert all(call["thinking_mode"] is True for call in client.calls)
    expected_tokens = (
        [4096] * len(client.calls)
        if seeded_code
        else [256, *([4096] * (len(client.calls) - 1))]
    )
    assert [call["max_tokens"] for call in client.calls] == expected_tokens
    for previous, current in zip(client.calls, client.calls[1:]):
        old_messages = previous["messages"]
        assert current["messages"][:len(old_messages)] == old_messages

