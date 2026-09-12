"""Core mathematical conversation workflow.

The Reasoner conversation is the source of truth.  The workflow does not
maintain a parallel progress state or a long-term solution draft.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from contextvars import copy_context
import time
from typing import Any, Dict, Mapping

from math_agent.agent_algorithms.agents.thinking.context_assembler import (
    append_assistant_message,
    append_coverage_feedback,
    assemble_reasoning_messages,
)
from math_agent.agent_algorithms.agents.thinking.coverage_check import (
    CoverageCheckerAgent,
    _unavailable_result,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import (
    ReasoningDeadlineReached,
    ReasonerAgent,
    _estimate_message_tokens,
)
from math_agent.agent_algorithms.generation_guard import inspect_generation
from math_agent.agent_algorithms.state import (
    NodeResult,
    answer_finalization_deadline_reached,
    answer_finalization_deadline_seconds,
    emit_runtime_event,
    mark_action_window,
    mark_deadline_reached,
    merge_solve_state,
    module_enabled,
    reasoning_deadline_at,
    refresh_remaining_budget,
)


def _submit_with_runtime_context(
    executor: ThreadPoolExecutor,
    callback: Any,
    /,
    *args: Any,
    **kwargs: Any,
):
    """Run a worker with the current per-item event sink."""

    return executor.submit(copy_context().run, callback, *args, **kwargs)


def _runtime_trace_event(stage: str, event_type: str, content: Dict[str, Any]) -> Dict[str, Any]:
    return {
        "stage": stage,
        "event_type": event_type,
        "content": content,
        "runtime_emitted": True,
    }


def _conversation_messages(problem: str, solve_state: Mapping[str, Any]) -> list[dict[str, Any]]:
    current = solve_state.get("reasoning_messages")
    if isinstance(current, list) and current:
        return [dict(item) for item in current if isinstance(item, Mapping)]
    return assemble_reasoning_messages(problem)


def _latest_assistant(solve_state: Mapping[str, Any]) -> str:
    messages = solve_state.get("reasoning_messages")
    if not isinstance(messages, list):
        return ""
    for item in reversed(messages):
        if isinstance(item, Mapping) and item.get("role") == "assistant":
            content = str(item.get("content") or "").strip()
            if content:
                return content
    return ""


def _request_reasoner(
    *,
    agent: Any,
    problem: str,
    round_number: int,
    messages: list[dict[str, Any]],
    deadline_at: float | None = None,
) -> tuple[Any, str, Dict[str, Any], float]:
    started = time.perf_counter()
    local_state = {
        "used_reasoning_rounds": max(0, int(round_number) - 1),
        "reasoning_messages": messages,
    }
    set_guard = getattr(agent.client, "set_runtime_guard", None)
    clear_guard = getattr(agent.client, "clear_runtime_guard", None)
    if callable(set_guard):
        set_guard(None, deadline_at)
    try:
        response, output, metadata = ReasonerAgent(agent.client, agent.config).reason(
            problem,
            local_state,
            deadline_at=deadline_at,
        )
    finally:
        if callable(clear_guard):
            clear_guard()

    generation_report = metadata.get("generation_report")
    if not isinstance(generation_report, dict):
        generation_report = inspect_generation(
            str(output or ""),
            finish_reason=getattr(response, "finish_reason", ""),
        )
    else:
        generation_report = dict(generation_report)
    generation_report["request_max_tokens"] = int(metadata.get("request_max_tokens") or 0)
    generation_report["initial_reasoning_round"] = bool(metadata.get("initial_reasoning_round"))
    generation_report["tool_call_count"] = int(metadata.get("tool_call_count") or 0)
    generation_report["tool_trace"] = list(metadata.get("tool_trace") or [])
    generation_report["tools_enabled"] = bool(metadata.get("tools_enabled"))
    generation_report["conversation_messages"] = list(
        metadata.get("conversation_messages") or metadata.get("reasoning_messages") or messages
    )
    generation_report["conversation_before_final"] = list(
        metadata.get("conversation_before_final") or messages
    )
    return response, str(output or "").strip(), generation_report, round(
        time.perf_counter() - started,
        3,
    )


def _history_output(report: Mapping[str, Any], fallback: str = "") -> str:
    clean_prefix = str(report.get("clean_prefix") or "").strip()
    if clean_prefix:
        return clean_prefix
    if bool(report.get("generation_degenerated")):
        return ""
    return str(fallback or "").strip()


def _store_reasoning_round(
    *,
    solve_state: Dict[str, Any],
    response: Any,
    output: str,
    generation_report: Dict[str, Any],
    round_number: int,
    request_messages: list[dict[str, Any]],
    reason_elapsed_seconds: float,
) -> Dict[str, Any]:
    """Commit the native protocol messages for one continuous Reasoner turn."""

    finish_reason = str(
        generation_report.get("finish_reason")
        or getattr(response, "finish_reason", "")
        or ""
    ).lower()
    length_truncated = bool(response.was_truncated) or finish_reason in {"length", "token_limit"}
    clean_output = _history_output(generation_report, output)
    if length_truncated:
        base = generation_report.get("conversation_before_final") or request_messages
        messages = append_assistant_message(list(base), clean_output)
    else:
        messages = [
            dict(item)
            for item in list(generation_report.get("conversation_messages") or request_messages)
            if isinstance(item, Mapping)
        ]
        if messages and messages[-1].get("role") == "assistant":
            messages = messages[:-1]
        messages = append_assistant_message(messages, clean_output)

    return merge_solve_state(
        solve_state,
        current_phase="reasoning_in_progress",
        reasoning_messages=messages,
        reasoning_context_tokens=_estimate_message_tokens(messages),
        last_clean_prefix=clean_output,
        last_original_chars=int(generation_report.get("original_chars") or len(output)),
        last_generation_status=str(generation_report.get("generation_status") or "ok"),
        last_generation_degenerated=bool(generation_report.get("generation_degenerated")),
        last_usable_as_history=bool(clean_output),
        reasoning_elapsed_seconds=round(float(reason_elapsed_seconds), 3),
        finish_reason=finish_reason,
        used_reasoning_rounds=int(solve_state.get("used_reasoning_rounds", 0) or 0) + 1,
        next_decision="reason",
    )


def reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Run one Reasoner turn against the existing conversation."""

    node_started = time.monotonic()
    solve_state = _solve_state(state)
    if answer_finalization_deadline_reached(solve_state, finished_at=node_started):
        updated = mark_deadline_reached(solve_state, finished_at=node_started)
        return {"solve_state": refresh_remaining_budget(updated), "trace": []}
    if not module_enabled(solve_state, "reasoning"):
        return {
            "solve_state": refresh_remaining_budget(
                merge_solve_state(solve_state, next_decision="format_answer")
            ),
            "trace": [],
        }

    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    round_number = int(solve_state.get("used_reasoning_rounds", 0) or 0) + 1
    request_messages = _conversation_messages(problem, solve_state)
    deadline_at = reasoning_deadline_at(solve_state)
    reason_timeout = max(0.0, deadline_at - time.monotonic()) if deadline_at else None
    event_name = "initial_reason" if round_number == 1 else "reason"
    started_content = {
        "round": round_number,
        "message_count": len(request_messages),
        "roles": [str(item.get("role") or "") for item in request_messages],
        "context_tokens": _estimate_message_tokens(request_messages),
    }
    emit_runtime_event(f"{event_name}_started", started_content)
    trace: list[Dict[str, Any]] = [
        _runtime_trace_event("reason", f"{event_name}_started", started_content)
    ]
    executor = ThreadPoolExecutor(max_workers=1)
    future = _submit_with_runtime_context(
        executor,
        _request_reasoner,
        agent=agent,
        problem=problem,
        round_number=round_number,
        messages=request_messages,
        deadline_at=deadline_at,
    )
    try:
        response, output, report, elapsed = (
            future.result(timeout=reason_timeout)
            if reason_timeout is not None
            else future.result()
        )
    except (FutureTimeoutError, ReasoningDeadlineReached):
        updated = mark_deadline_reached(solve_state, finished_at=time.monotonic())
        failure_content = {
            "round": round_number,
            "error": "reasoning_deadline_reached",
        }
        emit_runtime_event(
            f"{event_name}_failed",
            failure_content,
        )
        executor.shutdown(wait=False, cancel_futures=True)
        trace.append(_runtime_trace_event("reason", f"{event_name}_failed", failure_content))
        return {"solve_state": refresh_remaining_budget(updated), "trace": trace}
    except Exception as exc:  # noqa: BLE001
        failure_content = {
            "round": round_number,
            "error_type": type(exc).__name__,
            "error": str(exc),
        }
        emit_runtime_event(
            f"{event_name}_failed",
            failure_content,
        )
        executor.shutdown(wait=False, cancel_futures=True)
        updated = merge_solve_state(
            solve_state,
            current_phase="reasoning_failed",
            next_decision="format_answer",
            answer_entry_reason="reasoning_failed",
            reasoning_error=f"{type(exc).__name__}: {exc}",
        )
        trace.append(_runtime_trace_event("reason", f"{event_name}_failed", failure_content))
        return {"solve_state": refresh_remaining_budget(updated), "trace": trace}
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    finished_content = {
        "round": round_number,
        "elapsed_seconds": round(float(elapsed), 3),
        "finish_reason": getattr(response, "finish_reason", ""),
        "output": output,
    }
    emit_runtime_event(
        f"{event_name}_finished",
        finished_content,
    )
    trace.append(_runtime_trace_event("reason", f"{event_name}_finished", finished_content))
    for item in list(report.get("tool_trace") or []):
        if not isinstance(item, Mapping):
            continue
        trace.append(
            _runtime_trace_event(
                "reason",
                "reasoner_tool_call_requested",
                {
                    "round": round_number,
                    "call_id": str(item.get("call_id") or ""),
                    "tool_name": str(item.get("name") or ""),
                    "arguments": dict(item.get("arguments") or {})
                    if isinstance(item.get("arguments"), Mapping)
                    else {},
                },
            )
        )
        trace.append(
            _runtime_trace_event(
                "reason",
                "reasoner_tool_result_attached",
                {
                    "round": round_number,
                    "call_id": str(item.get("call_id") or ""),
                    "tool_name": str(item.get("name") or ""),
                    "result": item.get("result") or {},
                },
            )
        )
    if not output:
        raise RuntimeError("Reasoner returned an empty response.")

    updated = _store_reasoning_round(
        solve_state=solve_state,
        response=response,
        output=output,
        generation_report=report,
        round_number=round_number,
        request_messages=request_messages,
        reason_elapsed_seconds=elapsed,
    )
    updated = merge_solve_state(
        updated,
        problem=problem,
        action_started_at=node_started,
        action_finished_at=time.monotonic(),
    )
    return {"solve_state": refresh_remaining_budget(updated), "trace": trace}


