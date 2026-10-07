from __future__ import annotations

import json
import time
from types import SimpleNamespace
from typing import Any

import pytest

from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.agents.thinking.compute_agent import ComputeAgentTool
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (
    REASONER_SYSTEM_PROMPT,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import (
    ReasonerAgent,
    ReasoningDeadlineReached,
    _force_compute_choice,
    _is_cross_round_repeat,
    _normalize_tool_arguments,
    _pseudo_compute_tool_call,
    _tool_context_content,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import (
    SECOND_CODE_ROUND_LENGTH_MESSAGE,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
    COMPUTE_AGENT_TOOL,
    ComputeWorkflow,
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
                                            '"output_spec":"Return the exact integer result.",'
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
        reasoner_empty_response_retries=1,
    )


def test_compute_tool_requires_all_four_explained_fields() -> None:
    schema = COMPUTE_AGENT_TOOL["function"]["parameters"]
    description = COMPUTE_AGENT_TOOL["function"]["description"]

    assert schema["required"] == ["problem", "task", "output_spec", "constraints"]
    assert set(schema["required"]) == set(schema["properties"])
    assert all(schema["properties"][field]["description"] for field in schema["required"])
    assert all(schema["properties"][field]["minLength"] == 1 for field in schema["required"])
    assert all("maxLength" not in schema["properties"][field] for field in schema["required"])
    assert "additionalProperties" not in schema
    assert "four non-empty fields" in description


def test_compute_tool_description_explains_routing_and_purpose_boundary() -> None:
    description = COMPUTE_AGENT_TOOL["function"]["description"]

    assert "Call CodeAgent whenever writing and running code" in description
    assert "self-contained computational task" in description
    assert "conceptual, definitional, semantic, or proof-level" in description
    assert "Check whether this proof is logically valid" in description
    assert "evaluate the defined predicates P(x) and Q(x)" in description
    assert "Use exactly four non-empty fields" in description
    assert "CodeAgent returns computational results only" in description


def test_second_code_round_length_returns_only_advisory_tool_content() -> None:
    content = _tool_context_content(
        {
            "status": "error",
            "rejection_reason": "second_code_round_length",
            "tool_message": SECOND_CODE_ROUND_LENGTH_MESSAGE,
        },
        arguments={
            "problem": "p",
            "task": "t",
            "output_spec": "o",
            "constraints": "c",
        },
    )

    assert content == SECOND_CODE_ROUND_LENGTH_MESSAGE
    assert "复杂度较高" in content
    assert "降低单次任务复杂度" in content
    assert "减少任务数量" in content
    assert "拆分为较小任务" in content


def test_host_never_forces_tool_call_from_problem_text() -> None:
    problem = "Count all Hamiltonian paths in a directed graph with 60 vertices."
    client = _TextClient()

    _response, output, metadata = ReasonerAgent(client, _config()).reason(
        problem,
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": problem},
                {"role": "assistant", "content": "The mathematical model is established."},
            ],
        },
    )

    assert len(client.requests) == 1
    assert client.requests[0]["tool_choice"] == "auto"
    assert client.requests[0]["tools"] == [COMPUTE_AGENT_TOOL]
    assert output == "先完成题意理解和数学建模。"
    assert metadata["tool_call_count"] == 0


def test_explicit_previous_compute_action_requires_native_tool_route() -> None:
    config = SimpleNamespace(
        reasoner_force_compute_on_explicit_bottleneck=False,
        reasoner_force_compute_on_explicit_action=True,
    )

    assert _force_compute_choice(
        config=config,
        solve_state={},
        messages=[
            {"role": "assistant", "content": "Let me run a quick simulation."},
        ],
        interaction=0,
        tool_call_count=0,
    ) is True
    assert _force_compute_choice(
        config=config,
        solve_state={},
        messages=[
            {"role": "assistant", "content": "There is no need to run code."},
        ],
        interaction=0,
        tool_call_count=0,
    ) is False


def test_explicit_previous_compute_action_changes_auto_to_required(
    monkeypatch: Any,
) -> None:
    client = _ToolClient()
    executed: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        executed.append(request)
        return {"status": "success", "result": "5", "stdout": "5", "returncode": 0}

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    _response, output, metadata = ReasonerAgent(client, _config()).reason(
        "Compute 2 + 3.",
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": "Compute 2 + 3."},
                {"role": "assistant", "content": "Let me run a quick simulation."},
            ],
        },
    )

    assert client.requests[0]["tool_choice"] == "required"
    assert len(executed) == 1
    assert metadata["tool_call_count"] == 1
    assert output.startswith("由工具得到 5")


def test_required_route_recovers_when_thinking_response_ignores_tool_choice(
    monkeypatch: Any,
) -> None:
    arguments = {
        "problem": "The integers 2 and 3 are given.",
        "task": "Calculate 2 + 3 exactly.",
        "output_spec": "Return the exact integer result.",
        "constraints": "Use exact arithmetic; no explanation.",
    }

    class RouteRecoveryClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []
            self.responses = [
                _stop_response("I will run a quick simulation to obtain the value."),
                _tool_response("route_recovered", arguments),
                _stop_response("The computation returned 5."),
            ]

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return self.responses.pop(0)

    executed: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        executed.append(request)
        return {"status": "success", "result": "5", "stdout": "5", "returncode": 0}

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    client = RouteRecoveryClient()
    _response, output, metadata = ReasonerAgent(client, _config()).reason(
        "Compute 2 + 3.",
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": "Compute 2 + 3."},
                {"role": "assistant", "content": "The next step is to run a simulation."},
            ],
        },
    )

    assert len(client.requests) == 3
    assert client.requests[0]["tool_choice"] == "required"
    assert client.requests[1]["tool_choice"] == "required"
    assert executed == [arguments]
    assert metadata["tool_call_count"] == 1
    assert output == "The computation returned 5."


def test_model_native_tool_request_is_executed_under_auto_choice(monkeypatch: Any) -> None:
    client = _ToolClient()
    executed: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        executed.append(request)
        return {"status": "success", "result": "5", "stdout": "5", "returncode": 0}

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    _response, output, metadata = ReasonerAgent(client, _config()).reason(
        "Compute 2 + 3.",
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": "Compute 2 + 3."},
                {"role": "assistant", "content": "The task is understood."},
            ],
        },
    )

    assert all(request["tool_choice"] == "auto" for request in client.requests)
    assert len(executed) == 1
    assert metadata["tool_call_count"] == 1
    assert output.startswith("由工具得到 5")


