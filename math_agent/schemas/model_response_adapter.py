"""将 OpenAI 兼容响应转换为系统内部统一的模型响应。
对模型的返回进行解析和规范化
"""

from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field
from collections.abc import Mapping
from typing import Any

from openai.types.chat import ChatCompletion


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
    """Workflow 使用的可序列化统一模型响应。"""

    content: str | None = None
    reasoning_content: str | None = None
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
        return self.finish_reason in {"length", "max_tokens"}

    @property
    def generation_completed(self) -> bool:
        return self.finish_reason in {"stop", "end_turn", "stop_sequence"}

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


def _finish_reason(value: Any) -> str:
    normalized = str(value or "").strip().lower()
    return {
        "max_tokens": "length",
        "end_turn": "stop",
        "stop_sequence": "stop",
        "tool_use": "tool_calls",
    }.get(normalized, normalized)


def _parse_arguments(value: Any) -> tuple[dict[str, Any], str, str | None]:
    if isinstance(value, Mapping):
        return dict(value), json.dumps(value, ensure_ascii=False, default=str), None
    raw = str(value or "")
    try:
        parsed = json.loads(raw or "{}")
        if not isinstance(parsed, dict):
            raise ValueError("Tool arguments must be a JSON object")
        return parsed, raw, None
    except (json.JSONDecodeError, ValueError) as exc:
        return {}, raw, str(exc)


def _content_blocks(value: Any) -> tuple[str | None, str | None, list[ModelToolCall]]:
    """Flatten OpenAI text or Claude-like thinking/text/tool blocks."""

    if value is None:
        return None, None, []
    if isinstance(value, str):
        return value, None, []
    if not isinstance(value, list):
        return str(value), None, []
    text_parts: list[str] = []
    thinking_parts: list[str] = []
    tool_calls: list[ModelToolCall] = []
    for index, block in enumerate(value, start=1):
        if not isinstance(block, Mapping):
            text_parts.append(str(block))
            continue
        block_type = str(block.get("type") or "").strip().lower()
        if block_type in {"thinking", "reasoning"}:
            thinking_parts.append(str(block.get("thinking") or block.get("text") or ""))
        elif block_type in {"tool_use", "tool_call"}:
            parsed, raw, error = _parse_arguments(block.get("input") or block.get("arguments"))
            tool_calls.append(
                ModelToolCall(
                    call_id=str(block.get("id") or f"tool_{index}"),
                    name=str(block.get("name") or ""),
                    parsed_arguments=parsed,
                    raw_arguments=raw,
                    argument_parse_error=error,
                )
            )
        else:
            text = block.get("text")
            if text is not None:
                text_parts.append(str(text))
    text = "\n".join(part for part in text_parts if part).strip() or None
    thinking = "\n".join(part for part in thinking_parts if part).strip() or None
    return text, thinking, tool_calls


def normalize_chat_completion(response: ChatCompletion) -> ModelResponse:
    """提取首个 OpenAI choice，并归一化为内部模型响应。"""

    if not response.choices:
        raise ValueError("ChatCompletion contains no choices")

    choice = response.choices[0]
    message = choice.message
    tool_calls: list[ModelToolCall] = []
    for call in message.tool_calls or []:
        parsed_arguments, raw_arguments, argument_parse_error = _parse_arguments(
            call.function.arguments
        )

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

    content, block_reasoning, block_tools = _content_blocks(message.content)
    reasoning = getattr(message, "reasoning_content", None) or block_reasoning
    return ModelResponse(
        content=content,
        reasoning_content=None if reasoning is None else str(reasoning),
        tool_calls=[*tool_calls, *block_tools],
        finish_reason=_finish_reason(choice.finish_reason),
        usage=usage,
    )


