from __future__ import annotations

from copy import deepcopy
import json

from math_agent.mathmcp.code_agent import CodeAgentLLM
from math_agent.schemas.model_response_adapter import ModelResponse, ModelToolCall


class _SequenceClient:
    def __init__(self, responses: list[ModelResponse]) -> None:
        self.responses = list(responses)
        self.requests: list[dict] = []

    def chat(self, **kwargs):
        self.requests.append(deepcopy(kwargs))
        return self.responses.pop(0)


def _tool_response(
    name: str,
    arguments: dict,
    *,
    call_id: str,
) -> ModelResponse:
    return ModelResponse(
        content="",
        tool_calls=[
            ModelToolCall(
                call_id=call_id,
                name=name,
                parsed_arguments=arguments,
                raw_arguments=json.dumps(arguments),
            )
        ],
        finish_reason="tool_calls",
    )


def test_code_agent_discards_truncated_arguments_before_protocol_repair() -> None:
    malformed = ModelResponse(
        content="",
        tool_calls=[
            ModelToolCall(
                call_id="truncated-call",
                name="run_python_code",
                raw_arguments='{"code": "print(1)',
                argument_parse_error="Unterminated string",
            )
        ],
        finish_reason="length",
    )
    run_code = _tool_response(
        "run_python_code",
        {"code": "print(1)", "purpose": "print one"},
        call_id="run-call",
    )
    submit = _tool_response(
        "submit_code_result",
        {
            "result": "1",
            "status": "success",
            "method": "exact_count",
            "code_summary": "Printed the integer 1.",
        },
        call_id="submit-call",
    )
    client = _SequenceClient([malformed, run_code, submit])
    agent = CodeAgentLLM(client, code_timeout=5, max_iterations=3)

    result = agent.solve_code_agent("Compute the integer one.")

    assert result["status"] == "success"
    assert result["result"] == "1"
    assert len(client.requests) == 3
    repair_request = client.requests[1]
    discarded_turn = repair_request["messages"][2]
    assert repair_request["max_tokens"] == 10000
    assert "tool_calls" not in discarded_turn
    assert "discarded" in discarded_turn["content"]
    assert [message["role"] for message in repair_request["messages"]] == [
        "system",
        "user",
        "assistant",
        "user",
    ]
