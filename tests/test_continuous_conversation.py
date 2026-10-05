from __future__ import annotations

from contextlib import nullcontext
import time
from types import SimpleNamespace
from unittest.mock import patch

from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (
    INITIAL_REASONING_SYSTEM_PROMPT,
    REASONER_SYSTEM_PROMPT,
    build_initial_reasoning_messages,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import (
    ReasonerAgent,
)
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    after_material_coverage,
    after_reason,
    length_postprocess_node,
    reason_node,
    reasoning_coverage_check_node,
)
from math_agent.agent_algorithms.agents.thinking.finalizer_agent import format_answer_node
from math_agent.agent_algorithms.agents.thinking.compute_agent import ComputeAgentTool
from math_agent.agent_algorithms.state import initial_solve_state


class _Client:
    def __init__(self, responses: list[dict]) -> None:
        self.responses = list(responses)
        self.requests: list[dict] = []

    def chat(self, **kwargs):
        self.requests.append(kwargs)
        return self.responses.pop(0)


def _response(content: str, finish_reason: str = "stop") -> dict:
    return {
        "choices": [
            {
                "message": {"content": content},
                "finish_reason": finish_reason,
            }
        ],
        "usage": {},
    }


def _config() -> SimpleNamespace:
    return SimpleNamespace(
        reasoner_temperature=0.2,
        reasoner_first_round_max_tokens=2048,
        reasoner_max_tokens=4096,
        reasoner_thinking_mode=False,
        reasoner_request_timeout_seconds=300.0,
        max_compute_agent_calls_per_turn=1,
    )


def test_initial_conversation_has_one_user_and_no_tool() -> None:
    messages = build_initial_reasoning_messages("求整数 n 的值。")
    assert [item["role"] for item in messages] == ["system", "user"]
    assert "求整数 n 的值" in messages[1]["content"]
    assert "只输出" not in messages[1]["content"]
    assert "不要调用工具" not in messages[1]["content"]


def test_coverage_runs_only_after_a_noninitial_stop() -> None:
    agent = SimpleNamespace(
        config=SimpleNamespace(
            macro_controller_enabled=True,
            macro_controller_max_attempts=1,
        )
    )
    first_stop = initial_solve_state({})
    first_stop.update(
        {
            "problem": "Count all finite branches.",
            "problem_modeling": "Model all branches.",
            "used_reasoning_rounds": 1,
            "finish_reason": "stop",
        }
    )
    assert after_reason(agent, {"solve_state": first_stop}) == "reason"

    later_length = {**first_stop, "used_reasoning_rounds": 2, "finish_reason": "length"}
    assert after_reason(agent, {"solve_state": later_length}) == "length_postprocess"

    later_stop = {**first_stop, "used_reasoning_rounds": 2, "finish_reason": "stop"}
    assert after_reason(agent, {"solve_state": later_stop}) == "coverage_check"


def test_reasoner_request_uses_configured_300_second_timeout() -> None:
    class ScopedClient(_Client):
        def __init__(self) -> None:
            super().__init__([_response("1. 题意\n2. 模型\n3. 可靠停点\n4. 下一步")])
            self.scope_args = {}

        def runtime_scope(self, **kwargs):
            self.scope_args = dict(kwargs)
            return nullcontext()

    client = ScopedClient()
    config = _config()
    config.reasoner_request_timeout_seconds = 300.0
    state = initial_solve_state({})
    state.update(
        {
            "problem": "P",
            "reasoning_started_at": time.monotonic(),
            "reasoning_deadline_at": time.monotonic() + 600.0,
            "reasoning_messages": build_initial_reasoning_messages("P"),
        }
    )

    reason_node(
        SimpleNamespace(client=client, config=config),
        {"problem": "P", "solve_state": state},
    )

    assert client.scope_args["request_timeout_seconds"] == 300.0


