"""解析官方 Client 的模型返回。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class ModelResponse:
    """Thinking 链路实际使用的模型响应字段。"""

    content: str | None = None
    finish_reason: str | None = None
    usage: dict[str, int] = field(default_factory=dict)
    tool_calls: list[dict[str, Any]] = field(default_factory=list)

    @property
    def was_truncated(self) -> bool:
        """判断模型回复是否因 Token 上限被截断。"""

        return self.finish_reason in {"length", "token_limit"}


def normalize_model_response(response: Any) -> ModelResponse:
    """统一读取官方 Client 返回的文本或 ChatCompletion。"""

    if isinstance(response, str):
        return ModelResponse(content=response, finish_reason="stop")

    if isinstance(response, dict) and (
        "content" in response or "tool_calls" in response
    ) and "choices" not in response:
        return ModelResponse(
            content=str(response.get("content") or ""),
            finish_reason="stop",
            tool_calls=_normalize_tool_calls(response.get("tool_calls")),
        )

    choices = _value(response, "choices")
    if not choices:
        content = _value(response, "content")
        if content is not None:
            return ModelResponse(content=str(content), finish_reason="stop")
        raise ValueError("official client.chat() returned no readable content")

    choice = choices[0]
    message = _value(choice, "message")
    if message is None:
        raise TypeError("official client.chat() response has no message")

    usage = _value(response, "usage")
    return ModelResponse(
        content=str(_value(message, "content") or ""),
        finish_reason=str(_value(choice, "finish_reason") or "stop"),
        usage={
            "prompt_tokens": _int_value(usage, "prompt_tokens"),
            "completion_tokens": _int_value(usage, "completion_tokens"),
            "total_tokens": _int_value(usage, "total_tokens"),
        },
        tool_calls=_normalize_tool_calls(_value(message, "tool_calls")),
    )


def _value(value: Any, key: str) -> Any:
    """从字典或对象中读取指定字段。"""

    if isinstance(value, dict):
        return value.get(key)
    return getattr(value, key, None)


def _int_value(value: Any, key: str) -> int:
    """读取指定字段并安全转换为整数。"""

    try:
        return int(_value(value, key) or 0)
    except (TypeError, ValueError):
        return 0


def _normalize_tool_calls(value: Any) -> list[dict[str, Any]]:
    """Convert SDK or dictionary tool calls to messages-safe dictionaries."""

    if not isinstance(value, (list, tuple)):
        return []
    calls: list[dict[str, Any]] = []
    for index, item in enumerate(value):
        function = _value(item, "function")
        if function is None:
            continue
        arguments = _value(function, "arguments")
        if isinstance(arguments, (dict, list)):
            import json

            arguments = json.dumps(arguments, ensure_ascii=False)
        call = {
            "id": str(_value(item, "id") or f"tool_call_{index + 1}"),
            "type": str(_value(item, "type") or "function"),
            "function": {
                "name": str(_value(function, "name") or ""),
                "arguments": str(arguments or ""),
            },
        }
        if call["function"]["name"]:
            calls.append(call)
    return calls


__all__ = ["ModelResponse", "normalize_model_response"]
