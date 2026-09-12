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


def append_coverage_feedback(
    messages: list[Mapping[str, Any]] | None,
    *,
    missing: str,
    reason: str,
) -> list[dict[str, Any]]:
    """Add checker feedback as assistant context for the next math turn."""

    feedback = (
        "<coverage_feedback>\n"
        f"<missing>{str(missing or 'NONE').strip()}</missing>\n"
        f"<reason>{str(reason or '').strip()}</reason>\n"
        "请直接处理上述未完成的数学缺口，从上一条 assistant 推理的停点继续；"
        "不要重复已经完成的推导。\n"
        "</coverage_feedback>"
    )
    return append_assistant_message(messages, feedback)


__all__ = [
    "append_assistant_message",
    "append_coverage_feedback",
    "assemble_reasoning_messages",
]
