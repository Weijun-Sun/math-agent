"""Utilities for preserving the core Reasoner conversation."""

from __future__ import annotations

from typing import Any, Mapping

from .initial_reasoning_agent import build_initial_reasoning_messages


def assemble_reasoning_messages(
    problem: str,
    *,
    round_number: int = 1,
    messages: list[Mapping[str, Any]] | None = None,
    **_: Any,
) -> list[dict[str, Any]]:
    """Return the existing conversation, or create its initial pair.

    The core loop never creates another user message.  This helper remains a
    small public seam for callers that used the old assembler, but it now
    preserves protocol fields such as ``tool_calls`` and ``tool_call_id``.
    """

    del round_number
    if isinstance(messages, list) and messages:
        return [dict(item) for item in messages if isinstance(item, Mapping)]
    return [dict(item) for item in build_initial_reasoning_messages(problem)]


def append_assistant_message(
    messages: list[Mapping[str, Any]] | None,
    content: str,
) -> list[dict[str, Any]]:
    """Append one assistant continuation without introducing a user turn."""

    result = [dict(item) for item in (messages or []) if isinstance(item, Mapping)]
    text = str(content or "").strip()
    if text:
        result.append({"role": "assistant", "content": text})
    return result


__all__ = [
    "append_assistant_message",
    "assemble_reasoning_messages",
]