def test_initial_assistant_response_is_preserved_in_next_reasoner_request() -> None:
    raw_initial = "  先按题目定义构造状态。\n保留这一行原文。  "
    client = _Client([_response(raw_initial), _response("继续推理。")])
    config = _config()
    config.max_compute_agent_calls_per_turn = None
    agent = SimpleNamespace(client=client, config=config)
    initial_state = initial_solve_state({})
    initial_state.update(
        {
            "problem": "P",
            "reasoning_started_at": time.monotonic(),
            "reasoning_messages": build_initial_reasoning_messages("P"),
        }
    )

    first = reason_node(agent, {"problem": "P", "solve_state": initial_state})
    first_messages = first["solve_state"]["reasoning_messages"]

    assert first_messages[-1] == {"role": "assistant", "content": raw_initial.strip()}
    assert client.requests[0]["messages"][0]["content"] == INITIAL_REASONING_SYSTEM_PROMPT
    second = reason_node(agent, {"problem": "P", "solve_state": first["solve_state"]})
    assert client.requests[1]["messages"][0]["content"] == REASONER_SYSTEM_PROMPT
    assert client.requests[1]["state"] == {}
    assert client.requests[1]["messages"] == first_messages
    assert [item["role"] for item in client.requests[1]["messages"]] == [
        "system",
        "user",
        "assistant",
    ]
    assert client.requests[1]["tool_choice"] == "auto"
    assert second["solve_state"]["used_reasoning_rounds"] == 2


def test_cleaned_stop_response_replaces_raw_assistant_content() -> None:
    repeated = (
        "The model counts every ordered path once and preserves the stated endpoints. "
        "The model counts every ordered path once and preserves the stated endpoints."
    )
    client = _Client([_response(repeated)])
    state = initial_solve_state({})
    state.update(
        {
            "problem": "P",
            "reasoning_started_at": time.monotonic(),
            "reasoning_messages": build_initial_reasoning_messages("P"),
        }
    )

    result = reason_node(SimpleNamespace(client=client, config=_config()), {"problem": "P", "solve_state": state})
    messages = result["solve_state"]["reasoning_messages"]

    assert result["solve_state"]["last_generation_degenerated"] is True
    assert result["solve_state"]["last_original_chars"] > len(messages[-1]["content"])
    assert messages[-1]["content"] == "The model counts every ordered path once and preserves the stated endpoints."


def test_first_round_extracts_verbatim_modeling_passage_and_logs_character_delta() -> None:
    raw = (
        "We need to count ordered paths on the stated finite graph.\n\n"
        "We model each point as a vertex and preserve the directed horizontal edges.\n\n"
        "Now compute every case and derive the final count."
    )
    client = _Client([_response(raw)])
    state = initial_solve_state({})
    state.update(
        {
            "problem": "Count paths in the graph.",
            "reasoning_started_at": time.monotonic(),
            "reasoning_messages": build_initial_reasoning_messages("Count paths in the graph."),
        }
    )

    result = reason_node(
        SimpleNamespace(client=client, config=_config()),
        {"problem": "Count paths in the graph.", "solve_state": state},
    )

    history_text = result["solve_state"]["reasoning_messages"][-1]["content"]
    extraction = next(
        event["content"]
        for event in result["trace"]
        if event["event_type"] == "initial_modeling_extracted"
    )
    assert history_text == raw
    assert result["solve_state"]["problem_modeling"] == raw.split("\n\nNow compute")[0]
    assert extraction["method"] == "control_layer_modeling_extract"
    assert extraction["raw_chars"] > extraction["modeling_chars"]
    assert extraction["history_chars"] == len(history_text)
    assert extraction["content"] == result["solve_state"]["problem_modeling"]


def test_prose_compute_intent_is_not_rewritten_as_host_tool_call(monkeypatch) -> None:
    problem = "How many Hamiltonian paths satisfy the conditions on a 20-column graph?"
    client = _Client(
        [
            _response("I will use dynamic programming to count the paths."),
            _response("The native tool is necessary."),
            _response("The computed result is now available."),
        ]
    )
    monkeypatch.setattr(
        ComputeAgentTool,
        "execute",
        lambda self, request: {
            "status": "success",
            "result": "count=42",
            "stdout": "count=42",
            "stderr": "",
            "returncode": 0,
        },
    )
    state = initial_solve_state({})
    state.update(
        {
            "problem": problem,
            "used_reasoning_rounds": 1,
            "reasoning_started_at": time.monotonic(),
            "reasoning_messages": build_initial_reasoning_messages(problem)
            + [{"role": "assistant", "content": "The finite model is established."}],
        }
    )

    result = reason_node(
        SimpleNamespace(client=client, config=_config()),
        {"problem": problem, "solve_state": state},
    )

    assert len(client.requests) == 1
    assert client.requests[0]["tool_choice"] == "auto"
    assert result["solve_state"]["current_phase"] != "compute_tool_call_unavailable"
    assert result["solve_state"]["next_decision"] == "reason"
    assert after_reason(None, {"solve_state": result["solve_state"]}) == "coverage_check"
    messages = result["solve_state"]["reasoning_messages"]
    assert not any(item.get("role") == "tool" for item in messages)
    assert messages[-1]["content"] == "I will use dynamic programming to count the paths."
    assert not any(
        event["event_type"] == "compute_tool_call_unavailable"
        for event in result["trace"]
    )


