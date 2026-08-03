# OpenAI-Math 对话上下文模块：维护单题内的模型消息历史，并控制上下文规模。
from __future__ import annotations

import json
from typing import Any

from math_agent.schemas.model_response_adapter import ModelResponse


def assistant_message(response: ModelResponse) -> dict[str, Any]:
    content_limit = 600 if response.tool_calls else 1600
    message: dict[str, Any] = {
        "role": "assistant",
        "content": _clip_text(response.content, content_limit),
    }
    # Never persist malformed native arguments. Providers commonly reject a
    # later request if an invalid assistant tool call is replayed verbatim.
    # The protocol error is recorded in SolveState/event_log; history keeps a
    # safe assistant observation instead.
    if response.tool_calls and not any(
        call.argument_parse_error is not None for call in response.tool_calls
    ):
        message["tool_calls"] = [
            {
                "id": call.call_id,
                "type": call.tool_type or "function",
                "function": {
                    "name": call.name,
                    "arguments": call.raw_arguments or json.dumps(call.parsed_arguments, ensure_ascii=False),
                },
            }
            for call in response.tool_calls
        ]
    return message


def append_turn(
    history: list[dict[str, Any]],
    *,
    user_content: str,
    response: ModelResponse,
    max_messages: int | None = None,
    max_chars: int = 256 * 1024,
) -> list[dict[str, Any]]:
    messages = [*history, {"role": "user", "content": user_content}, assistant_message(response)]
    return trim(messages, max_messages=max_messages, max_chars=max_chars)


def append_tool_results(
    history: list[dict[str, Any]],
    results: list[dict[str, Any]],
    *,
    max_messages: int | None = None,
    max_chars: int = 256 * 1024,
) -> list[dict[str, Any]]:
    known_call_ids = {
        str(call.get("id") or "")
        for message in history
        if message.get("role") == "assistant"
        for call in list(message.get("tool_calls", []) or [])
        if isinstance(call, dict) and str(call.get("id") or "")
    }
    messages = list(history)
    for result in results:
        request_id = str(result.get("request_id") or result.get("id") or "")
        if request_id not in known_call_ids:
            continue
        payload = {
            "status": str(result.get("status") or "failed"),
            "result": result.get("result"),
        }
        error = str(result.get("message") or result.get("error") or "").strip()
        if error:
            payload["error"] = error
        content = json.dumps(payload, ensure_ascii=False, default=str)
        if len(content) > 4000:
            payload["result"] = _clip_text(payload.get("result"), 3200)
            content = json.dumps(payload, ensure_ascii=False, default=str)
        messages.append(
            {
                "role": "tool",
                "tool_call_id": request_id,
                "name": str(result.get("tool_name") or ""),
                "content": content,
            }
        )
    return trim(messages, max_messages=max_messages, max_chars=max_chars)


def trim(
    history: list[dict[str, Any]],
    *,
    max_messages: int | None = None,
    max_chars: int = 256 * 1024,
) -> list[dict[str, Any]]:
    messages = [dict(message) for message in history if isinstance(message, dict)]
    while len(messages) > 2 and (
        (max_messages is not None and len(messages) > max(2, max_messages))
        or _character_count(messages) > max(1000, max_chars)
    ):
        messages.pop(0)
        while messages and messages[0].get("role") in {"assistant", "tool"}:
            messages.pop(0)
    return messages


def recent_native_messages(
    history: list[dict[str, Any]],
    *,
    max_rounds: int = 2,
    max_chars: int = 16 * 1024,
) -> list[dict[str, Any]]:
    """Return a compact, JSON-safe view of the latest native message rounds."""

    messages = trim(history, max_messages=max(2, max_rounds * 3), max_chars=max_chars)
    compact: list[dict[str, Any]] = []
    for message in messages:
        role = str(message.get("role") or "")
        item: dict[str, Any] = {"role": role}
        if role == "assistant" and message.get("tool_calls"):
            item["tool_calls"] = [
                {
                    "id": str(call.get("id") or ""),
                    "name": str((call.get("function") or {}).get("name") or ""),
                    "arguments": _clip_text(
                        (call.get("function") or {}).get("arguments"), 1600
                    ),
                }
                for call in message.get("tool_calls", [])
                if isinstance(call, dict)
            ]
        else:
            item["content"] = _clip_text(message.get("content"), 2400)
        if role == "tool":
            item["tool_call_id"] = str(message.get("tool_call_id") or "")
            item["name"] = str(message.get("name") or "")
        compact.append(item)
    return compact


def diagnostics(history: list[dict[str, Any]]) -> dict[str, int]:
    return {
        "message_count": len(history),
        "character_count": _character_count(history),
    }


def _character_count(history: list[dict[str, Any]]) -> int:
    return sum(len(json.dumps(message, ensure_ascii=False, default=str)) for message in history)


def _clip_text(value: Any, limit: int) -> str:
    text = str(value or "").strip()
    return text if len(text) <= limit else text[:limit] + "..."


__all__ = [
    "append_tool_results",
    "append_turn",
    "assistant_message",
    "diagnostics",
    "recent_native_messages",
    "trim",
]