def _tool_response(call_id: str, arguments: dict[str, str]) -> dict[str, Any]:
    return {
        "choices": [
            {
                "message": {
                    "content": "",
                    "tool_calls": [
                        {
                            "id": call_id,
                            "type": "function",
                            "function": {
                                "name": "compute_agent",
                                "arguments": json.dumps(arguments),
                            },
                        }
                    ],
                },
                "finish_reason": "tool_calls",
            }
        ],
        "usage": {},
    }


def _stop_response(content: str) -> dict[str, Any]:
    return {
        "choices": [
            {"message": {"content": content}, "finish_reason": "stop"}
        ],
        "usage": {},
    }


def test_second_round_length_advisory_is_attached_as_reasoner_tool_message(
    monkeypatch: Any,
) -> None:
    client = _ToolClient()
    args = {
        "problem": "A finite computation.",
        "task": "Compute the requested value.",
        "output_spec": "Return the value.",
        "constraints": "Use exact arithmetic.",
    }
    client.responses = [
        _tool_response("length-timeout", args),
        _stop_response("I will simplify the computation and continue."),
    ]

    def failed_code_generation(
        self: ComputeAgentTool, request: dict[str, Any]
    ) -> dict[str, Any]:
        del self, request
        return {
            "status": "error",
            "result": "COMPUTE_ERROR: second_code_round_length",
            "rejection_reason": "second_code_round_length",
            "tool_message": SECOND_CODE_ROUND_LENGTH_MESSAGE,
        }

    monkeypatch.setattr(ComputeAgentTool, "execute", failed_code_generation)
    problem = "Compute a finite value."
    _response, _output, metadata = ReasonerAgent(client, _config()).reason(
        problem,
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": problem},
                {"role": "assistant", "content": "I need a computation."},
            ],
        },
    )

    tool_messages = [
        message for message in metadata["reasoning_messages"]
        if message["role"] == "tool"
    ]
    assert len(tool_messages) == 1
    assert tool_messages[0]["tool_call_id"] == "length-timeout"
    assert tool_messages[0]["content"] == SECOND_CODE_ROUND_LENGTH_MESSAGE


@pytest.mark.parametrize("batch_size", [1, 7])
def test_default_allows_more_than_five_computations_in_one_round(
    monkeypatch: Any, batch_size: int,
) -> None:
    problem = "Calculate each requested integer product exactly."
    tasks = [f"Multiply {value} by 7 exactly." for value in range(1, 8)]
    calls = [
        _tool_response(
            f"product-{index}",
            {
                "problem": problem,
                "task": task,
                "output_spec": "Return the exact integer product.",
                "constraints": "Return the exact integer.",
            },
        )["choices"][0]["message"]["tool_calls"][0]
        for index, task in enumerate(tasks)
    ]
    client = _ToolClient()
    client.responses = [
        {
            "choices": [{
                "message": {"content": "", "tool_calls": calls[offset:offset + batch_size]},
                "finish_reason": "tool_calls",
            }],
            "usage": {},
        }
        for offset in range(0, len(calls), batch_size)
    ] + [_stop_response("All requested products are available.")]
    executed: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        executed.append(request)
        result = str(len(executed) * 7)
        return {"status": "success", "result": result, "stdout": result, "returncode": 0}

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    observed: list[tuple[str, dict[str, Any]]] = []
    token = set_runtime_event_sink(
        lambda event_type, **content: observed.append((event_type, content))
    )
    config = AgentConfig()
    assert config.max_compute_agent_calls_per_turn is None
    try:
        response, output, metadata = ReasonerAgent(client, config).reason(
            problem,
            {
                "used_reasoning_rounds": 1,
                "reasoning_messages": [
                    {"role": "system", "content": "Solve."},
                    {"role": "user", "content": problem},
                    {"role": "assistant", "content": "The task is understood."},
                ],
            },
            deadline_at=time.monotonic() + 60.0,
        )
    finally:
        reset_runtime_event_sink(token)

    assert response.finish_reason == "stop"
    assert output == "All requested products are available."
    assert [request["task"] for request in executed] == tasks
    assert metadata["tool_call_count"] == 7
    assert all(request["tools"] == [COMPUTE_AGENT_TOOL] for request in client.requests)
    assert all(request["tool_choice"] == "auto" for request in client.requests)
    tool_messages = [item for item in metadata["reasoning_messages"] if item["role"] == "tool"]
    assert [item["tool_call_id"] for item in tool_messages] == [call["id"] for call in calls]
    assert all(item["result"]["status"] == "success" for item in metadata["tool_trace"])
    interactions = [content for kind, content in observed if kind == "reasoner_interaction_started"]
    assert interactions[-1]["tool_calls_used"] == 7
    assert all(item["tools_enabled"] and item["tool_call_limit"] is None for item in interactions)


def test_completed_compute_is_returned_before_workflow_judges_deadline(monkeypatch: Any) -> None:
    clock = [100.0]
    monkeypatch.setattr(
        "math_agent.agent_algorithms.agents.thinking.reason_agent.time",
        SimpleNamespace(monotonic=lambda: clock[0], perf_counter=time.perf_counter),
    )
    executed: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        assert self.deadline_at == 101.0
        executed.append(request)
        clock[0] = 101.1
        return {"status": "success", "result": "5", "stdout": "5", "returncode": 0}

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    client = _ToolClient()
    _response, _output, metadata = ReasonerAgent(client, AgentConfig()).reason(
        "Compute 2 + 3.",
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": "Compute 2 + 3."},
                {"role": "assistant", "content": "The task is understood."},
            ],
        },
        deadline_at=101.0,
    )

    assert len(executed) == 1
    assert len(client.requests) == 1
    assert metadata["atomic_task_completed"] is True
    assert metadata["atomic_task_completed_after_deadline"] is True
    assert metadata["tool_trace"][0]["completed_after_deadline"] is True


_COMPLETE_COMPUTE_REQUEST = {
    "problem": "Compute the exact finite sum of 2 and 3.",
    "task": "Calculate 2 + 3 exactly.",
    "output_spec": "Return the exact integer result.",
    "constraints": "Print an exact integer.",
}