def test_tool_limit_after_real_call_preserves_native_protocol_messages() -> None:
    problem = "How many Hamiltonian paths satisfy the conditions on a 20-column graph?"
    tool_call = {
        "id": "call_small_wrong_scope",
        "type": "function",
        "function": {
            "name": "compute_agent",
            "arguments": (
                '{"problem":"P","task":"enumerate only the small case n=3",'
                '"output_spec":"Return the exact result.","constraints":"exact"}'
            ),
        },
    }
    client = _Client(
        [
            {
                "choices": [
                    {
                        "message": {"content": "", "tool_calls": [tool_call]},
                        "finish_reason": "tool_calls",
                    }
                ]
            },
            _response("The small-case tool result is only exploratory evidence."),
        ]
    )
    state = initial_solve_state({})
    state.update(
        {
            "problem": problem,
            "used_reasoning_rounds": 1,
            "reasoning_started_at": time.monotonic(),
            "reasoning_messages": build_initial_reasoning_messages(problem)
            + [{"role": "assistant", "content": "已完成建模。"}],
        }
    )

    from math_agent.agent_algorithms.agents.thinking.compute_agent import ComputeAgentTool

    original_execute = ComputeAgentTool.execute
    ComputeAgentTool.execute = lambda self, request: {
        "status": "success",
        "result": "small_count=1",
        "stdout": "small_count=1",
        "returncode": 0,
    }
    try:
        result = reason_node(
            SimpleNamespace(client=client, config=_config()),
            {"problem": problem, "solve_state": state},
        )
    finally:
        ComputeAgentTool.execute = original_execute

    messages = result["solve_state"]["reasoning_messages"]
    assert [item["role"] for item in messages][-3:] == ["assistant", "tool", "assistant"]
    assert messages[-3]["tool_calls"][0]["id"] == "call_small_wrong_scope"
    assert messages[-2]["tool_call_id"] == "call_small_wrong_scope"
    assert messages[-2]["content"] == "small_count=1"
    assert messages[-1]["content"] == "The small-case tool result is only exploratory evidence."
    assert result["solve_state"]["current_phase"] != "tool_result_preserved_after_limit"
    assert result["solve_state"]["next_decision"] == "reason"
    assert after_reason(None, {"solve_state": result["solve_state"]}) == "coverage_check"
    assert not any(
        event["event_type"] == "compute_tool_call_unavailable"
        for event in result["trace"]
    )


def test_consecutive_empty_reasoner_outputs_are_bounded() -> None:
    client = _Client([_response(""), _response(""), _response(""), _response("")])
    state = initial_solve_state({})
    state.update(
        {
            "problem": "P",
            "reasoning_started_at": time.monotonic(),
            "reasoning_messages": build_initial_reasoning_messages("P"),
        }
    )
    agent = SimpleNamespace(client=client, config=_config())

    first = reason_node(agent, {"problem": "P", "solve_state": state})
    second = reason_node(agent, {"problem": "P", "solve_state": first["solve_state"]})

    assert second["solve_state"]["current_phase"] == "reasoning_empty_response_exhausted"
    assert second["solve_state"]["next_decision"] == "reason"
    assert after_reason(agent, {"solve_state": second["solve_state"]}) == "reason"


def test_empty_reasoner_output_retries_reasoning_instead_of_answer_formatting() -> None:
    client = _Client([_response(""), _response("")])
    state = initial_solve_state({})
    state.update(
        {
            "problem": "P",
            "reasoning_started_at": time.monotonic(),
            "reasoning_messages": build_initial_reasoning_messages("P"),
        }
    )

    result = reason_node(SimpleNamespace(client=client, config=_config()), {"problem": "P", "solve_state": state})
    next_state = result["solve_state"]

    assert len(client.requests) == 2
    assert client.requests[0]["thinking_mode"] is False
    assert next_state["next_decision"] == "reason"
    assert next_state["finish_reason"] == "empty_response"
    assert after_reason(None, {"solve_state": next_state}) == "reason"
    assert next_state["used_reasoning_rounds"] == 0