def normalize_chat_completion_dict(response: Mapping[str, Any]) -> ModelResponse:
    """Normalize a serialized OpenAI-compatible chat response."""

    choices = response.get("choices")
    if not isinstance(choices, list) or not choices:
        content, reasoning, tool_calls = _content_blocks(response.get("content"))
        if content is not None or reasoning is not None or tool_calls:
            raw_usage = response.get("usage")
            usage_data = raw_usage if isinstance(raw_usage, Mapping) else {}
            return ModelResponse(
                content=content,
                reasoning_content=reasoning,
                tool_calls=tool_calls,
                finish_reason=_finish_reason(
                    response.get("finish_reason") or response.get("stop_reason") or "stop"
                ),
                usage=ModelUsage(
                    prompt_tokens=int(usage_data.get("prompt_tokens") or usage_data.get("input_tokens") or 0),
                    completion_tokens=int(usage_data.get("completion_tokens") or usage_data.get("output_tokens") or 0),
                    total_tokens=int(
                        usage_data.get("total_tokens")
                        or (usage_data.get("input_tokens") or 0) + (usage_data.get("output_tokens") or 0)
                    ),
                ),
            )
        raise ValueError("Model response contains no choices")

    choice = choices[0]
    if not isinstance(choice, Mapping):
        raise TypeError("Model response choice must be an object")
    message = choice.get("message")
    if not isinstance(message, Mapping):
        raise TypeError("Model response choice contains no message object")

    tool_calls: list[ModelToolCall] = []
    raw_tool_calls = message.get("tool_calls")
    for call in raw_tool_calls if isinstance(raw_tool_calls, list) else []:
        if not isinstance(call, Mapping):
            continue
        function = call.get("function")
        if not isinstance(function, Mapping):
            function = {}
        parsed_arguments, raw_arguments, argument_parse_error = _parse_arguments(
            function.get("arguments")
        )
        tool_calls.append(
            ModelToolCall(
                call_id=str(call.get("id") or ""),
                name=str(function.get("name") or ""),
                parsed_arguments=parsed_arguments,
                raw_arguments=raw_arguments,
                argument_parse_error=argument_parse_error,
                tool_type=str(call.get("type") or "function"),
            )
        )

    raw_usage = response.get("usage")
    usage_data = raw_usage if isinstance(raw_usage, Mapping) else {}
    usage = ModelUsage(
        prompt_tokens=int(usage_data.get("prompt_tokens") or 0),
        completion_tokens=int(usage_data.get("completion_tokens") or 0),
        total_tokens=int(usage_data.get("total_tokens") or 0),
    )
    content, block_reasoning, block_tools = _content_blocks(message.get("content"))
    reasoning = message.get("reasoning_content") or block_reasoning
    return ModelResponse(
        content=content,
        reasoning_content=None if reasoning is None else str(reasoning),
        tool_calls=[*tool_calls, *block_tools],
        finish_reason=_finish_reason(choice.get("finish_reason")),
        usage=usage,
    )


def normalize_model_response(response: Any) -> ModelResponse:
    """Normalize every response shape allowed at the competition boundary."""

    if isinstance(response, ModelResponse):
        return response
    if isinstance(response, str):
        return ModelResponse(content=response, finish_reason="stop")
    if isinstance(response, Mapping):
        return normalize_chat_completion_dict(response)
    if isinstance(response, ChatCompletion):
        return normalize_chat_completion(response)

    choices = getattr(response, "choices", None)
    if choices is not None:
        return normalize_chat_completion(response)
    content = getattr(response, "content", None)
    if content is not None:
        text, reasoning, tool_calls = _content_blocks(content)
        return ModelResponse(
            content=text,
            reasoning_content=reasoning,
            tool_calls=tool_calls,
            finish_reason=_finish_reason(
                getattr(response, "finish_reason", None)
                or getattr(response, "stop_reason", None)
                or "stop"
            ),
        )
    raise TypeError(f"Unsupported model response type: {type(response).__name__}")


__all__ = [
    "ModelResponse",
    "ModelToolCall",
    "ModelUsage",
    "normalize_chat_completion",
    "normalize_chat_completion_dict",
    "normalize_model_response",
]