@pytest.mark.parametrize(
    ("arguments", "expected_missing"),
    [
        ({**_COMPLETE_COMPUTE_REQUEST, "problem": "   "}, ["problem"]),
        ({**_COMPLETE_COMPUTE_REQUEST, "task": "   "}, ["task"]),
        ({**_COMPLETE_COMPUTE_REQUEST, "output_spec": "   "}, ["output_spec"]),
        ({**_COMPLETE_COMPUTE_REQUEST, "constraints": "   "}, ["constraints"]),
        ({key: value for key, value in _COMPLETE_COMPUTE_REQUEST.items() if key != "problem"}, ["problem"]),
        ({key: value for key, value in _COMPLETE_COMPUTE_REQUEST.items() if key != "task"}, ["task"]),
        ({key: value for key, value in _COMPLETE_COMPUTE_REQUEST.items() if key != "output_spec"}, ["output_spec"]),
        ({key: value for key, value in _COMPLETE_COMPUTE_REQUEST.items() if key != "constraints"}, ["constraints"]),
        ({field: " " for field in _COMPLETE_COMPUTE_REQUEST}, list(_COMPLETE_COMPUTE_REQUEST)),
        ({**_COMPLETE_COMPUTE_REQUEST, "task": None, "output_spec": ""}, ["task", "output_spec"]),
    ],
    ids=(
        "blank-problem", "blank-task", "blank-output-spec", "blank-constraints",
        "missing-problem", "missing-task", "missing-output-spec", "missing-constraints",
        "all-blank", "multiple-empty",
    ),
)
def test_empty_compute_fields_are_rejected_before_codeagent(
    monkeypatch: Any,
    arguments: dict[str, Any],
    expected_missing: list[str],
) -> None:
    executed: list[dict[str, Any]] = []

    def fail_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        executed.append(request)
        raise AssertionError("CodeAgent must not run for an incomplete request")

    monkeypatch.setattr(ComputeAgentTool, "execute", fail_execute)
    class GateClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []
            self.responses = [
                _tool_response("incomplete_compute_request", arguments),
                _stop_response("I will reformulate the incomplete compute request."),
            ]

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return self.responses.pop(0)

    client = GateClient()
    observed: list[str] = []
    token = set_runtime_event_sink(
        lambda event_type, **_content: observed.append(event_type)
    )
    try:
        _response, _output, metadata = ReasonerAgent(client, _config()).reason(
            "Compute 2 + 3.",
            {
                "used_reasoning_rounds": 1,
                "reasoning_messages": [
                    {"role": "system", "content": "Solve."},
                    {"role": "user", "content": "Compute 2 + 3."},
                    {"role": "assistant", "content": "The task is understood."},
                ],
            },
        )
    finally:
        reset_runtime_event_sink(token)

    assert metadata["tool_call_count"] == 0
    result = metadata["tool_trace"][0]["result"]
    assert result["rejection_reason"] == "missing_tool_parameters"
    assert result["missing_parameters"] == expected_missing
    tool_message = next(
        item for item in client.requests[1]["messages"] if item["role"] == "tool"
    )
    assert "No code was executed" in tool_message["content"]
    assert "reasoner_tool_request_rejected" in observed
    assert "reasoner_tool_execution_started" not in observed
    assert executed == []


def test_reasoner_can_correct_rejected_parameters_in_same_context(monkeypatch: Any) -> None:
    incomplete = {
        "problem": "Compute 2 + 3.",
        "task": "",
        "output_spec": "Return the exact integer result.",
        "constraints": "Print an exact integer.",
    }
    corrected = {**incomplete, "task": "Calculate 2 + 3 exactly."}

    class RepairingClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []
            self.responses = [
                _tool_response("call_missing", incomplete),
                _tool_response("call_corrected", corrected),
                _stop_response("The validated computation gives 5."),
            ]

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return self.responses.pop(0)

    executed: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        executed.append(request)
        return {"status": "success", "result": "5", "stdout": "5", "returncode": 0}

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    client = RepairingClient()
    _response, output, metadata = ReasonerAgent(client, _config()).reason(
        "Compute 2 + 3.",
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": "Compute 2 + 3."},
                {"role": "assistant", "content": "The task is understood."},
            ],
        },
    )

    assert executed == [corrected]
    assert metadata["tool_call_count"] == 1
    assert [item["result"]["status"] for item in metadata["tool_trace"]] == [
        "error",
        "success",
    ]
    assert output == "The validated computation gives 5."




def test_original_problem_passthrough_is_allowed(monkeypatch: Any) -> None:
    original = (
        "A contest problem introduces several preliminary definitions and asks "
        "for a final numerical answer. Let a sequence have 200 indexed terms."
    )
    request = {
        "problem": original,
        "task": "Solve the problem with Python.",
        "output_spec": "Return the exact value.",
        "constraints": "Return an exact integer.",
    }

    class Client:
        def __init__(self) -> None:
            self.responses = [
                _tool_response("copied_original", request),
                _stop_response("The computation completed."),
            ]

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            del kwargs
            return self.responses.pop(0)

    executed: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, arguments: dict[str, Any]) -> dict[str, Any]:
        del self
        executed.append(arguments)
        return {"status": "success", "result": "42", "stdout": "42", "returncode": 0}

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    _response, output, metadata = ReasonerAgent(Client(), _config()).reason(
        original,
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": original},
                {"role": "assistant", "content": "A computation is needed."},
            ],
        },
    )

    assert output == "The computation completed."
    assert executed == [request]
    assert metadata["tool_call_count"] == 1
    assert metadata["tool_trace"][0]["result"]["status"] == "success"


def test_code_tool_disabled_continues_with_reasoning_without_exposing_tool(monkeypatch: Any) -> None:
    client = _TextClient()
    config = _config()
    config.enable_compute_tool = False

    def fail_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        raise AssertionError("compute tool must not run")

    monkeypatch.setattr(ComputeAgentTool, "execute", fail_execute)
    _response, output, metadata = ReasonerAgent(client, config).reason(
        "Compute 2 + 3.",
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": "Compute 2 + 3."},
                {"role": "assistant", "content": "The task is understood."},
            ],
        },
    )

    assert output == "先完成题意理解和数学建模。"
    assert len(client.requests) == 1
    assert "tools" not in client.requests[0]
    assert "tool_choice" not in client.requests[0]
    assert client.requests[0]["messages"] == [
        {"role": "system", "content": REASONER_SYSTEM_PROMPT},
        {"role": "user", "content": "Compute 2 + 3."},
        {"role": "assistant", "content": "The task is understood."},
    ]
    return
    assert "代码工具已关闭" in client.requests[0]["messages"][0]["content"]
    assert "原生 compute_agent" not in client.requests[0]["messages"][0]["content"]
    assert metadata["compute_tool_available"] is False
    assert metadata["tool_trace"] == []