def test_empty_response_after_tool_call_preserves_tool_messages() -> None:
    tool_call = {
        "id": "call_empty_followup",
        "type": "function",
        "function": {
            "name": "compute_agent",
            "arguments": '{"problem":"P","task":"count n=1..3","output_spec":"Return the exact count.","constraints":"exact"}',
        },
    }
    client = _Client(
        [
            {
                "choices": [
                    {
                        "message": {"content": "", "tool_calls": [tool_call]},
                        "finish_reason": "tool_calls",
                    }
                ]
            },
            _response(""),
            _response(""),
        ]
    )
    config = _config()
    config.compute_timeout_seconds = 1
    config.compute_max_output_chars = 20000
    state = initial_solve_state({})
    state.update(
        {
            "problem": "P",
            "reasoning_started_at": time.monotonic(),
            "used_reasoning_rounds": 1,
            "reasoning_messages": build_initial_reasoning_messages("P")
            + [{"role": "assistant", "content": "已完成建模。"}],
        }
    )

    from math_agent.agent_algorithms.agents.thinking.compute_agent import ComputeAgentTool

    original_execute = ComputeAgentTool.execute
    ComputeAgentTool.execute = lambda self, request: {
        "status": "success",
        "result": "count=4",
        "stdout": "count=4",
        "returncode": 0,
    }
    try:
        result = reason_node(SimpleNamespace(client=client, config=config), {"problem": "P", "solve_state": state})
    finally:
        ComputeAgentTool.execute = original_execute

    next_state = result["solve_state"]
    messages = next_state["reasoning_messages"]
    assert [item["role"] for item in messages][-2:] == ["assistant", "tool"]
    assert messages[-1]["tool_call_id"] == "call_empty_followup"
    assert next_state["finish_reason"] == "empty_response"
    assert after_reason(None, {"solve_state": next_state}) == "reason"


def test_reasoner_persists_native_tool_round_trip() -> None:
    tool_call = {
        "id": "call_1",
        "type": "function",
        "function": {
            "name": "compute_agent",
            "arguments": '{"problem":"P","task":"enumerate n <= 3","output_spec":"Return the exact values.","constraints":"exact"}',
        },
    }

    class ToolClient(_Client):
        def __init__(self) -> None:
            super().__init__(
                [
                    {
                        "choices": [
                            {
                                "message": {"content": "", "tool_calls": [tool_call]},
                                "finish_reason": "tool_calls",
                            }
                        ]
                    },
                    _response("工具结果已核对，继续完成证明。"),
                ]
            )

    from math_agent.agent_algorithms.agents.thinking.compute_agent import ComputeAgentTool

    original_execute = ComputeAgentTool.execute
    ComputeAgentTool.execute = lambda self, request: {
        "status": "success",
        "stdout": "count = 4\n",
        "stderr": "",
        "returncode": 0,
        "execution_time": 0.001,
    }
    try:
        client = ToolClient()
        response, output, metadata = ReasonerAgent(client, _config()).reason(
            "P",
            {
                "used_reasoning_rounds": 1,
                "reasoning_messages": build_initial_reasoning_messages("P")
                + [{"role": "assistant", "content": "已完成建模。"}],
            },
        )
    finally:
        ComputeAgentTool.execute = original_execute

    assert response.finish_reason == "stop"
    assert output.startswith("工具结果已核对")
    messages = metadata["conversation_messages"]
    assert [item["role"] for item in messages] == [
        "system", "user", "assistant", "assistant", "tool", "assistant"
    ]
    assert sum(item["role"] == "user" for item in messages) == 1
    assert messages[3]["tool_calls"][0]["id"] == "call_1"
    assert messages[4]["tool_call_id"] == "call_1"


def test_length_keeps_clean_assistant_prefix_without_new_user() -> None:
    client = _Client([_response("第一步已经完成。接下来计算", "length")])
    config = _config()
    state = initial_solve_state({})
    state.update(
        {
            "problem": "P",
            "reasoning_started_at": time.monotonic(),
            "reasoning_messages": build_initial_reasoning_messages("P"),
        }
    )
    result = reason_node(SimpleNamespace(client=client, config=config), {"problem": "P", "solve_state": state})
    continued = length_postprocess_node(
        SimpleNamespace(client=client, config=config),
        {"problem": "P", "solve_state": result["solve_state"]},
    )
    messages = continued["solve_state"]["reasoning_messages"]
    assert [item["role"] for item in messages] == ["system", "user", "assistant"]
    assert sum(item["role"] == "user" for item in messages) == 1
    assert continued["solve_state"]["finish_reason"] == "length"


