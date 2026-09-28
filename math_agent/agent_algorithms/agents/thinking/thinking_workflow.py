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
from math_agent.agent_algorithms.agents.thinking.solving_state_maintainer.problem_modeling_agent import (
    ProblemModelingAgent,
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
    reasoner_empty_response_streak: int = 0,
    deadline_at: float | None = None,
) -> tuple[Any, str, Dict[str, Any], float]:
    started = time.perf_counter()
    local_state = {
        "used_reasoning_rounds": max(0, int(round_number) - 1),
        "reasoning_messages": messages,
        "reasoner_empty_response_streak": max(0, int(reasoner_empty_response_streak)),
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
    generation_report["response_empty"] = bool(metadata.get("response_empty"))
    generation_report["provider_response_empty"] = bool(
        metadata.get("provider_response_empty")
    )
    generation_report["preserved_text_after_empty_response"] = bool(
        metadata.get("preserved_text_after_empty_response")
    )
    generation_report["response_empty_reason"] = str(
        metadata.get("response_empty_reason") or ""
    )
    generation_report["compute_tool_available"] = bool(
        metadata.get("compute_tool_available")
    )
    generation_report["compute_tool_calls_requested"] = int(
        metadata.get("compute_tool_calls_requested") or 0
    )
    generation_report["reasoner_empty_response_streak"] = int(
        metadata.get("reasoner_empty_response_streak") or 0
    )
    generation_report["conversation_messages"] = list(
        metadata.get("conversation_messages") or metadata.get("reasoning_messages") or messages
    )
    generation_report["conversation_before_final"] = list(
        metadata.get("conversation_before_final") or messages
    )
    return response, str(output or ""), generation_report, round(
        time.perf_counter() - started,
        3,
    )


def _generation_clean_output(report: Mapping[str, Any], fallback: str = "") -> str:
    clean_prefix = str(report.get("clean_prefix") or "").strip()
    finish_reason = str(report.get("finish_reason") or "").lower()
    needs_cleanup = bool(
        report.get("generation_degenerated")
        or report.get("clean_reason")
        or finish_reason in {"length", "token_limit"}
    )
    # ``inspect_generation`` always supplies the normalized prefix for a
    # non-empty response.  Use it even when no degeneration was found so
    # leading/trailing transport whitespace never becomes conversation state.
    if clean_prefix:
        return clean_prefix
    return str(fallback or "").strip() if not needs_cleanup else ""


def _history_output(
    report: Mapping[str, Any],
    fallback: str = "",
    *,
    round_number: int = 0,
) -> str:
    """Return the cleaned assistant text that belongs in the main conversation.

    The first-round modeling extract is a control-layer record.  It must not
    replace the assistant turn in the continuous conversation, otherwise the
    next Reasoner turn loses valid first-round context and the stored protocol
    no longer reflects what the model actually said.
    """

    del round_number
    clean_output = _generation_clean_output(report, fallback)
    return clean_output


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
    clean_output = _history_output(
        generation_report,
        output,
        round_number=round_number,
    )
    modeling_output = (
        ProblemModelingAgent().extract(clean_output)
        if round_number == 1 and clean_output
        else ""
    )
    if length_truncated:
        base = generation_report.get("conversation_before_final") or request_messages
        messages = (
            append_assistant_message(list(base), clean_output)
            if clean_output
            else [dict(item) for item in base if isinstance(item, Mapping)]
        )
    else:
        messages = [
            dict(item)
            for item in list(generation_report.get("conversation_messages") or request_messages)
            if isinstance(item, Mapping)
        ]
        if messages and messages[-1].get("role") == "assistant" and not messages[-1].get("tool_calls"):
            if clean_output:
                messages[-1] = {**messages[-1], "content": clean_output}
            else:
                messages.pop()
        elif clean_output:
            messages = append_assistant_message(messages, clean_output)

    return merge_solve_state(
        solve_state,
        current_phase="reasoning_in_progress",
        reasoning_messages=messages,
        problem_modeling=(modeling_output if round_number == 1 else None),
        reasoning_context_tokens=_estimate_message_tokens(messages),
        last_clean_prefix=clean_output,
        last_original_chars=int(generation_report.get("original_chars") or len(output)),
        last_generation_status=str(generation_report.get("generation_status") or "ok"),
        last_generation_degenerated=bool(generation_report.get("generation_degenerated")),
        last_usable_as_history=bool(clean_output),
        reasoner_empty_response_streak=int(
            generation_report.get("reasoner_empty_response_streak") or 0
        ),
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
        "attempt": int(solve_state.get("reasoner_empty_response_streak", 0) or 0) + 1,
        "message_count": len(request_messages),
        "roles": [str(item.get("role") or "") for item in request_messages],
        "context_tokens": _estimate_message_tokens(request_messages),
        "compute_tool_available": round_number > 1,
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
        reasoner_empty_response_streak=int(
            solve_state.get("reasoner_empty_response_streak", 0) or 0
        ),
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

    generation_clean_output = _generation_clean_output(report, output)
    effective_clean_output = _history_output(
        report,
        output,
        round_number=round_number,
    )
    finished_content = {
        "round": round_number,
        "elapsed_seconds": round(float(elapsed), 3),
        "finish_reason": getattr(response, "finish_reason", ""),
        "output": output,
        "raw_chars": len(output),
        "clean_chars": len(generation_clean_output),
        "history_chars": len(effective_clean_output),
        "generation_removed_chars": max(0, len(output) - len(generation_clean_output)),
        "removed_chars": max(0, len(output) - len(effective_clean_output)),
        "repeat_count": int(report.get("repeat_count") or 0),
        "clean_reason": str(report.get("clean_reason") or ""),
    }
    emit_runtime_event(
        f"{event_name}_finished",
        finished_content,
    )
    trace.append(_runtime_trace_event("reason", f"{event_name}_finished", finished_content))
    if round_number == 1 and effective_clean_output:
        modeling_output = ProblemModelingAgent().extract(effective_clean_output)
        modeling_content = {
            "round": round_number,
            "method": "control_layer_modeling_extract",
            "raw_chars": len(output),
            "generation_clean_chars": len(generation_clean_output),
            "history_chars": len(effective_clean_output),
            "modeling_chars": len(modeling_output),
            "generation_removed_chars": max(0, len(output) - len(generation_clean_output)),
            "modeling_removed_chars": max(0, len(effective_clean_output) - len(modeling_output)),
            "removed_chars": max(0, len(output) - len(modeling_output)),
            "content": modeling_output,
        }
        emit_runtime_event("initial_modeling_extracted", modeling_content)
        trace.append(
            _runtime_trace_event(
                "initial_reason",
                "initial_modeling_extracted",
                modeling_content,
            )
        )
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
    if not output.strip():
        empty_streak = int(report.get("reasoner_empty_response_streak") or 1)
        if empty_streak >= 2:
            if report.get("tool_trace"):
                # A provider may return an empty follow-up after a successful
                # tool exchange. Persist the native assistant/tool protocol
                # before ending the bounded retry window; otherwise the tool
                # result disappears from the core conversation.
                empty_report = dict(report)
                empty_report["finish_reason"] = "empty_response"
                updated = _store_reasoning_round(
                    solve_state=solve_state,
                    response=response,
                    output="",
                    generation_report=empty_report,
                    round_number=round_number,
                    request_messages=request_messages,
                    reason_elapsed_seconds=elapsed,
                )
                updated = merge_solve_state(
                    updated,
                    problem=problem,
                    current_phase="reasoning_empty_response_exhausted",
                    next_decision="format_answer",
                    finish_reason="empty_response",
                    reasoner_empty_response_streak=empty_streak,
                    answer_entry_reason="reasoner_empty_response_exhausted",
                    action_started_at=node_started,
                    action_finished_at=time.monotonic(),
                )
                failure_content = {
                    "round": round_number,
                    "consecutive_empty_rounds": empty_streak,
                    "reason": "Reasoner returned no follow-up text after preserving a tool result.",
                    "empty_response_reason": str(
                        report.get("response_empty_reason") or "unknown_empty_response"
                    ),
                    "finish_reason": str(getattr(response, "finish_reason", "") or ""),
                    "tool_result_preserved": True,
                }
                emit_runtime_event("reason_empty_response_exhausted", failure_content)
                trace.append(
                    _runtime_trace_event(
                        "reason",
                        "reason_empty_response_exhausted",
                        failure_content,
                    )
                )
                return {"solve_state": refresh_remaining_budget(updated), "trace": trace}
            failure_content = {
                "round": round_number,
                "consecutive_empty_rounds": empty_streak,
                "reason": "Reasoner returned no text or tool call after bounded retries.",
                "empty_response_reason": str(
                    report.get("response_empty_reason") or "unknown_empty_response"
                ),
                "finish_reason": str(getattr(response, "finish_reason", "") or ""),
                "usage": dict(getattr(response, "usage", {}) or {}),
            }
            emit_runtime_event("reason_empty_response_exhausted", failure_content)
            trace.append(
                _runtime_trace_event(
                    "reason",
                    "reason_empty_response_exhausted",
                    failure_content,
                )
            )
            updated = merge_solve_state(
                solve_state,
                problem=problem,
                current_phase="reasoning_empty_response_exhausted",
                next_decision="format_answer",
                finish_reason="empty_response",
                reasoner_empty_response_streak=empty_streak,
                answer_entry_reason="reasoner_empty_response_exhausted",
                action_started_at=node_started,
                action_finished_at=time.monotonic(),
            )
            return {"solve_state": refresh_remaining_budget(updated), "trace": trace}

        if report.get("tool_trace"):
            empty_report = dict(report)
            empty_report["finish_reason"] = "empty_response"
            updated = _store_reasoning_round(
                solve_state=solve_state,
                response=response,
                output="",
                generation_report=empty_report,
                round_number=round_number,
                request_messages=request_messages,
                reason_elapsed_seconds=elapsed,
            )
            updated = merge_solve_state(
                updated,
                problem=problem,
                current_phase="tool_result_preserved_after_empty_response",
                next_decision="reason",
                finish_reason="empty_response",
                reasoner_empty_response_streak=empty_streak,
                action_started_at=node_started,
                action_finished_at=time.monotonic(),
            )
        else:
            updated = merge_solve_state(
                solve_state,
                problem=problem,
                current_phase="reasoning_empty_response",
                next_decision="reason",
                finish_reason="empty_response",
                reasoner_empty_response_streak=empty_streak,
                action_started_at=node_started,
                action_finished_at=time.monotonic(),
            )
        return {"solve_state": refresh_remaining_budget(updated), "trace": trace}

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
    next_decision = "format_answer" if status in {"sufficient", "unavailable"} else "reason"
    updated = merge_solve_state(
        solve_state,
        latest_coverage_check=record,
        coverage_status=status,
        next_decision=next_decision,
        answer_entry_reason="coverage_sufficient" if status == "sufficient" else "",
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