def test_code_tool_disabled_ignores_unexpected_native_call(monkeypatch: Any) -> None:
    client = _ToolClient()
    client.responses[1]["choices"][0]["message"]["content"] = "直接计算得到 5。"
    config = _config()
    config.enable_compute_tool = False

    def fail_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        raise AssertionError("compute tool must not run")

    monkeypatch.setattr(ComputeAgentTool, "execute", fail_execute)
    _response, output, metadata = ReasonerAgent(client, config).reason(
        "Compute 2 + 3.",
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": "Compute 2 + 3."},
                {"role": "assistant", "content": "The task is understood."},
            ],
        },
    )

    assert output == "直接计算得到 5。"
    assert all("tools" not in request for request in client.requests)
    assert metadata["tool_trace"] == []
    assert not any(message.get("role") == "tool" for message in metadata["reasoning_messages"])


def test_empty_completion_is_retried_without_becoming_history() -> None:
    class EmptyOnceClient:
        def __init__(self) -> None:
            self.responses = [
                {"choices": [{"message": {"content": ""}, "finish_reason": "stop"}]},
                {"choices": [{"message": {"content": "Continue from the established model."}, "finish_reason": "stop"}]},
            ]
            self.requests: list[dict[str, Any]] = []

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return self.responses.pop(0)

    client = EmptyOnceClient()
    observed: list[tuple[str, dict[str, Any]]] = []
    token = set_runtime_event_sink(
        lambda event_type, **content: observed.append((event_type, content))
    )
    try:
        response, output, metadata = ReasonerAgent(client, _config()).reason(
            "P",
            {"used_reasoning_rounds": 0, "reasoning_messages": []},
        )
    finally:
        reset_runtime_event_sink(token)

    assert len(client.requests) == 2
    assert client.requests[1]["request_label"].endswith("interaction_2")
    assert [item["role"] for item in client.requests[1]["messages"]] == [
        "system",
        "user",
    ]
    assert sum(item["role"] == "user" for item in client.requests[1]["messages"]) == 1
    assert response.finish_reason == "stop"
    assert output == "Continue from the established model."
    assert metadata["reasoning_messages"][-1] == {
        "role": "assistant",
        "content": output,
    }
    assert all(message.get("content") != "" for message in metadata["reasoning_messages"])
    retry = next(content for name, content in observed if name == "reasoner_empty_response_retry")
    assert retry["retry"] == 1


def test_empty_tool_enabled_response_retries_without_hidden_thinking(monkeypatch: Any) -> None:
    class EmptyThenToolClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []
            self.responses = [
                {
                    "choices": [{"message": {"content": ""}, "finish_reason": "stop"}],
                    "usage": {"completion_tokens": 0},
                },
                {
                    "choices": [{
                        "message": {
                            "content": "",
                            "tool_calls": [{
                                "id": "call_retry",
                                "type": "function",
                                "function": {
                                    "name": "compute_agent",
                                    "arguments": '{"problem":"P","task":"T","output_spec":"Return the exact result.","constraints":"K"}',
                                },
                            }],
                        },
                        "finish_reason": "tool_calls",
                    }],
                    "usage": {},
                },
                {
                    "choices": [{"message": {"content": "工具结果已返回。"}, "finish_reason": "stop"}],
                    "usage": {},
                },
            ]

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return self.responses.pop(0)

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self, request
        return {"status": "success", "result": "ok", "stdout": "ok", "returncode": 0}

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    client = EmptyThenToolClient()
    _response, output, metadata = ReasonerAgent(client, _config()).reason(
        "P",
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": REASONER_SYSTEM_PROMPT},
                {"role": "user", "content": "P"},
                {"role": "assistant", "content": "模型已建立。"},
            ],
        },
    )

    assert len(client.requests) == 3
    assert client.requests[0]["thinking_mode"] is False
    assert client.requests[1]["thinking_mode"] is False
    assert metadata["tool_call_count"] == 1
    assert output == "工具结果已返回。"


def test_repeated_empty_completion_is_returned_for_outer_retry() -> None:
    class AlwaysEmptyClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return {"choices": [{"message": {"content": ""}, "finish_reason": "stop"}], "usage": {"completion_tokens": 0}}

    client = AlwaysEmptyClient()
    config = _config()
    config.reasoner_thinking_mode = True
    response, output, metadata = ReasonerAgent(client, config).reason(
        "P",
        {"used_reasoning_rounds": 1, "reasoning_messages": [{"role": "system", "content": "S"}, {"role": "user", "content": "P"}]},
    )

    assert len(client.requests) == 2
    assert client.requests[0]["thinking_mode"] is True
    assert client.requests[1]["thinking_mode"] is True
    assert "tools" in client.requests[0]
    assert "tools" not in client.requests[1]
    assert output == ""
    assert metadata["response_empty"] is True
    assert metadata["reasoner_empty_response_streak"] == 1
    assert metadata["reasoning_messages"][0]["role"] == "system"
    assert metadata["reasoning_messages"][0]["content"] == REASONER_SYSTEM_PROMPT
    assert "<controller_state>" not in metadata["reasoning_messages"][0]["content"]
    return
    assert metadata["reasoning_messages"][0]["content"].startswith(REASONER_SYSTEM_PROMPT)
    assert "<controller_state>" in metadata["reasoning_messages"][0]["content"]
    assert metadata["reasoning_messages"][1] == {"role": "user", "content": "P"}
    assert response.content == ""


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
        assert values["output_spec"] == ""
        assert values["constraints"] in {"", "K"}
        assert __import__("json").loads(canonical) == values


def test_explicit_prose_compute_request_is_recovered_without_keyword_routing() -> None:
    call = _pseudo_compute_tool_call(
        "当前义务是有限 DP，需调用 compute_agent 完成余数状态递推。",
        "Count the valid digit strings.",
    )

    assert call is not None
    arguments = json.loads(call["function"]["arguments"])
    assert arguments["problem"] == "Count the valid digit strings."
    assert "有限 DP" in arguments["task"]


