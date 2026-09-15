from __future__ import annotations

from types import SimpleNamespace
from typing import Any

from math_agent.agent_algorithms.agents.thinking.compute_agent import ComputeAgentTool
from math_agent.agent_algorithms.agents.thinking.reason_agent import (
    ReasonerAgent,
    _normalize_tool_arguments,
)
from math_agent.agent_algorithms.state import reset_runtime_event_sink, set_runtime_event_sink


class _ToolClient:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []
        self.responses = [
            {
                "choices": [
                    {
                        "message": {
                            "content": "",
                            "tool_calls": [
                                {
                                    "id": "call_1",
                                    "type": "function",
                                    "function": {
                                        "name": "compute_agent",
                                        "arguments": (
                                            '{"problem":"Compute 2 + 3.",'
                                            '"task":"Calculate 2 + 3 exactly.",'
                                            '"context":"The result is needed for the current arithmetic step.",'
                                            '"constraints":"Print the exact integer result."}'
                                        ),
                                    },
                                }
                            ],
                        },
                        "finish_reason": "tool_calls",
                    }
                ],
                "usage": {},
            },
            {
                "choices": [
                    {
                        "message": {
                            "content": "由工具得到 5；现在继续检查该结果与题目模型的关系。",
                        },
                        "finish_reason": "stop",
                    }
                ],
                "usage": {},
            },
        ]

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.requests.append(kwargs)
        return self.responses.pop(0)


class _TextClient:
    def __init__(self) -> None:
        self.requests: list[dict[str, Any]] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.requests.append(kwargs)
        return {
            "choices": [
                {
                    "message": {"content": "先完成题意理解和数学建模。"},
                    "finish_reason": "stop",
                }
            ],
            "usage": {},
        }


def _config() -> SimpleNamespace:
    return SimpleNamespace(
        reasoner_temperature=0.2,
        reasoner_first_round_max_tokens=2048,
        reasoner_max_tokens=1024,
        reasoner_thinking_mode=False,
        compute_timeout_seconds=2.0,
        compute_max_output_chars=20000,
        max_compute_agent_calls_per_turn=3,
    )


def test_tool_argument_normalization_recovers_common_malformed_payloads() -> None:
    payloads = [
        '```json\n{"problem":"P","task":"T"}\n```',
        "{'problem':'P','task':'T'}",
        '{"problem":"P","task":"T",',
        "<problem>P</problem><task>T</task><constraints>K</constraints>",
    ]
    for raw in payloads:
        values, _parse_ok, canonical = _normalize_tool_arguments(
            raw,
            fallback_problem="fallback",
        )
        assert values["problem"] == "P"
        assert values["task"] == "T"
        assert values["context"] == ""
        assert values["constraints"] in {"", "K"}
        assert __import__("json").loads(canonical) == values


def test_reasoner_passes_structured_compute_request_without_state_injection(monkeypatch: Any) -> None:
    requests: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        requests.append(request)
        return {
            "status": "success",
            "stdout": "5\n",
            "stderr": "",
            "execution_time": 0.001,
            "returncode": 0,
            "rejection_reason": "",
        }

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    client = _ToolClient()
    response, output, metadata = ReasonerAgent(client, _config()).reason(
        "Compute 2 + 3.",
        {
            "reasoning_messages": [
                {"role": "system", "content": "Solve the problem."},
                {
                    "role": "user",
                    "content": "The model is established. Compute the remaining value.",
                },
            ]
        },
    )

    assert response.finish_reason == "stop"
    assert output.startswith("由工具得到 5")
    assert metadata["tool_call_count"] == 1
    assert metadata["tool_trace"][0]["result"]["status"] == "success"
    assert metadata["tool_trace"][0]["result"]["stdout"] == "5\n"
    assert requests == [
        {
            "problem": "Compute 2 + 3.",
            "task": "Calculate 2 + 3 exactly.",
            "context": "The result is needed for the current arithmetic step.",
            "constraints": "Print the exact integer result.",
        }
    ]
    assert metadata["tool_trace"][0]["arguments"] == requests[0]
    messages = metadata["reasoning_messages"]
    assert [message["role"] for message in messages] == [
        "system", "user", "assistant", "tool", "assistant"
    ]
    assert sum(message["role"] == "user" for message in messages) == 1
    assert messages[2]["tool_calls"][0]["id"] == "call_1"
    assert messages[3]["tool_call_id"] == "call_1"
    assert set(messages[3]) == {"role", "content", "tool_call_id"}
    assert messages[3]["content"] == "5"
    assert client.requests[0]["tools"][0]["function"]["name"] == "compute_agent"
    assert client.requests[0]["tool_choice"] == "auto"
    assert client.requests[1]["messages"][-1]["role"] == "tool"


