from __future__ import annotations

import time
from types import SimpleNamespace

from math_agent.agent_algorithms.agents.thinking.context_assembler import (
    append_coverage_feedback,
)
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (
    build_initial_reasoning_messages,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import ReasonerAgent
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    length_postprocess_node,
    reason_node,
)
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
        max_compute_agent_calls_per_turn=1,
    )


def test_initial_conversation_has_one_user_and_no_tool() -> None:
    messages = build_initial_reasoning_messages("求整数 n 的值。")
    assert [item["role"] for item in messages] == ["system", "user"]
    assert "求整数 n 的值" in messages[1]["content"]


def test_reasoner_persists_native_tool_round_trip() -> None:
    tool_call = {
        "id": "call_1",
        "type": "function",
        "function": {
            "name": "compute_agent",
            "arguments": '{"problem":"P","task":"enumerate n <= 3","context":"C","constraints":"exact"}',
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


def test_coverage_feedback_is_assistant_context() -> None:
    messages = append_coverage_feedback(
        build_initial_reasoning_messages("P")
        + [{"role": "assistant", "content": "初步推导。"}],
        missing="尚未完成最终计数",
        reason="当前结果仍是候选值。",
    )
    assert [item["role"] for item in messages] == ["system", "user", "assistant", "assistant"]
    assert sum(item["role"] == "user" for item in messages) == 1
    assert "尚未完成最终计数" in messages[-1]["content"]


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