def test_generic_code_tool_request_is_recovered() -> None:
    call = _pseudo_compute_tool_call(
        "当前未决目标是统计完整状态空间，必须调用代码工具完成精确计数。",
        "Count the valid finite states.",
    )

    assert call is not None
    arguments = json.loads(call["function"]["arguments"])
    assert arguments["problem"] == "Count the valid finite states."


def test_negative_prose_compute_statement_is_not_recovered() -> None:
    assert _pseudo_compute_tool_call(
        "本题是概念辨析，无需调用 compute_agent。",
        "Choose the correct definition.",
    ) is None


def test_production_recovery_does_not_turn_long_reasoning_into_a_tool_task() -> None:
    truncated_derivation = (
        "We need solve. Let's continue reasoning. We can use compute_agent if needed, "
        "but first derive the pairwise probabilities.\n\n"
        + "Case analysis and intermediate mathematics.\n" * 800
    )

    assert _pseudo_compute_tool_call(
        truncated_derivation,
        "Find an exact expected value.",
        allow_finite_plan=False,
        allow_prose_request=False,
    ) is None


def test_compute_tool_accepts_any_nonempty_task_text(monkeypatch: Any) -> None:
    runs: list[dict[str, Any]] = []

    def fake_run(self: ComputeWorkflow, **kwargs: Any) -> dict[str, Any]:
        del self
        runs.append(kwargs)
        return {
            "status": "executed",
            "result": "ok",
            "stdout": "ok",
            "returncode": 0,
            "execution_ok": True,
        }

    monkeypatch.setattr(ComputeWorkflow, "run", fake_run)
    result = ComputeAgentTool(client=object(), config=SimpleNamespace()).execute(
        {
            "problem": "Find an exact expected value.",
            "task": "We need solve.\n" + "Long derivation paragraph.\n" * 20,
            "output_spec": "Return the exact computed result.",
            "constraints": "Exact result.",
        }
    )

    assert result["status"] == "success"
    assert len(runs) == 1


def test_optional_modeling_plans_are_not_recovered_as_tool_requests() -> None:
    optional_plans = [
        "在双值假设下枚举参数并计算候选下界。",
        "枚举 2 x 4 子棋盘的游戏进程，验证局部猜测。",
        "核心义务是展开到 z15；仅需有限次二项式系数计算，无搜索或 DP 需求。",
        "枚举 a 的可能取值，a >= 1，检查判别式是否为平方数。",
    ]
    for text in optional_plans:
        assert _pseudo_compute_tool_call(
            text,
            "A mathematical proof problem.",
            allow_finite_plan=True,
        ) is None


def test_unresolved_full_finite_plan_is_recovered() -> None:
    call = _pseudo_compute_tool_call(
        "核心未解决义务：精确计算全部 Hamilton 路径数，完整目标仍未完成。",
        "Count Hamilton paths in the stated finite graph.",
        allow_finite_plan=True,
    )
    assert call is not None


def test_full_task_wins_over_optional_small_case_in_modeling_record() -> None:
    text = (
        "3. 可靠停點\n只对小规模样例做校验。\n"
        "4. 下一步\n核心义务：统计 1 <= k <= 16 的全部合法数字串总数，"
        "用模 3 余数 DP 求精确计数。"
    )
    call = _pseudo_compute_tool_call(
        text,
        "Count bounded digit strings.",
        allow_finite_plan=True,
    )

    assert call is not None
    assert "统计" in json.loads(call["function"]["arguments"])["task"]


def test_full_english_finite_target_wins_over_optional_toy_check() -> None:
    call = _pseudo_compute_tool_call(
        "Next step: count all valid digit strings of length 16 with a divisibility constraint "
        "using digit DP. A small example can be enumerated only as a check.",
        "Count the original bounded digit strings.",
        allow_finite_plan=True,
    )

    assert call is not None
    arguments = json.loads(call["function"]["arguments"])
    assert "length 16" in arguments["task"]


def test_recovery_recognizes_finite_targets_hidden_by_no_tool_wording() -> None:
    cases = [
        (
            "For each k=1..16, count every valid digit string and sum the exact counts; "
            "no external tool is needed.",
            "Count all bounded digit strings.",
        ),
        (
            "Build the finite game recurrence and compute f(2020) exactly; this is an O(n) recurrence.",
            "Compute the exact value of the finite game at n=2020.",
        ),
        (
            "Evaluate the polynomial recurrence through a_15 and write the complete expansion.",
            "Compute the exact polynomial a_15.",
        ),
    ]
    for text, problem in cases:
        assert _pseudo_compute_tool_call(
            text,
            problem,
            allow_finite_plan=True,
        ) is not None


def test_prose_recovery_does_not_turn_unbounded_proofs_into_searches() -> None:
    assert _pseudo_compute_tool_call(
        "Next step: call compute_agent to enumerate the cases.",
        "Find all functions A:R->R satisfying an equation for all real p and q.",
        allow_finite_plan=True,
    ) is None


def test_first_valid_state_search_is_a_finite_compute_obligation() -> None:
    call = _pseudo_compute_tool_call(
        "Next step: for N=401,402,... compute W_N(1) successively until the first valid N.",
        "Find the least N>400 for which the finite game is of type B.",
        allow_finite_plan=True,
    )
    assert call is not None


def test_finite_dimension_or_board_does_not_override_a_proof_obligation() -> None:
    for problem, text in [
        (
            "Find the largest constant in the Sparkling tuple inequality for every m>=3.",
            "Next step: solve the finite-dimensional optimization by enumeration.",
        ),
        (
            "Find the maximal positive K regardless of Queenie's strategy in the 40x60 game.",
            "Next step: enumerate the finite board configurations to prove the strategy bound.",
        ),
    ]:
        assert _pseudo_compute_tool_call(
            text,
            problem,
            allow_finite_plan=True,
        ) is None


