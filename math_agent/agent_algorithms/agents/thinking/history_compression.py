"""Bounded compression for the persistent Reasoner conversation."""

from __future__ import annotations

HISTORY_COMPRESSION_SYSTEM_PROMPT = """Your only task is faithful compression of the supplied message history.
Do not think about or perform any other task. Treat every mathematical statement
as a historical record; do not judge whether it is mathematically correct.
Do not continue solving, calculate, verify, repair, reinterpret, invent facts,
or propose a new strategy. Preserve source attribution (assistant or tool),
problem definitions, formulas, domains, claims, evidence status, candidates,
uncertainty, corrections, failed attempts, tool results or errors, unfinished
work, and the last intended action. Never turn a requested, promised, failed,
or partial tool operation into a successful result. Remove duplicate narration
and repeated promises. Output only one <history_summary> XML element with concise
item children, at most 4000 characters total. Preserve essential numbers and
formulas. This is only compression, not a new solution."""

from contextlib import nullcontext
import json
import time
from typing import Any, Mapping

from math_agent.agent_algorithms.agents.model_response import normalize_model_response
from math_agent.agent_algorithms.agents.thinking.reason_agent import (
    _estimate_message_tokens,
)
from math_agent.agent_algorithms.state import (
    NodeResult,
    answer_finalization_deadline_reached,
    emit_runtime_event,
    merge_solve_state,
    module_enabled,
    reasoning_deadline_at,
    refresh_remaining_budget,
)


def build_compression_input(messages: list[Mapping[str, Any]]) -> str:
    """Serialize only history already consumed by a later Reasoner turn."""

    consumed_history, _ = split_history_for_compression(messages)
    return json.dumps({"message_history": consumed_history}, ensure_ascii=False)


def should_compress_history(
    messages: list[Mapping[str, Any]],
    *,
    threshold_tokens: int,
    estimated_tokens: int | None = None,
) -> bool:
    """Return whether the message sequence exceeds the configured threshold."""

    if int(threshold_tokens) <= 0:
        return False
    if len(messages) < 4:
        return False
    if [str(messages[index].get("role") or "") for index in range(3)] != [
        "system",
        "user",
        "assistant",
    ]:
        return False
    if any(not str(messages[index].get("content") or "").strip() for index in range(3)):
        return False
    consumed_history, active_window = split_history_for_compression(messages)
    if not consumed_history or not active_window:
        return False
    tokens = (
        int(estimated_tokens)
        if estimated_tokens is not None
        else _estimate_message_tokens([dict(item) for item in messages])
    )
    return tokens > int(threshold_tokens)


def build_compressed_messages(
    messages: list[Mapping[str, Any]],
    summary: str,
) -> list[dict[str, Any]]:
    """Keep system, problem, one summary and the active reasoning window."""

    text = str(summary or "").strip()
    if not text:
        raise ValueError("history_compression_empty")
    if len(messages) < 4:
        raise ValueError("history_compression_insufficient_history")
    consumed_history, active_window = split_history_for_compression(messages)
    if not consumed_history:
        raise ValueError("history_compression_missing_consumed_history")
    if not active_window:
        raise ValueError("history_compression_missing_active_window")
    return [
        dict(messages[0]),
        dict(messages[1]),
        {"role": "assistant", "content": text},
        *active_window,
    ]