def reasoning_coverage_check_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Check a stopped answer without mutating a parallel solving state."""

    started_at = time.monotonic()
    solve_state = _solve_state(state)
    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    latest = _latest_assistant(solve_state)
    started_content = {
        "round": int(solve_state.get("used_reasoning_rounds", 0) or 0),
        "latest_reasoning_chars": len(latest),
    }
    emit_runtime_event(
        "coverage_check_started",
        started_content,
    )
    trace: list[Dict[str, Any]] = [
        _runtime_trace_event("coverage_check", "coverage_check_started", started_content)
    ]
    try:
        result = CoverageCheckerAgent(agent.client, agent.config).check(
            problem,
            latest_reasoning=latest,
            reasoning_messages=[
                dict(item)
                for item in list(solve_state.get("reasoning_messages", []) or [])
                if isinstance(item, Mapping)
            ],
        )
    except Exception as exc:  # noqa: BLE001
        result = _unavailable_result(f"{type(exc).__name__}: {exc}")
    checker_available = str(result.get("status") or "") != "unavailable"
    status = str(
        result.get("coverage_status")
        or ("sufficient" if result.get("status") == "complete" else "insufficient")
    ).lower()
    if not checker_available:
        status = "unavailable"
    elif status not in {"sufficient", "insufficient"}:
        status = "insufficient"
    record = {
        "coverage_status": status,
        "missing": str(result.get("missing") or result.get("missing_obligation") or "NONE").strip(),
        "reason": str(result.get("reason") or "覆盖检查未能给出可用结论。").strip(),
        "round": int(solve_state.get("used_reasoning_rounds", 0) or 0),
    }
    messages = [dict(item) for item in list(solve_state.get("reasoning_messages", []) or []) if isinstance(item, Mapping)]
    if status in {"insufficient", "unavailable"}:
        messages = append_coverage_feedback(
            messages,
            missing=record["missing"],
            reason=record["reason"],
        )
    next_decision = "format_answer" if status in {"sufficient", "unavailable"} else "reason"
    updated = merge_solve_state(
        solve_state,
        latest_coverage_check=record,
        reasoning_messages=messages,
        reasoning_context_tokens=_estimate_message_tokens(messages),
        coverage_status=status,
        next_decision=next_decision,
        answer_entry_reason="coverage_sufficient" if status == "sufficient" else "",
        coverage_feedback=record["reason"],
        action_started_at=started_at,
        action_finished_at=time.monotonic(),
    )
    finished_content = {
        "round": record["round"],
        "coverage_status": status,
        "missing": record["missing"],
        "reason": record["reason"],
        "next": next_decision,
    }
    emit_runtime_event(
        "coverage_check_completed",
        finished_content,
    )
    trace.append(_runtime_trace_event("coverage_check", "coverage_check_completed", finished_content))
    return {
        "solve_state": refresh_remaining_budget(updated),
        "trace": trace,
    }


def after_reason(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    if str(solve_state.get("next_decision") or "").lower() == "format_answer":
        return "format_answer"
    finish_reason = str(solve_state.get("finish_reason") or "").lower()
    if finish_reason in {"length", "token_limit"}:
        return "length_postprocess"
    if int(solve_state.get("used_reasoning_rounds", 0) or 0) <= 1:
        return "reason"
    if finish_reason == "stop":
        return "coverage_check"
    return "reason"


def length_postprocess_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Record that the cleaned assistant prefix is ready for continuation."""

    del agent
    solve_state = _solve_state(state)
    messages = list(solve_state.get("reasoning_messages", []) or [])
    prefix = str(solve_state.get("last_clean_prefix") or "")
    original_chars = int(solve_state.get("last_original_chars") or 0)
    removed = max(0, original_chars - len(prefix))
    cleaned_content = {
        "round": int(solve_state.get("used_reasoning_rounds", 0) or 0),
        "original_chars": original_chars,
        "clean_prefix_chars": len(prefix),
        "removed_chars": removed,
    }
    emit_runtime_event(
        "length_prefix_cleaned",
        cleaned_content,
    )
    prepared_content = {
        "message_count": len(messages),
        "roles": [str(item.get("role") or "") for item in messages if isinstance(item, Mapping)],
        "context_tokens": _estimate_message_tokens(messages),
        "next": "reason",
    }
    emit_runtime_event(
        "length_continuation_prepared",
        prepared_content,
    )
    updated = merge_solve_state(
        solve_state,
        next_decision="reason",
        current_phase="length_prefix_continuation_prepared",
        reasoning_context_tokens=_estimate_message_tokens(messages),
    )
    return {
        "solve_state": refresh_remaining_budget(updated),
        "trace": [
            _runtime_trace_event("reason", "length_prefix_cleaned", cleaned_content),
            _runtime_trace_event("reason", "length_continuation_prepared", prepared_content),
        ],
    }


def after_length_postprocess(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    return "reason"


def after_material_coverage(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    status = str(solve_state.get("coverage_status") or "insufficient").lower()
    return "format_answer" if status in {"sufficient", "unavailable"} else "reason"


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = [
    "after_length_postprocess",
    "after_material_coverage",
    "after_reason",
    "length_postprocess_node",
    "reason_node",
    "reasoning_coverage_check_node",
]