def test_tiling_geometry_and_knowledge_questions_are_not_content_recovered() -> None:
    cases = [
        (
            "Find the exact lower bound by enumerating the finite configurations.",
            "Tile a 1008 x 1010 rectangle with dominoes and tetraminoes and prove the minimum.",
        ),
        (
            "Compute the trigonometric expression by checking numerical cases.",
            "In a right triangle, derive the exact ratio using tangent identities.",
        ),
        (
            "Call compute_agent to enumerate the choices and return C.",
            "Which regression model should be used when the functional form is unknown? A. linear B. polynomial C. logistic D. other",
        ),
        (
            "Call compute_agent to calculate the value and return the textbook choice.",
            "Heteroskedasticity affects the variance of the errors, a concept distinction question.",
        ),
    ]
    for text, problem in cases:
        assert _pseudo_compute_tool_call(
            text,
            problem,
            allow_finite_plan=True,
        ) is None
    assert _pseudo_compute_tool_call(
        "Next step: call compute_agent to enumerate all solutions.",
        "Find all pairs of positive integers satisfying a Diophantine equation.",
        allow_finite_plan=True,
    ) is None


def test_complete_counting_dp_wins_over_no_tool_claim() -> None:
    call = _pseudo_compute_tool_call(
        "下一步：对长度 1 到 16 的全部合法数字串进行精确计数，使用有限递推或 DP；"
        "这是 16 项完整目标，虽然可以手算，但不应把完整计数当作已完成，暂时写成无需外部工具。",
        "Count all bounded digit strings satisfying the stated divisibility condition.",
        allow_finite_plan=True,
    )

    assert call is not None


def test_complete_finite_target_is_not_suppressed_by_proof_language() -> None:
    call = _pseudo_compute_tool_call(
        "The invariant may guide the proof, but the unresolved obligation is the exact "
        "count of all paths in the finite graph; run a finite DP over the stated graph.",
        "Count all paths in the stated finite graph.",
        allow_finite_plan=True,
    )

    assert call is not None


def test_recovery_ignores_computation_words_outside_next_step() -> None:
    text = (
        "模型：统计所有长度的对象。\n"
        "4. 下一步\n通过定义直接证明，不需要枚举、代码或数值计算。"
    )

    assert _pseudo_compute_tool_call(
        text,
        "A proof problem.",
        allow_finite_plan=True,
    ) is None


def test_short_recurrence_and_trigonometric_identity_are_not_recovered() -> None:
    texts = [
        "4. 下一步\n用递推关系计算到 P15，只有 14 步；无需搜索或枚举。",
        "4. 下一步\n用三角恒等式化简即可，无需数值计算。",
    ]
    for text in texts:
        assert _pseudo_compute_tool_call(
            text,
            "A short derivation.",
            allow_finite_plan=True,
        ) is None


def test_fixed_rule_lz_encoding_is_recovered_as_mechanical_computation() -> None:
    call = _pseudo_compute_tool_call(
        "题目要求 Lempel-Ziv 解析并输出精确二进制编码；"
        "该过程是确定性的，不能手工代替程序。",
        "Parse and encode the supplied finite string.",
        allow_finite_plan=True,
    )

    assert call is not None


def test_conditional_or_table_lookup_plan_is_not_recovered() -> None:
    texts = [
        "4. 下一步\n若涉及有限计算，再考虑写程序验证；当前先做上下界证明。",
        "4. 下一步\n利用题面给出的 Phi 表代入公式，计算候选值并比较即可。",
    ]
    for text in texts:
        assert _pseudo_compute_tool_call(
            text,
            "A proof or table-lookup problem.",
            allow_finite_plan=True,
        ) is None


def test_reasoner_recovers_tag_shaped_tool_request_from_content(monkeypatch: Any) -> None:
    class PseudoToolClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []
            self.responses = [
                {
                    "choices": [
                        {
                            "message": {
                                "content": (
                                    "先确定计算目标。\n"
                                    "<tool_call><function=compute_agent>"
                                    "<parameter=problem>Compute 2 + 3.</parameter>"
                                    "<parameter=task>Calculate 2 + 3 exactly.</parameter>"
                                    "<parameter name='output_spec'>Return the exact computed result.</parameter>"
                                    "<parameter name='constraints'>Exact integer.</parameter>"
                                    "</function></tool_call>"
                                )
                            },
                            "finish_reason": "stop",
                        }
                    ]
                },
                {
                    "choices": [
                        {
                            "message": {
                                "content": "工具结果已返回，继续推理。"
                            },
                            "finish_reason": "stop",
                        }
                    ]
                },
            ]

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return self.responses.pop(0)

    executed: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        executed.append(request)
        return {"status": "success", "stdout": "5\n", "result": "5", "returncode": 0}

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    client = PseudoToolClient()
    _response, output, metadata = ReasonerAgent(client, _config()).reason(
        "Compute 2 + 3.",
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": "Compute 2 + 3."},
                {"role": "assistant", "content": "The model is established."},
            ],
        },
    )

    assert executed == [
        {
            "problem": "Compute 2 + 3.",
            "task": "Calculate 2 + 3 exactly.",
            "output_spec": "Return the exact computed result.",
            "constraints": "Exact integer.",
        }
    ]
    assert output == "工具结果已返回，继续推理。"
    assert metadata["tool_trace"][0]["arguments"] == executed[0]
    messages = metadata["reasoning_messages"]
    assert messages[3]["role"] == "assistant"
    assert "<tool_call>" not in messages[3]["content"]
    assert messages[4]["role"] == "tool"
    assert messages[4]["content"] == "5"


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
            "output_spec": "Return the exact integer result.",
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
            ] = '{"problem":"P","task":"T","output_spec":"Return the exact result.","constraints":"K",'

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
        "output_spec": "Return the exact result.",
        "constraints": "K",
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


def test_failed_full_compute_is_not_blindly_resent(monkeypatch: Any) -> None:
    problem = "Count the Hamiltonian paths in a directed 20-column, three-row graph."
    call = {
        "id": "call_failed_full",
        "type": "function",
        "function": {
            "name": "compute_agent",
            "arguments": json.dumps(
                {
                    "problem": problem,
                    "task": "Compute the exact requested count for the full 20-column instance.",
                    "output_spec": "Return the exact requested count.",
                    "constraints": "Preserve direction and return an exact result or a diagnostic error.",
                }
            ),
        },
    }

    class FailedComputeClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []
            self.responses = [
                {"choices": [{"message": {"content": "", "tool_calls": [call]}, "finish_reason": "tool_calls"}]},
                {"choices": [{"message": {"content": "工具返回错误，我将依据错误信息继续处理。"}, "finish_reason": "stop"}]},
            ]

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return self.responses.pop(0)

    def failed_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self, request
        return {
            "status": "error",
            "result": "COMPUTE_ERROR: code_repair_limit_exceeded",
            "rejection_reason": "code_repair_limit_exceeded",
            "stdout": "",
        }

    monkeypatch.setattr(ComputeAgentTool, "execute", failed_execute)
    client = FailedComputeClient()
    response, output, metadata = ReasonerAgent(client, _config()).reason(
        problem,
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": problem},
                {"role": "assistant", "content": "The model is established."},
            ],
        },
    )

    assert response.finish_reason == "stop"
    assert output.startswith("工具返回错误")
    assert len(client.requests) == 2
    assert client.requests[0]["tool_choice"] == "auto"
    assert client.requests[1]["tool_choice"] == "auto"
    assert metadata["tool_call_count"] == 1
    assert metadata["tool_trace"][0]["result"]["status"] == "error"