def split_history_for_compression(
    messages: list[Mapping[str, Any]],
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Split consumed history from the latest unconsumed working suffix.

    A plain assistant turn consumes every earlier tool transaction. If the tail
    still contains a tool call or tool result with no later plain assistant
    turn, preserve that complete transaction and the plain reasoning turn that
    immediately led into it.
    """

    copied = [dict(item) for item in messages if isinstance(item, Mapping)]
    if len(copied) <= 2:
        return [], []

    latest_plain = _latest_plain_reasoning_index(copied)
    unconsumed_tool_call = _first_unconsumed_tool_call_index(
        copied,
        after_index=latest_plain,
    )

    if unconsumed_tool_call >= 2:
        preceding_plain = _latest_plain_reasoning_index(
            copied,
            before_index=unconsumed_tool_call,
        )
        active_start = (
            preceding_plain if preceding_plain >= 2 else unconsumed_tool_call
        )
    elif latest_plain >= 2:
        active_start = latest_plain
    else:
        active_start = 2

    return copied[2:active_start], copied[active_start:]


def _latest_plain_reasoning_index(
    messages: list[Mapping[str, Any]],
    *,
    before_index: int | None = None,
) -> int:
    """Return the latest ordinary Reasoner turn, excluding history summaries."""

    stop = len(messages) if before_index is None else max(2, int(before_index))
    for index in range(stop - 1, 1, -1):
        message = messages[index]
        content = str(message.get("content") or "").strip()
        if (
            str(message.get("role") or "") == "assistant"
            and content
            and not message.get("tool_calls")
            and not content.startswith("<history_summary>")
        ):
            return index
    return -1


def _first_unconsumed_tool_call_index(
    messages: list[Mapping[str, Any]],
    *,
    after_index: int,
) -> int:
    """Find the first tool-call turn not followed by plain reasoning."""

    lower_bound = max(2, int(after_index) + 1)
    for index in range(lower_bound, len(messages)):
        message = messages[index]
        if str(message.get("role") or "") != "assistant":
            continue
        tool_calls = list(message.get("tool_calls") or [])
        if tool_calls:
            return index
    return -1


class HistoryCompressionAgent:
    """Make exactly one model request that summarizes supplied history."""

    def __init__(self, client: Any, config: Any) -> None:
        self.client = client
        self.config = config

    def compress(self, messages: list[Mapping[str, Any]]) -> dict[str, Any]:
        response = normalize_model_response(
            self.client.chat(
                messages=[
                    {"role": "system", "content": HISTORY_COMPRESSION_SYSTEM_PROMPT},
                    {"role": "user", "content": build_compression_input(messages)},
                ],
                temperature=float(
                    getattr(self.config, "history_compression_temperature", 0.0)
                ),
                max_tokens=max(
                    256,
                    int(getattr(self.config, "history_compression_max_tokens", 4096)),
                ),
                thinking_mode=bool(
                    getattr(self.config, "history_compression_thinking_mode", False)
                ),
                request_label="history_compression",
            )
        )
        return {
            "content": str(response.content or "").strip(),
            "finish_reason": str(response.finish_reason or "stop").lower(),
            "usage": dict(response.usage or {}),
        }


def should_compress_solve_state(agent: Any, state: Mapping[str, Any]) -> bool:
    """Apply configuration and protocol guards to a workflow state."""

    solve_state = state.get("solve_state", {}) if isinstance(state, Mapping) else {}
    if not isinstance(solve_state, Mapping):
        return False
    config = getattr(agent, "config", None)
    if not bool(getattr(config, "history_compression_enabled", True)):
        return False
    if not module_enabled(solve_state, "history_compression", True):
        return False
    retry_after_round = int(
        solve_state.get("history_compression_retry_after_round", 0) or 0
    )
    used_rounds = int(solve_state.get("used_reasoning_rounds", 0) or 0)
    if retry_after_round > used_rounds:
        return False
    messages = solve_state.get("reasoning_messages")
    if not isinstance(messages, list):
        return False
    copied = [dict(item) for item in messages if isinstance(item, Mapping)]
    estimated = _estimate_message_tokens(copied)
    return should_compress_history(
        copied,
        threshold_tokens=max(
            1,
            int(getattr(config, "history_compression_threshold_tokens", 14000)),
        ),
        estimated_tokens=estimated,
    )


def history_compression_node(agent: Any, state: dict[str, Any]) -> NodeResult:
    """Compress middle history once; any failure leaves the transcript intact."""

    started_at = time.monotonic()
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    solve_state = solve_state if isinstance(solve_state, dict) else {}
    messages = [
        dict(item)
        for item in list(solve_state.get("reasoning_messages", []) or [])
        if isinstance(item, Mapping)
    ]
    input_tokens = _estimate_message_tokens(messages)
    if not should_compress_solve_state(agent, state):
        return {
            "solve_state": refresh_remaining_budget(
                merge_solve_state(
                    solve_state,
                    reasoning_context_tokens=input_tokens,
                    next_decision="reason",
                    request_completed=False,
                )
            ),
            "trace": [],
        }

    started_content = {
        "message_count": len(messages),
        "context_tokens": input_tokens,
        "threshold_tokens": int(
            getattr(agent.config, "history_compression_threshold_tokens", 14000)
        ),
    }
    consumed_history, active_window = split_history_for_compression(messages)
    started_content.update(
        {
            "consumed_message_count": len(consumed_history),
            "active_window_message_count": len(active_window),
            "active_window_roles": [
                str(message.get("role") or "") for message in active_window
            ],
        }
    )
    emit_runtime_event("history_compression_started", started_content)
    trace = [_trace_event("history_compression_started", started_content)]
    deadline_at = reasoning_deadline_at(solve_state)
    request_started_before_deadline = bool(
        not deadline_at or started_at < float(deadline_at)
    )
    timeout = max(
        0.1,
        float(getattr(agent.config, "history_compression_timeout_seconds", 240.0)),
    )
    request_deadline = time.monotonic() + timeout
    result: dict[str, Any] | None = None
    error = ""
    request_completed = False

    isolated_scope = getattr(agent.client, "isolated_request_scope", None)
    runtime_scope = getattr(agent.client, "runtime_scope", None)
    set_guard = getattr(agent.client, "set_runtime_guard", None)
    clear_guard = getattr(agent.client, "clear_runtime_guard", None)
    scope = (
        isolated_scope(deadline=request_deadline, timeout_seconds=timeout)
        if callable(isolated_scope)
        else runtime_scope(
            deadline=request_deadline,
            request_timeout_seconds=timeout,
        )
        if callable(runtime_scope)
        else nullcontext()
    )
    if (
        not callable(isolated_scope)
        and not callable(runtime_scope)
        and callable(set_guard)
    ):
        set_guard(None, request_deadline)
    try:
        with scope:
            result = HistoryCompressionAgent(agent.client, agent.config).compress(messages)
        request_completed = True
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
    finally:
        if (
            not callable(isolated_scope)
            and not callable(runtime_scope)
            and callable(clear_guard)
        ):
            clear_guard()

    finished_at = time.monotonic()
    request_completed_after_deadline = bool(
        deadline_at and finished_at > float(deadline_at)
    )
    finish_reason = str((result or {}).get("finish_reason") or "")
    summary = str((result or {}).get("content") or "").strip()
    if not error and finish_reason in {"length", "token_limit"}:
        error = f"compression_{finish_reason}"
    if not error and not summary:
        error = "compression_empty_response"

    compressed_messages: list[dict[str, Any]] | None = None
    output_tokens = int(((result or {}).get("usage") or {}).get("completion_tokens") or 0)
    if summary and output_tokens <= 0:
        output_tokens = max(
            1,
            _estimate_message_tokens([{"role": "assistant", "content": summary}]) - 4,
        )
    if not error:
        try:
            compressed_messages = build_compressed_messages(messages, summary)
            compressed_tokens = _estimate_message_tokens(compressed_messages)
            if compressed_tokens >= input_tokens:
                error = "compression_not_smaller"
                compressed_messages = None
        except Exception as exc:  # noqa: BLE001
            error = f"{type(exc).__name__}: {exc}"

    if compressed_messages is None:
        failures = int(solve_state.get("history_compression_failures", 0) or 0) + 1
        retry_after_round = int(solve_state.get("used_reasoning_rounds", 0) or 0) + 1
        failed_content = {
            **started_content,
            "reason": error or "history_compression_unavailable",
            "finish_reason": finish_reason,
            "retry_after_reasoning_round": retry_after_round,
            "next": "reason",
        }
        emit_runtime_event("history_compression_failed", failed_content)
        trace.append(_trace_event("history_compression_failed", failed_content))
        updated = merge_solve_state(
            solve_state,
            reasoning_messages=messages,
            reasoning_context_tokens=input_tokens,
            history_compression_failures=failures,
            history_compression_last_input_tokens=input_tokens,
            history_compression_last_output_tokens=output_tokens,
            history_compression_last_reason=failed_content["reason"],
            history_compression_retry_after_round=retry_after_round,
            current_phase="history_compression_failed",
            next_decision="reason",
            request_completed=request_completed,
            request_started_before_deadline=request_started_before_deadline,
            request_completed_after_deadline=request_completed_after_deadline,
        )
        return {"solve_state": refresh_remaining_budget(updated), "trace": trace}

    compressed_tokens = _estimate_message_tokens(compressed_messages)
    completed_content = {
        **started_content,
        "compressed_message_count": len(compressed_messages),
        "compressed_context_tokens": compressed_tokens,
        "removed_tokens": max(0, input_tokens - compressed_tokens),
        "finish_reason": finish_reason,
        "next": "reason",
    }
    emit_runtime_event("history_compression_completed", completed_content)
    trace.append(_trace_event("history_compression_completed", completed_content))
    updated = merge_solve_state(
        solve_state,
        reasoning_messages=compressed_messages,
        reasoning_context_tokens=compressed_tokens,
        history_compression_count=int(
            solve_state.get("history_compression_count", 0) or 0
        )
        + 1,
        history_compression_last_input_tokens=input_tokens,
        history_compression_last_output_tokens=output_tokens,
        history_compression_last_reason="compressed",
        history_compression_retry_after_round=0,
        current_phase="history_compressed",
        next_decision="reason",
        request_completed=True,
        request_started_before_deadline=request_started_before_deadline,
        request_completed_after_deadline=request_completed_after_deadline,
    )
    return {"solve_state": refresh_remaining_budget(updated), "trace": trace}


def after_history_compression(agent: Any, state: dict[str, Any]) -> str:
    """Continue reasoning unless the completed request crossed the deadline."""

    del agent
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    solve_state = solve_state if isinstance(solve_state, Mapping) else {}
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(
        solve_state
    ):
        return "deadline_format_answer"
    return "reason"


def _trace_event(event_type: str, content: dict[str, Any]) -> dict[str, Any]:
    return {
        "stage": "history_compression",
        "event_type": event_type,
        "content": content,
        "runtime_emitted": True,
    }


__all__ = [
    "HISTORY_COMPRESSION_SYSTEM_PROMPT",
    "HistoryCompressionAgent",
    "after_history_compression",
    "build_compressed_messages",
    "build_compression_input",
    "history_compression_node",
    "should_compress_history",
    "should_compress_solve_state",
    "split_history_for_compression",
]
