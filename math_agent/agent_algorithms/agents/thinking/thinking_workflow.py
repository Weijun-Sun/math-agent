"""Core mathematical conversation workflow.

The Reasoner conversation is the source of mathematical truth.  A bounded
macro state stores search-control decisions but never replaces proof text or
acts as a long-term solution draft.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from contextlib import nullcontext
from contextvars import copy_context
import hashlib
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
from math_agent.agent_algorithms.agents.thinking.macro_control import (
    MacroControllerAgent,
    merge_macro_state,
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


def _macro_control_is_worth_calling(agent: Any, solve_state: Mapping[str, Any]) -> bool:
    """Run state extraction only for a usable truncated Reasoner prefix."""

    config = getattr(agent, "config", None)
    if not bool(getattr(config, "macro_controller_enabled", True)):
        return False
    if not module_enabled(solve_state, "macro_control", True):
        return False
    failures = int(solve_state.get("macro_controller_failures", 0) or 0)
    max_attempts = max(
        0, int(getattr(config, "macro_controller_max_attempts", 1))
    )
    if failures >= max_attempts:
        return False
    prefix = " ".join(str(solve_state.get("last_clean_prefix") or "").split()).strip()
    if not prefix:
        return False
    signature = hashlib.sha256(prefix.encode("utf-8")).hexdigest()[:24]
    return signature != str(solve_state.get("macro_last_input_signature") or "")


def _request_reasoner(
    *,
    agent: Any,
    problem: str,
    round_number: int,
    messages: list[dict[str, Any]],
    reasoner_empty_response_streak: int = 0,
    macro_state: Mapping[str, Any] | None = None,
    latest_coverage_check: Mapping[str, Any] | None = None,
    reasoning_started_at: float | None = None,
    deadline_at: float | None = None,
) -> tuple[Any, str, Dict[str, Any], float]:
    started = time.perf_counter()
    local_state = {
        "used_reasoning_rounds": max(0, int(round_number) - 1),
        "reasoning_messages": messages,
        "reasoner_empty_response_streak": max(0, int(reasoner_empty_response_streak)),
        "macro_state": dict(macro_state or {}),
        "latest_coverage_check": dict(latest_coverage_check or {}),
        "reasoning_started_at": reasoning_started_at or 0.0,
    }
    request_timeout = max(
        0.1,
        float(agent.config.reasoner_request_timeout_seconds),
    )
    runtime_scope = getattr(agent.client, "runtime_scope", None)
    isolated_scope = getattr(agent.client, "isolated_request_scope", None)
    set_guard = getattr(agent.client, "set_runtime_guard", None)
    clear_guard = getattr(agent.client, "clear_runtime_guard", None)
    if callable(isolated_scope) and deadline_at is not None:
        # Admission is checked by ReasonerAgent before chat(). Once this
        # request starts, give it its own request budget and judge lateness
        # only after the provider returns.
        guard = isolated_scope(
            deadline=time.monotonic() + request_timeout,
            timeout_seconds=request_timeout,
        )
    else:
        guard = (
            runtime_scope(
                deadline=float(deadline_at),
                request_timeout_seconds=request_timeout,
            )
            if callable(runtime_scope) and deadline_at is not None
            else nullcontext()
        )
    if not callable(runtime_scope) and callable(set_guard):
        set_guard(None, deadline_at)
    try:
        with guard:
            response, output, metadata = ReasonerAgent(
                agent.client, agent.config
            ).reason(
                problem,
                local_state,
                deadline_at=deadline_at,
            )
    finally:
        if not callable(runtime_scope) and callable(clear_guard):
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
    generation_report["request_timeout_seconds"] = request_timeout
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
    generation_report["repeated_response_retry_used"] = bool(
        metadata.get("repeated_response_retry_used")
    )
    generation_report["repeated_response_retry_suppressed"] = bool(
        metadata.get("repeated_response_retry_suppressed")
    )
    for timing_key in (
        "request_completed",
        "request_started_before_deadline",
        "request_completed_after_deadline",
        "atomic_task_started",
        "atomic_task_started_before_deadline",
        "atomic_task_completed",
        "atomic_task_completed_after_deadline",
    ):
        generation_report[timing_key] = bool(metadata.get(timing_key))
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


def _merge_tool_trace(
    solve_state: Mapping[str, Any],
    new_trace: Any,
) -> dict[str, Any]:
    """Persist tool evidence and derive one cumulative integrity summary."""

    previous = [
        dict(item)
        for item in list(solve_state.get("tool_trace", []) or [])
        if isinstance(item, Mapping)
    ]
    additions = [
        dict(item)
        for item in list(new_trace or [])
        if isinstance(item, Mapping)
    ]
    # A node can be committed once more while recovering an empty provider
    # response.  Call IDs are stable within a conversation, so avoid creating
    # duplicate accounting records while retaining every distinct request.
    seen = {
        str(item.get("call_id") or "")
        for item in previous
        if str(item.get("call_id") or "").strip()
    }
    combined = list(previous)
    for item in additions:
        call_id = str(item.get("call_id") or "").strip()
        if call_id and call_id in seen:
            continue
        if call_id:
            seen.add(call_id)
        combined.append(item)

    attempts = len(combined)
    def result_mapping(item: Mapping[str, Any]) -> Mapping[str, Any]:
        value = item.get("result")
        return value if isinstance(value, Mapping) else {}

    successes = sum(
        1 for item in combined
        if str(result_mapping(item).get("status") or "").lower() == "success"
    )
    failures = max(0, attempts - successes)
    reused = sum(1 for item in combined if bool(item.get("reused")))
    protocol_errors = sum(
        1
        for item in combined
        if isinstance(item.get("result"), Mapping)
        and (
            bool(item["result"].get("missing_parameters"))
            or str(item["result"].get("rejection_reason") or "")
            == "missing_tool_parameters"
        )
    )
    unresolved: list[str] = []
    for item in reversed(combined):
        result = item.get("result")
        if not isinstance(result, Mapping) or str(result.get("status") or "").lower() == "success":
            continue
        values = result.get("remaining_obligations") or result.get("rejection_reason")
        if not isinstance(values, (list, tuple, set)):
            values = [values]
        unresolved.extend(str(value).strip() for value in values if str(value).strip())
        if unresolved:
            break
    return {
        "tool_trace": combined,
        "compute_attempt_count": attempts,
        "compute_failure_count": failures,
        "compute_validated_count": successes,
        "compute_call_requested_count": attempts,
        "compute_call_success_count": successes,
        "compute_call_error_count": failures,
        "compute_call_reused_count": reused,
        "compute_call_duplicate_count": max(0, len(previous) + len(additions) - attempts),
        "compute_call_protocol_error_count": protocol_errors,
        "compute_call_stability": round(successes / attempts, 4) if attempts else None,
        "compute_last_status": (
            str(result_mapping(combined[-1]).get("status") or "")
            if combined
            else ""
        ),
        "compute_last_error": (
            str(result_mapping(combined[-1]).get("rejection_reason") or "")
            if combined
            else ""
        ),
        "compute_unresolved_obligations": list(dict.fromkeys(unresolved)),
    }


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
        reasoner_repeat_retry_used=bool(
            solve_state.get("reasoner_repeat_retry_used")
            or generation_report.get("repeated_response_retry_used")
        ),
        reasoning_elapsed_seconds=round(float(reason_elapsed_seconds), 3),
        finish_reason=finish_reason,
        request_completed=bool(generation_report.get("request_completed")),
        request_started_before_deadline=bool(
            generation_report.get("request_started_before_deadline")
        ),
        request_completed_after_deadline=bool(
            generation_report.get("request_completed_after_deadline")
        ),
        atomic_task_started=bool(generation_report.get("atomic_task_started")),
        atomic_task_started_before_deadline=bool(
            generation_report.get("atomic_task_started_before_deadline")
        ),
        atomic_task_completed=bool(generation_report.get("atomic_task_completed")),
        atomic_task_completed_after_deadline=bool(
            generation_report.get("atomic_task_completed_after_deadline")
        ),
        used_reasoning_rounds=int(solve_state.get("used_reasoning_rounds", 0) or 0) + 1,
        next_decision="reason",
        **_merge_tool_trace(
            solve_state,
            generation_report.get("tool_trace") or [],
        ),
    )


def _merge_request_timing(
    solve_state: Dict[str, Any], generation_report: Mapping[str, Any]
) -> Dict[str, Any]:
    """Persist request timing even when the provider returned no text."""

    return merge_solve_state(
        solve_state,
        request_completed=bool(generation_report.get("request_completed")),
        request_started_before_deadline=bool(
            generation_report.get("request_started_before_deadline")
        ),
        request_completed_after_deadline=bool(
            generation_report.get("request_completed_after_deadline")
        ),
        atomic_task_started=bool(generation_report.get("atomic_task_started")),
        atomic_task_started_before_deadline=bool(
            generation_report.get("atomic_task_started_before_deadline")
        ),
        atomic_task_completed=bool(generation_report.get("atomic_task_completed")),
        atomic_task_completed_after_deadline=bool(
            generation_report.get("atomic_task_completed_after_deadline")
        ),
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
                # Disabling the Reasoner is not evidence that the answer is
                # covered.  Keep the state on the normal route; only the
                # outer deadline gate may authorize a fallback submission.
                merge_solve_state(solve_state, next_decision="reason")
            ),
            "trace": [],
        }

    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    round_number = int(solve_state.get("used_reasoning_rounds", 0) or 0) + 1
    request_messages = _conversation_messages(problem, solve_state)
    deadline_at = reasoning_deadline_at(solve_state)
    reason_timeout = max(0.0, deadline_at - time.monotonic()) if deadline_at else None
    request_grace = 0.0
    if reason_timeout is not None:
        try:
            reasoner_budget = max(
                0.1,
                float(getattr(agent.config, "reasoner_request_timeout_seconds", 300.0)),
            )
        except (TypeError, ValueError):
            reasoner_budget = 300.0
        try:
            compute_budget = max(
                0.1,
                float(getattr(agent.config, "compute_task_budget_seconds", 300.0)),
            )
        except (TypeError, ValueError):
            compute_budget = 300.0
        request_grace = max(reasoner_budget, compute_budget) + 1.0
    event_name = "initial_reason" if round_number == 1 else "reason"
    started_content = {
        "round": round_number,
        "attempt": int(solve_state.get("reasoner_empty_response_streak", 0) or 0) + 1,
        "message_count": len(request_messages),
        "roles": [str(item.get("role") or "") for item in request_messages],
        "context_tokens": _estimate_message_tokens(request_messages),
        "compute_tool_available": bool(
            getattr(agent.config, "enable_compute_tool", True)
            and round_number > 1
            and (
                agent.config.max_compute_agent_calls_per_turn is None
                or int(agent.config.max_compute_agent_calls_per_turn) > 0
            )
        ),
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
        macro_state=solve_state.get("macro_state")
        if isinstance(solve_state.get("macro_state"), Mapping)
        else {},
        latest_coverage_check=solve_state.get("latest_coverage_check")
        if isinstance(solve_state.get("latest_coverage_check"), Mapping)
        else {},
        reasoning_started_at=float(solve_state.get("reasoning_started_at") or 0.0),
        deadline_at=deadline_at,
    )
    try:
        response, output, report, elapsed = (
            future.result(timeout=reason_timeout + request_grace)
            if reason_timeout is not None
            else future.result()
        )
    except (FutureTimeoutError, ReasoningDeadlineReached) as exc:
        deadline_exception = None
        # FutureTimeoutError has no worker payload; ReasoningDeadlineReached
        # deliberately carries the last committed native protocol messages.
        if isinstance(exc, ReasoningDeadlineReached):
            deadline_exception = exc
        recovered_messages = getattr(deadline_exception, "reasoning_messages", None)
        recovered_trace = getattr(deadline_exception, "tool_trace", None)
        recovered_feedback = getattr(deadline_exception, "tool_feedback", None)
        updated = mark_deadline_reached(solve_state, finished_at=time.monotonic())
        if isinstance(recovered_messages, list) and recovered_messages:
            updated = merge_solve_state(
                updated,
                reasoning_messages=[dict(item) for item in recovered_messages],
                reasoning_context_tokens=_estimate_message_tokens(recovered_messages),
                last_usable_as_history=True,
            )
        if isinstance(recovered_trace, list):
            updated = merge_solve_state(
                updated,
                **_merge_tool_trace(updated, recovered_trace),
            )
        failure_content = {
            "round": round_number,
            "error": "reasoning_deadline_reached",
            "message_count": len(recovered_messages or []),
            "tool_trace_count": len(recovered_trace or []),
            "tool_feedback_count": len(recovered_feedback or []),
            "context_preserved": bool(recovered_messages or recovered_trace),
        }
        emit_runtime_event(
            f"{event_name}_failed",
            failure_content,
        )
        executor.shutdown(wait=False, cancel_futures=True)
        trace.append(_runtime_trace_event("reason", f"{event_name}_failed", failure_content))
        if recovered_messages or recovered_trace:
            trace.append(
                _runtime_trace_event(
                    "reason",
                    "reasoning_context_snapshot",
                    {
                        "round": round_number,
                        "reason": "deadline_recovery",
                        "messages": [dict(item) for item in (recovered_messages or [])],
                        "tool_trace": [dict(item) for item in (recovered_trace or [])],
                    },
                )
            )
        return {"solve_state": refresh_remaining_budget(updated), "trace": trace}
    except Exception as exc:  # noqa: BLE001
        recovered_messages = getattr(exc, "reasoning_messages", None)
        recovered_trace = getattr(exc, "tool_trace", None)
        updated = solve_state
        if isinstance(recovered_messages, list) and recovered_messages:
            updated = merge_solve_state(
                updated,
                reasoning_messages=[dict(item) for item in recovered_messages],
                reasoning_context_tokens=_estimate_message_tokens(recovered_messages),
                last_usable_as_history=True,
            )
        if isinstance(recovered_trace, list):
            updated = merge_solve_state(updated, **_merge_tool_trace(updated, recovered_trace))
        failure_content = {
            "round": round_number,
            "error_type": type(exc).__name__,
            "error": str(exc),
            "message_count": len(recovered_messages or []),
            "tool_trace_count": len(recovered_trace or []),
            "context_preserved": bool(recovered_messages or recovered_trace),
        }
        emit_runtime_event(
            f"{event_name}_failed",
            failure_content,
        )
        executor.shutdown(wait=False, cancel_futures=True)
        updated = merge_solve_state(
            updated,
            current_phase="reasoning_failed",
            next_decision="reason",
            answer_entry_reason="reasoning_failed",
            reasoning_error=f"{type(exc).__name__}: {exc}",
        )
        trace.append(_runtime_trace_event("reason", f"{event_name}_failed", failure_content))
        if recovered_messages or recovered_trace:
            trace.append(
                _runtime_trace_event(
                    "reason",
                    "reasoning_context_snapshot",
                    {
                        "round": round_number,
                        "reason": "request_exception_recovery",
                        "messages": [dict(item) for item in (recovered_messages or [])],
                        "tool_trace": [dict(item) for item in (recovered_trace or [])],
                    },
                )
            )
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
                    next_decision="reason",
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
                next_decision="reason",
                finish_reason="empty_response",
                reasoner_empty_response_streak=empty_streak,
                answer_entry_reason="reasoner_empty_response_exhausted",
                action_started_at=node_started,
                action_finished_at=time.monotonic(),
            )
            updated = _merge_request_timing(updated, report)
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
            updated = _merge_request_timing(updated, report)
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
    timeout = max(
        0.1,
        float(getattr(agent.config, "coverage_checker_timeout_seconds", 120.0)),
    )
    deadline_at = reasoning_deadline_at(solve_state)
    if deadline_at:
        timeout = min(timeout, max(0.1, deadline_at - time.monotonic()))
    coverage_deadline = time.monotonic() + timeout

    def request() -> Dict[str, Any]:
        set_guard = getattr(agent.client, "set_runtime_guard", None)
        clear_guard = getattr(agent.client, "clear_runtime_guard", None)
        if callable(set_guard):
            set_guard(None, coverage_deadline)
        try:
            return CoverageCheckerAgent(agent.client, agent.config).check(
                problem,
                latest_reasoning=latest,
                reasoning_messages=[
                    dict(item)
                    for item in list(solve_state.get("reasoning_messages", []) or [])
                    if isinstance(item, Mapping)
                ],
            )
        finally:
            if callable(clear_guard):
                clear_guard()

    executor = ThreadPoolExecutor(max_workers=1)
    future = _submit_with_runtime_context(executor, request)
    try:
        result = future.result(timeout=timeout)
    except FutureTimeoutError:
        future.cancel()
        result = _unavailable_result("coverage_checker_timeout")
        emit_runtime_event(
            "coverage_check_failed",
            {
                "round": int(solve_state.get("used_reasoning_rounds", 0) or 0),
                "error": "coverage_checker_timeout",
            },
        )
    except Exception as exc:  # noqa: BLE001
        result = _unavailable_result(f"{type(exc).__name__}: {exc}")
        emit_runtime_event(
            "coverage_check_failed",
            {
                "round": int(solve_state.get("used_reasoning_rounds", 0) or 0),
                "error": str(exc),
            },
        )
    finally:
        executor.shutdown(wait=False, cancel_futures=True)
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
    unavailable_streak = (
        int(solve_state.get("coverage_unavailable_streak", 0) or 0) + 1
        if status == "unavailable"
        else 0
    )
    # An unavailable checker is not evidence that the answer is complete.
    # Continue under the outer deadline instead of silently failing open.
    next_decision = "format_answer" if status == "sufficient" else "reason"
    updated = merge_solve_state(
        solve_state,
        latest_coverage_check=record,
        coverage_status=status,
        coverage_unavailable_streak=unavailable_streak,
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


def macro_control_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Merge one truncated Reasoner prefix into the compact solve state."""

    started_at = time.monotonic()
    solve_state = _solve_state(state)
    round_number = int(solve_state.get("used_reasoning_rounds", 0) or 0)
    deadline_at = reasoning_deadline_at(solve_state)
    total_budget = max(
        0.0,
        deadline_at - float(solve_state.get("reasoning_started_at") or started_at),
    ) if deadline_at else 0.0
    elapsed = max(
        0.0,
        started_at - float(solve_state.get("reasoning_started_at") or started_at),
    )
    remaining = max(0.0, deadline_at - started_at) if deadline_at else 0.0
    budget = {
        "round": round_number,
        "elapsed_fraction": round(elapsed / total_budget, 3) if total_budget else 0.0,
        "remaining_seconds": round(remaining, 1),
    }
    truncated_history = str(solve_state.get("last_clean_prefix") or "").strip()
    macro_input_signature = hashlib.sha256(
        " ".join(truncated_history.split()).encode("utf-8")
    ).hexdigest()[:24]
    started_content = {
        **budget,
        "previous_checkpoint_count": int(solve_state.get("macro_checkpoint_count", 0) or 0),
        "truncated_history_chars": len(truncated_history),
    }
    emit_runtime_event("macro_control_started", started_content)
    trace = [_runtime_trace_event("macro_control", "macro_control_started", started_content)]

    previous = solve_state.get("macro_state")
    previous = previous if isinstance(previous, Mapping) else {}
    result: dict[str, Any] | None = None
    error = ""
    timeout = max(0.1, float(getattr(agent.config, "macro_controller_timeout_seconds", 60.0)))
    if deadline_at:
        timeout = min(timeout, max(0.1, deadline_at - time.monotonic()))
    macro_deadline = time.monotonic() + timeout
    if deadline_at:
        macro_deadline = min(macro_deadline, float(deadline_at))

    def request() -> dict[str, Any]:
        set_guard = getattr(agent.client, "set_runtime_guard", None)
        clear_guard = getattr(agent.client, "clear_runtime_guard", None)
        if callable(set_guard):
            set_guard(None, macro_deadline)
        try:
            return MacroControllerAgent(agent.client, agent.config).update(
                previous_state=previous,
                recent_evidence=truncated_history,
            )
        finally:
            if callable(clear_guard):
                clear_guard()

    executor = ThreadPoolExecutor(max_workers=1)
    future = _submit_with_runtime_context(executor, request)
    try:
        result = future.result(timeout=timeout)
    except FutureTimeoutError:
        future.cancel()
        error = "macro_controller_timeout"
    except Exception as exc:  # noqa: BLE001
        error = f"{type(exc).__name__}: {exc}"
    finally:
        executor.shutdown(wait=False, cancel_futures=True)

    if result is None:
        failures = int(solve_state.get("macro_controller_failures", 0) or 0) + 1
        updated = merge_solve_state(
            solve_state,
            macro_controller_failures=failures,
            macro_last_input_signature=macro_input_signature,
            current_phase="macro_control_failed",
            next_decision="reason",
            action_started_at=started_at,
            action_finished_at=time.monotonic(),
        )
        content = {**budget, "error": error or "macro_controller_unavailable", "next": "reason"}
        emit_runtime_event("macro_control_failed", content)
        trace.append(_runtime_trace_event("macro_control", "macro_control_failed", content))
        return {"solve_state": refresh_remaining_budget(updated), "trace": trace}

    merged = merge_macro_state(previous, result)
    updated = merge_solve_state(
        solve_state,
        macro_state=merged,
        macro_checkpoint_count=int(solve_state.get("macro_checkpoint_count", 0) or 0) + 1,
        macro_last_input_signature=macro_input_signature,
        current_phase="macro_control_updated",
        next_decision="reason",
        action_started_at=started_at,
        action_finished_at=time.monotonic(),
    )
    content = {
        **budget,
        "working_conclusion_count": len(merged["working_conclusions"]),
        "failed_route_count": len(merged["failed_routes"]),
        "unfinished_count": len(merged["unfinished"]),
        "core_bottleneck": str(merged.get("core_bottleneck") or "NONE"),
        "candidate_strategy_count": len(merged["candidate_strategies"]),
        "next": "reason",
    }
    emit_runtime_event("macro_control_updated", content)
    trace.append(_runtime_trace_event("macro_control", "macro_control_updated", content))
    return {"solve_state": refresh_remaining_budget(updated), "trace": trace}


def after_reason(agent: Any, state: Dict[str, Any]) -> str:
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    finish_reason = str(solve_state.get("finish_reason") or "").lower()
    if finish_reason == "empty_response":
        return "reason"
    if finish_reason in {"length", "token_limit"}:
        return "length_postprocess"
    if finish_reason == "stop":
        if int(solve_state.get("used_reasoning_rounds", 0) or 0) <= 1:
            return "reason"
        return "coverage_check"
    # A stale next_decision must never bypass the coverage check.  The only
    # normal edge into answer formatting is after_material_coverage().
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
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    return "macro_control" if _macro_control_is_worth_calling(agent, solve_state) else "reason"


def after_material_coverage(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    status = str(solve_state.get("coverage_status") or "insufficient").lower()
    if status == "sufficient":
        return "format_answer"
    return "reason"


def after_macro_control(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    return "reason"


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = [
    "after_length_postprocess",
    "after_macro_control",
    "after_material_coverage",
    "after_reason",
    "length_postprocess_node",
    "macro_control_node",
    "reason_node",
    "reasoning_coverage_check_node",
]