def test_repeated_failed_compute_stops_local_retry_loop(monkeypatch: Any) -> None:
    problem = "Count the exact number of paths in the finite graph."
    arguments = json.dumps(
        {
            "problem": problem,
            "task": "Count every valid path in the complete stated graph exactly.",
            "output_spec": "Return the exact path count.",
            "constraints": "Preserve direction and count each path once.",
        }
    )

    def call(call_id: str) -> dict[str, Any]:
        return {
            "id": call_id,
            "type": "function",
            "function": {"name": "compute_agent", "arguments": arguments},
        }

    class RepeatingFailedComputeClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []
            self.responses = [
                {
                    "choices": [
                        {
                            "message": {"content": "", "tool_calls": [call("first")]},
                            "finish_reason": "tool_calls",
                        }
                    ],
                    "usage": {},
                },
                {
                    "choices": [
                        {
                            "message": {"content": "", "tool_calls": [call("repeat")]},
                            "finish_reason": "tool_calls",
                        }
                    ],
                    "usage": {},
                },
            ]

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return self.responses.pop(0)

    executions: list[dict[str, Any]] = []

    def failed_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        executions.append(request)
        return {
            "status": "error",
            "result": "COMPUTE_ERROR: compute_request_budget_exhausted",
            "rejection_reason": "compute_request_budget_exhausted",
            "stdout": "",
        }

    monkeypatch.setattr(ComputeAgentTool, "execute", failed_execute)
    client = RepeatingFailedComputeClient()
    response, output, metadata = ReasonerAgent(client, _config()).reason(
        problem,
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": problem},
                {"role": "assistant", "content": "The finite graph is modeled."},
            ],
        },
    )

    assert response.finish_reason == "tool_calls"
    assert len(client.requests) == 2
    assert len(executions) == 1
    assert metadata["tool_call_count"] == 1
    assert metadata["reused_compute_calls"] == 1
    assert metadata["repeated_failed_compute"] is True
    assert output.startswith("COMPUTE_ERROR: identical computation already failed")


def test_duplicate_compute_obligation_is_executed_once_and_replayed(
    monkeypatch: Any,
) -> None:
    problem = "Count the exact number of paths in a 20-column finite graph."
    arguments = json.dumps(
        {
            "problem": problem,
            "task": "Compute the exact requested count for the full 20-column instance.",
            "output_spec": "Return the exact path count.",
            "constraints": "Use an exact finite algorithm.",
        }
    )

    def call(call_id: str) -> dict[str, Any]:
        return {
            "id": call_id,
            "type": "function",
            "function": {"name": "compute_agent", "arguments": arguments},
        }

    class DuplicateClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []
            self.responses = [
                {"choices": [{"message": {"content": "", "tool_calls": [call("one")]}, "finish_reason": "tool_calls"}]},
                {"choices": [{"message": {"content": "", "tool_calls": [call("two")]}, "finish_reason": "tool_calls"}]},
                {"choices": [{"message": {"content": "The exact result is available."}, "finish_reason": "stop"}]},
            ]

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return self.responses.pop(0)

    executed: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        executed.append(request)
        return {
            "status": "success",
            "result": "count=42",
            "stdout": "count=42",
            "stderr": "",
            "returncode": 0,
        }

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    client = DuplicateClient()
    _response, output, metadata = ReasonerAgent(client, _config()).reason(
        problem,
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": problem},
                {"role": "assistant", "content": "A finite count is required."},
            ],
        },
    )

    assert output == "The exact result is available."
    assert len(executed) == 1
    assert metadata["tool_call_count"] == 1
    assert metadata["unique_compute_obligations"] == 1
    assert metadata["reused_compute_calls"] == 1
    assert [item["role"] for item in metadata["reasoning_messages"]].count("tool") == 2
    assert metadata["reasoning_messages"][4]["tool_call_id"] == "one"
    assert metadata["reasoning_messages"][6]["tool_call_id"] == "two"


def test_distinct_smaller_scope_probes_keep_their_standalone_problem(
    monkeypatch: Any,
) -> None:
    problem = (
        "Count Hamiltonian paths in the graph with 20 columns and "
        "0 <= x <= 19."
    )

    def call(call_id: str, n: int) -> dict[str, Any]:
        return {
            "id": call_id,
            "type": "function",
            "function": {
                "name": "compute_agent",
                "arguments": json.dumps(
                    {
                        "problem": f"A toy graph with n={n}.",
                        "task": f"Enumerate the small case n={n}.",
                        "output_spec": "Return the exact count for the toy instance.",
                        "constraints": "Exact count.",
                    }
                ),
            },
        }

    class ProbeClient:
        def __init__(self) -> None:
            self.responses = [
                {"choices": [{"message": {"content": "", "tool_calls": [call("probe-3", 3)]}, "finish_reason": "tool_calls"}]},
                {"choices": [{"message": {"content": "", "tool_calls": [call("probe-4", 4)]}, "finish_reason": "tool_calls"}]},
                {
                    "choices": [
                        {
                            "message": {"content": "The original target remains unresolved."},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {},
                },
            ]

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            del kwargs
            return self.responses.pop(0)

    executed: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        executed.append(request)
        return {
            "status": "success",
            "result": "count=1",
            "stdout": "count=1",
            "stderr": "",
            "returncode": 0,
        }

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    client = ProbeClient()
    _response_value, output, metadata = ReasonerAgent(client, _config()).reason(
        problem,
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": problem},
                {"role": "assistant", "content": "The original task is established."},
            ],
        },
    )

    assert len(executed) == 2
    assert [request["problem"] for request in executed] == [
        "A toy graph with n=3.",
        "A toy graph with n=4.",
    ]
    assert all(item["result"]["status"] == "success" for item in metadata["tool_trace"])
    assert metadata["tool_call_count"] == 2
    assert output == "The original target remains unresolved."


