"""Provider request-field contract shared by all math-agent layers."""

from __future__ import annotations

from typing import Any


REQUEST_FIELD_DESCRIPTIONS: dict[str, str] = {
    "model": "Model identifier; optional when the client has a configured default.",
    "messages": "Ordered conversation messages, including system, user, assistant, and tool messages.",
    "tools": "Native function schemas exposed to this request; omit when no native tool is available.",
    "tool_choice": "Top-level native tool-selection policy; this solver uses required when tools are exposed.",
    "temperature": "Sampling randomness; use 0 for deterministic planning, code generation, and verification.",
    "top_p": "Nucleus-sampling threshold; use only when the provider-specific policy calls for it.",
    "max_tokens": "Maximum generated output tokens; this is not a conversation or reasoning-round limit.",
    "n": "Number of alternative completions; normally unset because the solver needs one continuation.",
    "stream": "Whether to stream output; keep false for native tool calls on the Intern endpoint.",
    "thinking_mode": "Intern-specific top-level switch: false requests fast mode and true enables model thinking; never nest it under extra_body.",
}

NATIVE_REQUEST_FIELDS = frozenset(REQUEST_FIELD_DESCRIPTIONS)
DEFAULT_TOOL_CHOICE = "required"


def build_chat_request(
    messages: list[dict[str, Any]],
    *,
    model: str | None = None,
    n: int | None = None,
    tools: list[dict[str, Any]] | None = None,
    tool_choice: Any = None,
    temperature: float | None = None,
    top_p: float | None = None,
    max_tokens: int | None = None,
    stream: bool = False,
    thinking_mode: bool | None = None,
) -> dict[str, Any]:
    """Build the normalized request shape used by every model layer."""

    request: dict[str, Any] = {
        "messages": messages,
        "stream": bool(stream),
    }
    resolved_tool_choice = tool_choice
    if tools and resolved_tool_choice is None:
        resolved_tool_choice = DEFAULT_TOOL_CHOICE

    optional_values = {
        "model": model,
        "n": n,
        "tools": tools,
        "tool_choice": resolved_tool_choice,
        "temperature": temperature,
        "top_p": top_p,
        "max_tokens": max_tokens,
        "thinking_mode": None if thinking_mode is None else bool(thinking_mode),
    }
    request.update({key: value for key, value in optional_values.items() if value is not None})
    return request


def validate_chat_request(request: dict[str, Any]) -> dict[str, Any]:
    """Validate the single provider request shape before transport."""

    if not isinstance(request, dict):
        raise TypeError("chat request must be a dictionary")
    unknown = sorted(set(request).difference(NATIVE_REQUEST_FIELDS))
    if unknown:
        raise ValueError(f"unsupported chat request fields: {unknown}")
    if not isinstance(request.get("messages"), list) or not request["messages"]:
        raise ValueError("chat request requires a non-empty messages list")
    if request.get("stream") is not False:
        raise ValueError("the solver transport requires stream=false")
    if "tool_choice" in request and not request.get("tools"):
        raise ValueError("tool_choice requires a non-empty tools list")
    return request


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
        "tool_choice": request.get("tool_choice"),
        "thinking_mode": request.get("thinking_mode"),
    }


__all__ = [
    "NATIVE_REQUEST_FIELDS",
    "REQUEST_FIELD_DESCRIPTIONS",
    "DEFAULT_TOOL_CHOICE",
    "build_chat_request",
    "validate_chat_request",
    "request_summary",
]
