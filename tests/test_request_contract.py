from __future__ import annotations

import pytest

from math_agent.agent_algorithms.openai_math.bootstrap import OpenAIModelAgent
from math_agent.request_contract import (
    REQUEST_FIELD_DESCRIPTIONS,
    build_chat_request,
    request_summary,
    validate_chat_request,
)
from math_agent.schemas.model_response_adapter import ModelResponse


class _KwargsClient:
    def __init__(self) -> None:
        self.requests: list[dict] = []

    def chat(self, **kwargs):
        self.requests.append(kwargs)
        return ModelResponse(content="ok", finish_reason="stop")


class _ExplicitClient:
    def __init__(self) -> None:
        self.requests: list[dict] = []

    def chat(
        self,
        messages,
        *,
        model=None,
        n=None,
        tools=None,
        temperature=None,
        top_p=None,
        max_tokens=None,
        stream=False,
        thinking_mode=None,
    ):
        self.requests.append(
            {
                "messages": messages,
                "model": model,
                "n": n,
                "tools": tools,
                "temperature": temperature,
                "top_p": top_p,
                "max_tokens": max_tokens,
                "stream": stream,
                "thinking_mode": thinking_mode,
            }
        )
        return ModelResponse(content="ok", finish_reason="stop")


def test_request_contract_documents_all_sent_fields():
    assert {
        "model",
        "messages",
        "tools",
        "temperature",
        "top_p",
        "max_tokens",
        "n",
        "stream",
        "thinking_mode",
    } == set(REQUEST_FIELD_DESCRIPTIONS)
    assert "top-level" in REQUEST_FIELD_DESCRIPTIONS["thinking_mode"]
    assert "not a conversation" in REQUEST_FIELD_DESCRIPTIONS["max_tokens"]


def test_var_kwargs_client_receives_native_tool_fields():
    client = _KwargsClient()
    agent = OpenAIModelAgent(client, "system", "test")

    agent(
        "task",
        tools=[{"type": "function", "function": {"name": "f"}}],
        temperature=0.0,
        max_tokens=128,
        thinking_mode=False,
    )

    request = client.requests[0]
    assert request["tools"]
    assert "tool_choice" not in request
    assert request["thinking_mode"] is False
    assert agent.last_request_summary["tool_names"] == ["f"]
    assert "messages" not in agent.last_request_summary["fields"]


def test_canonical_client_receives_the_same_native_fields():
    client = _ExplicitClient()
    agent = OpenAIModelAgent(client, "system", "test")

    agent(
        "task",
        tools=[{"type": "function", "function": {"name": "f"}}],
        temperature=0.0,
        max_tokens=128,
        thinking_mode=True,
    )

    request = client.requests[0]
    assert request["tools"]
    assert "tool_choice" not in request
    assert request["thinking_mode"] is True
    assert request["stream"] is False


def test_request_summary_excludes_message_contents():
    summary = request_summary(
        {
        "messages": [{"role": "user", "content": "secret problem"}],
        "tools": [{"function": {"name": "f"}}],
            "max_tokens": 1024,
        }
    )
    assert summary["message_count"] == 1
    assert summary["message_roles"] == ["user"]
    assert "secret problem" not in str(summary)
    assert summary["tool_names"] == ["f"]


def test_build_chat_request_uses_one_normalized_shape():
    request = build_chat_request(
        [{"role": "user", "content": "task"}],
        tools=[{"function": {"name": "f"}}],
        temperature=0.0,
        max_tokens=256,
        thinking_mode=False,
    )

    assert request["stream"] is False
    assert "tool_choice" not in request
    assert request["thinking_mode"] is False
    assert request["max_tokens"] == 256
    assert "model" not in request
    assert "top_p" not in request


def test_validate_chat_request_rejects_unknown_fields_including_tool_choice():
    with pytest.raises(ValueError, match="unsupported chat request fields"):
        validate_chat_request({"messages": [{"role": "user", "content": "x"}], "legacy": True, "stream": False})
    with pytest.raises(ValueError, match="unsupported chat request fields"):
        validate_chat_request({"messages": [{"role": "user", "content": "x"}], "tool_choice": "required", "stream": False})
    validate_chat_request(
        {
            "messages": [{"role": "user", "content": "x"}],
            "tools": [{"type": "function", "function": {"name": "f"}}],
            "stream": False,
        }
    )


def test_validate_chat_request_rejects_malformed_historical_tool_arguments():
    request = {
        "messages": [
            {"role": "user", "content": "run code"},
            {
                "role": "assistant",
                "content": "",
                "tool_calls": [
                    {
                        "id": "bad-call",
                        "type": "function",
                        "function": {
                            "name": "run_python_code",
                            "arguments": '{"code": "print(1)',
                        },
                    }
                ],
            },
        ],
        "stream": False,
    }

    with pytest.raises(ValueError, match="function.arguments must be strict JSON"):
        validate_chat_request(request)
