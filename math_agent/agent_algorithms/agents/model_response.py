"""Normalize official client chat responses."""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from typing import Any

@dataclass
class ModelToolCall:
    """模型返回的一次函数工具调用。"""

    call_id: str
    name: str
    parsed_arguments: dict[str, Any] = field(default_factory=dict)
    raw_arguments: str = ""
    argument_parse_error: str | None = None
    tool_type: str = "function"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class ModelUsage:
    """一次模型请求消耗的 Token 数量。"""

    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0

    def to_dict(self) -> dict[str, int]:
        return asdict(self)


@dataclass
class ModelResponse:
    """工作流使用的可序列化统一模型响应。"""

    content: str | None = None
    tool_calls: list[ModelToolCall] = field(default_factory=list)
    finish_reason: str | None = None
    usage: ModelUsage = field(default_factory=ModelUsage)

    @property
    def has_tool_calls(self) -> bool:
        return bool(self.tool_calls)

    @property
    def is_empty(self) -> bool:
        return not (self.content or "").strip() and not self.tool_calls

    @property
    def has_argument_errors(self) -> bool:
        return any(call.argument_parse_error is not None for call in self.tool_calls)

    @property
    def was_truncated(self) -> bool:
        return self.finish_reason == "length"

    @property
    def generation_completed(self) -> bool:
        return self.finish_reason == "stop"

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def normalize_model_response(response: Any) -> ModelResponse:
    """把一次官方 ``ChatCompletion`` 解析为工作流状态。"""

    if not hasattr(response, "choices"):
        raise TypeError("official client.chat() 必须返回带 choices 的响应对象")

    if not response.choices:
        raise ValueError("ChatCompletion contains no choices")

    choice = response.choices[0]
    message = choice.message
    tool_calls: list[ModelToolCall] = []
    for call in message.tool_calls or []:
        raw_arguments = str(call.function.arguments or "")
        try:
            parsed_arguments = json.loads(raw_arguments)
            if not isinstance(parsed_arguments, dict):
                raise ValueError("Tool arguments must be a JSON object")
            argument_parse_error = None
        except (json.JSONDecodeError, ValueError) as exc:
            parsed_arguments = {}
            argument_parse_error = str(exc)

        tool_calls.append(
            ModelToolCall(
                call_id=str(call.id or ""),
                name=str(call.function.name or ""),
                parsed_arguments=parsed_arguments,
                raw_arguments=raw_arguments,
                argument_parse_error=argument_parse_error,
                tool_type=str(call.type or "function"),
            )
        )

    raw_usage = response.usage
    usage = ModelUsage(
        prompt_tokens=int(raw_usage.prompt_tokens or 0) if raw_usage else 0,
        completion_tokens=int(raw_usage.completion_tokens or 0) if raw_usage else 0,
        total_tokens=int(raw_usage.total_tokens or 0) if raw_usage else 0,
    )

    return ModelResponse(
        content=message.content,
        tool_calls=tool_calls,
        finish_reason=choice.finish_reason,
        usage=usage,
    )


def safe_assistant_history_message(
    response: ModelResponse,
    *,
    content_limit: int = 1200,
) -> dict[str, Any]:
    """序列化一次模型轮次，同时避免重放格式错误的原生工具调用。"""

    normalized = response
    message: dict[str, Any] = {
        "role": "assistant",
        "content": str(normalized.content or "")[: max(0, int(content_limit))],
    }
    discard_tool_calls = normalized.was_truncated or normalized.has_argument_errors
    serialized_calls: list[dict[str, Any]] = []
    if normalized.tool_calls and not discard_tool_calls:
        for call in normalized.tool_calls:
            raw_arguments = call.raw_arguments or json.dumps(
                call.parsed_arguments,
                ensure_ascii=False,
            )
            try:
                parsed_arguments = json.loads(raw_arguments)
                if not isinstance(parsed_arguments, dict):
                    raise ValueError("Tool arguments must be a JSON object")
            except (json.JSONDecodeError, TypeError, ValueError):
                discard_tool_calls = True
                serialized_calls = []
                break
            serialized_calls.append(
                {
                    "id": call.call_id,
                    "type": call.tool_type or "function",
                    "function": {
                        "name": call.name,
                        "arguments": raw_arguments,
                    },
                }
            )
    if serialized_calls and not discard_tool_calls:
        message["tool_calls"] = serialized_calls
    elif normalized.tool_calls and not str(message["content"]).strip():
        message["content"] = "A malformed or truncated native tool call was discarded."
    return message


__all__ = [
    "ModelResponse",
    "ModelToolCall",
    "ModelUsage",
    "normalize_model_response",
    "safe_assistant_history_message",
]