def test_reasoner_emits_complete_native_tool_round_trip(monkeypatch: Any) -> None:
    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self, request
        return {
            "status": "success",
            "stdout": "5\n",
            "stderr": "",
            "execution_time": 0.001,
            "returncode": 0,
            "rejection_reason": "",
        }

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    observed: list[tuple[str, dict[str, Any]]] = []
    token = set_runtime_event_sink(
        lambda event_type, **content: observed.append((event_type, content))
    )
    try:
        ReasonerAgent(_ToolClient(), _config()).reason(
            "Compute 2 + 3.",
            {
            "reasoning_messages": [
                {"role": "system", "content": "Solve the problem."},
                {
                    "role": "user",
                    "content": "The model is established. Compute the remaining value.",
                },
                ]
            },
        )
    finally:
        reset_runtime_event_sink(token)

    event_types = [event_type for event_type, _ in observed]
    assert event_types == [
        "reasoner_interaction_started",
        "reasoner_interaction_completed",
        "reasoner_tool_call_requested",
        "reasoner_tool_execution_started",
        "reasoner_tool_execution_completed",
        "reasoner_tool_result_attached",
        "reasoner_interaction_started",
        "reasoner_interaction_completed",
    ]
    requested = observed[2][1]
    assert requested["tool_name"] == "compute_agent"
    assert requested["arguments"]["task"] == "Calculate 2 + 3 exactly."
    assert requested["arguments_parse_ok"] is True
    assert '"task":"Calculate 2 + 3 exactly."' in requested["raw_arguments"]
    completed = observed[4][1]
    assert completed["status"] == "success"
    assert completed["result"]["stdout"] == "5\n"
    assert observed[6][1]["request_kind"] == "tool_followup"


def test_reasoner_rewrites_malformed_tool_arguments_before_followup(monkeypatch: Any) -> None:
    class MalformedToolClient(_ToolClient):
        def __init__(self) -> None:
            super().__init__()
            self.responses[0]["choices"][0]["message"]["tool_calls"][0]["function"][
                "arguments"
            ] = '{"problem":"P","task":"T",'

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        assert request["problem"] == "P"
        assert request["task"] == "T"
        return {"status": "success", "stdout": "ok", "stderr": "", "returncode": 0}

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    client = MalformedToolClient()
    ReasonerAgent(client, _config()).reason(
        "P",
        {
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": "Compute."},
            ]
        },
    )

    echoed_call = client.requests[1]["messages"][2]["tool_calls"][0]
    canonical = echoed_call["function"]["arguments"]
    assert __import__("json").loads(canonical) == {
        "problem": "P",
        "task": "T",
        "context": "",
        "constraints": "",
    }


def test_reasoner_emits_tool_execution_failure(monkeypatch: Any) -> None:
    def fail_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self, request
        raise RuntimeError("compute exploded")

    monkeypatch.setattr(ComputeAgentTool, "execute", fail_execute)
    observed: list[tuple[str, dict[str, Any]]] = []
    token = set_runtime_event_sink(
        lambda event_type, **content: observed.append((event_type, content))
    )
    try:
        response, output, metadata = ReasonerAgent(_ToolClient(), _config()).reason(
            "Compute 2 + 3.",
            {
                "reasoning_messages": [
                    {"role": "system", "content": "Solve the problem."},
                    {"role": "assistant", "content": "The model is established."},
                    {"role": "user", "content": "Compute the remaining value."},
                ]
            },
        )
    finally:
        reset_runtime_event_sink(token)

    assert response.finish_reason == "stop"
    assert output
    assert metadata["tool_trace"][0]["result"]["status"] == "error"
    assert metadata["tool_trace"][0]["result"]["rejection_reason"] == (
        "compute_tool_execution_exception:RuntimeError"
    )
    failure = next(
        content
        for event_type, content in observed
        if event_type == "reasoner_tool_execution_failed"
    )
    assert failure["tool_name"] == "compute_agent"
    assert failure["error_type"] == "RuntimeError"
    assert failure["error"] == "compute exploded"


def test_initial_reasoner_does_not_send_compute_tool() -> None:
    client = _TextClient()
    _response, _output, metadata = ReasonerAgent(client, _config()).reason(
        "Explore this problem.",
        {"reasoning_messages": []},
    )

    assert metadata["initial_reasoning_round"] is True
    assert metadata["tools_enabled"] is False
    assert metadata["tool_call_count"] == 0
    assert "tools" not in client.requests[0]
    assert "tool_choice" not in client.requests[0]