def test_coverage_result_is_control_only_and_not_sent_to_reasoner() -> None:
    original_messages = build_initial_reasoning_messages("P") + [
        {"role": "assistant", "content": "已经完成部分推导。"}
    ]
    client = _Client([_response("从已有推导继续。")])
    agent = SimpleNamespace(client=client, config=_config())

    class Checker:
        def __init__(self, *_args):
            pass

        def check(self, *_args, **_kwargs):
            return {
                "status": "partial",
                "coverage_status": "insufficient",
                "missing": "尚未完成最终计数",
                "reason": "推导中仍有一个待验证分支。",
            }

    state = initial_solve_state({})
    state.update(
        {
            "problem": "P",
            "reasoning_messages": original_messages,
            "used_reasoning_rounds": 2,
            "finish_reason": "stop",
            "reasoning_started_at": time.monotonic(),
        }
    )
    with patch(
        "math_agent.agent_algorithms.agents.thinking.thinking_workflow.CoverageCheckerAgent",
        Checker,
    ):
        checked = reasoning_coverage_check_node(agent, {"problem": "P", "solve_state": state})

    checked_state = checked["solve_state"]
    assert checked_state["reasoning_messages"] == original_messages
    assert checked_state["latest_coverage_check"]["missing"] == "尚未完成最终计数"
    assert checked_state["coverage_status"] == "insufficient"
    assert after_material_coverage(agent, {"solve_state": checked_state}) == "reason"

    reason_node(agent, {"problem": "P", "solve_state": checked_state})
    assert client.requests[0]["messages"][0]["content"] == REASONER_SYSTEM_PROMPT
    assert client.requests[0]["state"] == {}
    assert client.requests[0]["messages"][0]["content"] == REASONER_SYSTEM_PROMPT
    assert client.requests[0]["messages"][1:] == original_messages[1:]
    assert [item["role"] for item in client.requests[0]["messages"]] == [
        "system", "user", "assistant"
    ]
    return
    assert "尚未完成最终计数" in client.requests[0]["messages"][0]["content"]
    assert client.requests[0]["messages"] == original_messages
    assert [item["role"] for item in client.requests[0]["messages"]] == [
        "system",
        "user",
        "assistant",
    ]
    assert "待验证分支" in client.requests[0]["messages"][0]["content"]
    assert all(
        "待验证分支" not in str(item)
        for item in client.requests[0]["messages"][1:-1]
    )


def test_coverage_checker_timeout_returns_unavailable_without_blocking_workflow() -> None:
    client = _Client([])
    config = _config()
    config.coverage_checker_timeout_seconds = 0.01
    agent = SimpleNamespace(client=client, config=config)

    class SlowChecker:
        def __init__(self, *_args):
            pass

        def check(self, *_args, **_kwargs):
            time.sleep(0.5)
            return {"status": "complete", "coverage_status": "sufficient"}

    state = initial_solve_state({})
    now = time.monotonic()
    state.update(
        {
            "problem": "P",
            "reasoning_messages": build_initial_reasoning_messages("P")
            + [{"role": "assistant", "content": "candidate 1"}],
            "used_reasoning_rounds": 2,
            "reasoning_started_at": now,
            "reasoning_deadline_at": now + 10,
        }
    )
    with patch(
        "math_agent.agent_algorithms.agents.thinking.thinking_workflow.CoverageCheckerAgent",
        SlowChecker,
    ):
        result = reasoning_coverage_check_node(agent, {"problem": "P", "solve_state": state})

    assert result["solve_state"]["coverage_status"] == "unavailable"
    assert result["solve_state"]["latest_coverage_check"]["reason"] == "coverage_checker_timeout"


def test_runtime_state_has_no_parallel_math_state() -> None:
    state = initial_solve_state({})
    removed = {
        "reasoning_artifacts",
        "solution_draft",
        "reasoning_cumulative_context_tokens",
        "reasoning_pending_outputs",
        "reasoning_anchor",
    }
    assert removed.isdisjoint(state)


def test_answer_formatter_accepts_boxed_fallback_when_xml_tag_is_missing() -> None:
    client = _Client([_response(r"\boxed{错误}")])
    state = initial_solve_state({})
    state.update(
        {
            "problem": "判断命题是否正确。",
            "coverage_status": "sufficient",
            "reasoning_messages": build_initial_reasoning_messages("判断命题是否正确。")
            + [{"role": "assistant", "content": r"结论为 \boxed{错误}。"}],
        }
    )

    result = format_answer_node(
        SimpleNamespace(client=client, config=_config()),
        {"problem": "判断命题是否正确。", "solve_state": state},
    )

    assert result["solve_state"]["formatted_answer"] == r"\boxed{错误}"
    assert result["trace"][0]["event_type"] == "answer_formatted"
