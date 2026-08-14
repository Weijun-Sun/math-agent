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

    @property
    def was_truncated(self) -> bool:
        """判断模型回复是否因 Token 上限被截断。"""

        return self.finish_reason in {"length", "token_limit"}


def normalize_model_response(response: Any) -> ModelResponse:
    """统一读取官方 Client 返回的文本或 ChatCompletion。"""

    if isinstance(response, str):
        return ModelResponse(content=response, finish_reason="stop")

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


__all__ = ["ModelResponse", "normalize_model_response"]