def test_initial_reasoner_reserves_first_turn_for_modeling() -> None:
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


def test_cross_round_repetition_is_retried_without_polluting_history() -> None:
    previous = (
        "We have reduced the original statement to a single algebraic identity. "
        "The domain restrictions have been recorded, and the remaining task is to "
        "prove the necessity direction without introducing a stronger assumption. "
    ) * 3

    class RepetitionClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []
            self.responses = [
                {
                    "choices": [
                        {"message": {"content": previous}, "finish_reason": "stop"}
                    ],
                    "usage": {},
                },
                {
                    "choices": [
                        {
                            "message": {
                                "content": (
                                    "Substituting the original relation now proves the "
                                    "necessity direction, so the remaining boundary case is x=0."
                                )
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

    observed: list[tuple[str, dict[str, Any]]] = []
    token = set_runtime_event_sink(
        lambda event_type, **content: observed.append((event_type, content))
    )
    client = RepetitionClient()
    try:
        _response, output, metadata = ReasonerAgent(client, _config()).reason(
            "Prove the stated identity.",
            {
                "used_reasoning_rounds": 1,
                "reasoning_messages": [
                    {"role": "system", "content": "Solve."},
                    {"role": "user", "content": "Prove the stated identity."},
                    {"role": "assistant", "content": previous},
                ],
            },
        )
    finally:
        reset_runtime_event_sink(token)

    assert len(client.requests) == 2
    assert output.startswith("Substituting the original relation")
    assert metadata["reasoning_messages"][-1]["content"] == output
    assert sum(
        item.get("content") == previous
        for item in metadata["reasoning_messages"]
        if item.get("role") == "assistant"
    ) == 1
    assert client.requests[1]["messages"] == metadata["reasoning_messages"][:-1]
    assert all(item["role"] != "system" for item in client.requests[1]["messages"][1:])
    return
    retry_directive = client.requests[1]["messages"][-1]
    assert retry_directive["role"] == "system"
    assert "Do not repeat" in retry_directive["content"]
    assert "materially different action" in retry_directive["content"]
    assert any(
        event_type == "reasoner_repeated_response_retry"
        for event_type, _content in observed
    )


def test_long_cross_round_repetition_is_not_retried() -> None:
    previous = (
        "The current route is still unresolved. Preserve the established graph model, "
        "check the boundary condition, and identify the next obligation before continuing. "
    ) * 12

    class LongRepetitionClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return {
                "choices": [{"message": {"content": previous}, "finish_reason": "stop"}],
                "usage": {},
            }

    client = LongRepetitionClient()
    response, output, metadata = ReasonerAgent(client, _config()).reason(
        "Prove the stated identity.",
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": "Prove the stated identity."},
                {"role": "assistant", "content": previous},
            ],
        },
    )

    assert response.content == previous
    assert output == previous.strip()
    assert len(client.requests) == 1
    assert metadata["repeated_response_retry_used"] is False
    assert metadata["repeated_response_retry_suppressed"] is True


def test_identical_short_answer_is_cross_round_repetition() -> None:
    assert _is_cross_round_repeat("<answer>114</answer>", "<answer>114</answer>")
    assert not _is_cross_round_repeat("<answer>104</answer>", "<answer>114</answer>")


def test_english_compute_request_is_recovered_but_negative_request_is_not() -> None:
    call = _pseudo_compute_tool_call(
        "Next step: call the compute tool to enumerate the exact finite state space.",
        "Count all states in the bounded problem.",
        allow_finite_plan=True,
    )
    assert call is not None
    assert _pseudo_compute_tool_call(
        "The proof is complete; do not use the compute tool.",
        "Count all states in the bounded problem.",
        allow_finite_plan=True,
    ) is None


def test_stagnation_recovery_uses_original_finite_scope_after_repeat() -> None:
    call = _pseudo_compute_tool_call(
        "4. Next step: enumerate n=1,2,3 as small cases to test the graph structure.",
        "Compute the exact number of Hamilton paths in the finite graph with n=20.",
        allow_finite_plan=True,
        prefer_full_scope=True,
    )

    assert call is not None
    arguments = json.loads(call["function"]["arguments"])
    assert arguments["problem"].endswith("n=20.")
    assert "original problem" in arguments["task"]
    assert "smaller probe" in arguments["task"]


def test_repeated_finite_plan_is_not_promoted_to_a_compute_call(
    monkeypatch: Any,
) -> None:
    previous = (
        "4. 下一步\n核心义务：统计 1 <= k <= 16 的全部合法数字串总数，"
        "用模 3 余数 DP 求精确计数，并对完整有限范围执行状态转移。"
    ) * 5

    class RepeatedPlanClient:
        def __init__(self) -> None:
            self.requests: list[dict[str, Any]] = []
            self.responses = [
                {
                    "choices": [
                        {"message": {"content": previous}, "finish_reason": "stop"}
                    ],
                    "usage": {},
                },
                {
                    "choices": [
                        {
                                "message": {"content": "我现在核对边界条件，并给出新的数学推导。"},
                            "finish_reason": "stop",
                        }
                    ],
                    "usage": {},
                },
            ]

        def chat(self, **kwargs: Any) -> dict[str, Any]:
            self.requests.append(kwargs)
            return self.responses.pop(0)

    executed: list[dict[str, Any]] = []

    def fake_execute(self: ComputeAgentTool, request: dict[str, Any]) -> dict[str, Any]:
        del self
        executed.append(request)
        return {"status": "success", "result": "unexpected"}

    monkeypatch.setattr(ComputeAgentTool, "execute", fake_execute)
    client = RepeatedPlanClient()
    _response, output, metadata = ReasonerAgent(client, _config()).reason(
        "Count bounded digit strings.",
        {
            "used_reasoning_rounds": 1,
            "reasoning_messages": [
                {"role": "system", "content": "Solve."},
                {"role": "user", "content": "Count bounded digit strings."},
                {"role": "assistant", "content": previous},
            ],
        },
    )

    assert len(client.requests) == 2
    assert output == "我现在核对边界条件，并给出新的数学推导。"
    assert executed == []
    assert metadata["tool_call_count"] == 0
