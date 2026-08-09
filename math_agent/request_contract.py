"""Provider request-field contract shared by all math-agent layers."""

from __future__ import annotations

import json
from typing import Any


REQUEST_FIELD_DESCRIPTIONS: dict[str, str] = {
    "model": "Model identifier; optional when the client has a configured default.",
    "messages": "Ordered conversation messages, including system, user, assistant, and tool messages.",
    "tools": "Native function schemas exposed to this request; omit when no native tool is available.",
    "temperature": "Sampling randomness; use 0 for deterministic planning, code generation, and verification.",
    "top_p": "Nucleus-sampling threshold; use only when the provider-specific policy calls for it.",
    "max_tokens": "Maximum generated output tokens; this is not a conversation or reasoning-round limit.",
    "thinking_mode": "Intern-specific top-level switch: false requests fast mode and true enables model thinking; never nest it under extra_body.",
    "n": "Number of alternative completions; normally unset because the solver needs one continuation.",
    "stream": "Whether to stream output; keep false for native tool calls on the Intern endpoint.",
}

NATIVE_REQUEST_FIELDS = frozenset(REQUEST_FIELD_DESCRIPTIONS)


class RequestContractError(ValueError):
    """A deterministic provider-request protocol violation."""

    error_category = "protocol_error"
    retryable = False


def build_chat_request(
    messages: list[dict[str, Any]],
    *,
    model: str | None = None,
    n: int | None = None,
    tools: list[dict[str, Any]] | None = None,
    temperature: float | None = None,
    top_p: float | None = None,
    max_tokens: int | None = None,
    stream: bool = False,
    # Provider-specific reasoning switch. It is serialized at the request
    # top level when explicitly set, never inside messages or tool arguments.
    thinking_mode: bool | None = None,
) -> dict[str, Any]:
    """Build the normalized request shape used by every model layer."""

    request: dict[str, Any] = {
        "messages": messages,
        "stream": bool(stream),
    }
    optional_values = {
        "model": model,
        "n": n,
        "tools": tools,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
        "thinking_mode": None if thinking_mode is None else bool(thinking_mode),
    }
    request.update({key: value for key, value in optional_values.items() if value is not None})
    return validate_chat_request(request)


def validate_chat_request(request: dict[str, Any]) -> dict[str, Any]:
    """Validate the single provider request shape before transport."""

    if not isinstance(request, dict):
        raise TypeError("chat request must be a dictionary")
    unknown = sorted(set(request).difference(NATIVE_REQUEST_FIELDS))
    if unknown:
        raise ValueError(f"unsupported chat request fields: {unknown}")
    if not isinstance(request.get("messages"), list) or not request["messages"]:
        raise ValueError("chat request requires a non-empty messages list")
    _validate_message_tool_arguments(request["messages"])
    if request.get("stream") is not False:
        raise ValueError("the solver transport requires stream=false")
    return request


def _validate_message_tool_arguments(messages: list[Any]) -> None:
    """Reject malformed historical Tool Calls before they reach the provider."""

    for message_index, message in enumerate(messages):
        if not isinstance(message, dict):
            raise TypeError(f"messages[{message_index}] must be a dictionary")
        tool_calls = message.get("tool_calls")
        if tool_calls is None:
            continue
        if not isinstance(tool_calls, list):
            raise TypeError(f"messages[{message_index}].tool_calls must be a list")
        for call_index, call in enumerate(tool_calls):
            path = f"messages[{message_index}].tool_calls[{call_index}]"
            if not isinstance(call, dict):
                raise TypeError(f"{path} must be a dictionary")
            function = call.get("function")
            if not isinstance(function, dict):
                raise TypeError(f"{path}.function must be a dictionary")
            arguments = function.get("arguments")
            if not isinstance(arguments, str):
                raise TypeError(f"{path}.function.arguments must be a JSON string")
            try:
                parsed_arguments = json.loads(arguments)
            except json.JSONDecodeError as exc:
                raise RequestContractError(
                    f"{path}.function.arguments must be strict JSON: {exc.msg}"
                ) from exc
            if not isinstance(parsed_arguments, dict):
                raise RequestContractError(
                    f"{path}.function.arguments must encode a JSON object"
                )


def request_summary(request: dict[str, Any]) -> dict[str, Any]:
    """Return a compact, secret-free description of an outgoing request."""

    messages = request.get("messages")
    tools = request.get("tools")
    return {
        "fields": sorted(str(key) for key in request if key != "messages"),
        "model": request.get("model", ""),
        "message_count": len(messages) if isinstance(messages, list) else 0,
        "message_roles": [
            str(message.get("role") or "")
            for message in messages
            if isinstance(message, dict)
        ] if isinstance(messages, list) else [],
        "tool_names": [
            str(item.get("function", {}).get("name") or "")
            for item in tools
            if isinstance(item, dict) and isinstance(item.get("function"), dict)
        ] if isinstance(tools, list) else [],
        "temperature": request.get("temperature"),
        "top_p": request.get("top_p"),
        "max_tokens": request.get("max_tokens"),
        "stream": request.get("stream"),
        "thinking_mode": request.get("thinking_mode"),
    }


__all__ = [
    "NATIVE_REQUEST_FIELDS",
    "REQUEST_FIELD_DESCRIPTIONS",
    "RequestContractError",
    "build_chat_request",
    "validate_chat_request",
    "request_summary",
]
