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
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import REASONER_SYSTEM_PROMPT
from math_agent.agent_algorithms.agents.thinking.problem_understanding_agent import ProblemUnderstandingTimeout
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
    _compute_obligation_fingerprint,
    _compute_result_cache,
    _compute_tool_error,
    _estimate_message_tokens,
    _missing_tool_parameters,
    _normalize_compute_tool_result,
    _normalize_tool_arguments,
    _replace_system_prompt,
    _tool_context_content,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent import ComputeAgentTool
from math_agent.agent_algorithms.agents.thinking.solving_state_maintainer.problem_modeling_agent import (
    ProblemModelingAgent,
)
from math_agent.agent_algorithms.generation_guard import (
    detect_cross_round_loop,
    inspect_generation,
)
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


_TOOL_ROUTE_RECOVERY_MESSAGE = (
    "Protocol recovery: your previous response committed to a computation but "
    "emitted no native tool call. Issue exactly one native compute_agent call now "
    "with non-empty problem, task, output_spec, and constraints. The four fields "
    "must be a self-contained executable task. Do not continue mathematical prose."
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


def _assistant_rounds(messages: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Return the latest prose turn since the most recent tool result."""

    rounds: list[dict[str, Any]] = []
    last_tool_index = max(
        (
            index
            for index, item in enumerate(messages)
            if isinstance(item, Mapping) and item.get("role") == "tool"
        ),
        default=-1,
    )
    for item in messages[last_tool_index + 1 :]:
        if not isinstance(item, Mapping) or item.get("role") != "assistant":
            continue
        if item.get("tool_calls"):
            continue
        content = str(item.get("content") or "").strip()
        if content:
            rounds.append({"round": len(rounds) + 1, "content": content})
    return rounds[-1:]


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
    reasoner_tool_route_recovery_pending: bool = False,
    reasoner_tool_route_recovery_attempts: int = 0,
    compute_request_repair_exhausted: bool = False,
    stagnation_recovery_requested: bool = False,
    reasoning_repeat_count: int = 0,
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
        "reasoner_tool_route_recovery_pending": bool(reasoner_tool_route_recovery_pending),
        "reasoner_tool_route_recovery_attempts": max(0, int(reasoner_tool_route_recovery_attempts)),
        "compute_request_repair_exhausted": bool(compute_request_repair_exhausted),
        "stagnation_recovery_requested": bool(stagnation_recovery_requested),
        "reasoning_repeat_count": max(0, int(reasoning_repeat_count)),
        "macro_state": dict(macro_state or {}),
        "latest_coverage_check": dict(latest_coverage_check or {}),
        "reasoning_started_at": reasoning_started_at or 0.0,
    }
    request_timeout = max(
        0.1,
        float(agent.config.reasoner_request_timeout_seconds),
    )
    lifecycle_timeout = request_timeout
    if round_number == 1:
        lifecycle_timeout = max(0.1, float(getattr(
            agent.config, "problem_understanding_timeout_seconds", 150.0,
        )))
        request_timeout = min(request_timeout, lifecycle_timeout)
    runtime_scope = getattr(agent.client, "runtime_scope", None)
    isolated_scope = getattr(agent.client, "isolated_request_scope", None)
    set_guard = getattr(agent.client, "set_runtime_guard", None)
    clear_guard = getattr(agent.client, "clear_runtime_guard", None)
    if callable(isolated_scope) and deadline_at is not None:
        # Admission is checked by ReasonerAgent before chat(). Once this
        # request starts, give it its own request budget and judge lateness
        # only after the provider returns.
        guard = isolated_scope(
            deadline=time.monotonic() + lifecycle_timeout,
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
    # The production Reasoner returns one complete request report directly.
    # Preserve that report instead of reducing it to the text-only generation
    # inspector; in particular, pending tool calls must reach the outer graph.
    for key, value in metadata.items():
        if key != "generation_report":
            generation_report[key] = value
    generation_report["request_max_tokens"] = int(metadata.get("request_max_tokens") or 0)
    generation_report["request_timeout_seconds"] = request_timeout
    generation_report["initial_reasoning_round"] = bool(metadata.get("initial_reasoning_round"))
    generation_report["tool_call_count"] = int(metadata.get("tool_call_count") or 0)
    generation_report["tool_trace"] = list(metadata.get("tool_trace") or [])
    generation_report["pending_tool_calls"] = list(
        metadata.get("pending_tool_calls") or []
    )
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

    if int(round_number) == 1:
        # Keep the understanding follow-up for both stop and length responses.
        return str(fallback or "").strip()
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
    messages = [
        dict(item)
        for item in list(generation_report.get("conversation_messages") or request_messages)
        if isinstance(item, Mapping)
    ]
    # Initial history already contains only the second understanding reply.
    if not generation_report.get("pending_tool_calls") and not generation_report.get(
        "initial_understanding_stages"
    ):
        if (
            len(messages) > len(request_messages)
            and messages[-1].get("role") == "assistant"
            and not messages[-1].get("tool_calls")
        ):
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
        reasoner_last_response_empty=bool(generation_report.get("response_empty")),
        reasoner_empty_response_finish_reason=(
            finish_reason if generation_report.get("response_empty") else ""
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
        pending_tool_calls=list(generation_report.get("pending_tool_calls") or []),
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


def _skip_timed_out_understanding(
    solve_state: Dict[str, Any], problem: str, error: Exception, started_at: float,
    trace: list[Dict[str, Any]],
) -> NodeResult:
    # Rebuild from the problem: neither the draft nor a late reply is evidence.
    messages = _replace_system_prompt(assemble_reasoning_messages(problem), REASONER_SYSTEM_PROMPT)
    content = {
        "round": 1,
        "error_type": type(error).__name__,
        "error": str(error),
        "pending_request": bool(getattr(error, "pending_request", False)),
        "understanding_discarded": True,
        "next": "reason",
    }
    emit_runtime_event("initial_reason_failed", content)
    updated = merge_solve_state(
        solve_state,
        reasoning_messages=messages,
        reasoning_context_tokens=_estimate_message_tokens(messages),
        problem_modeling="",
        last_clean_prefix="",
        last_usable_as_history=False,
        used_reasoning_rounds=1,
        finish_reason="reasoner_error",
        current_phase="initial_understanding_timeout",
        next_decision="reason",
        problem_understanding_timed_out=True,
        reasoning_error=str(error),
        reasoner_request_failure_streak=0,
        reasoner_request_failure_exhausted=False,
        force_answer_output=False,
        action_started_at=started_at,
        action_finished_at=time.monotonic(),
    )
    return {
        "solve_state": refresh_remaining_budget(updated),
        "trace": [*trace, _runtime_trace_event("reason", "initial_reason_failed", content)],
    }


def reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Run one Reasoner turn against the existing conversation."""

    node_started = time.monotonic()
    solve_state = _solve_state(state)
    if answer_finalization_deadline_reached(solve_state, finished_at=node_started):
        updated = mark_deadline_reached(solve_state, finished_at=node_started)
        return {"solve_state": refresh_remaining_budget(updated), "trace": []}
    max_rounds = max(
        2,
        int(getattr(agent.config, "reasoner_max_external_rounds", 20) or 20),
    )
    used_rounds = int(solve_state.get("used_reasoning_rounds", 0) or 0)
    if used_rounds >= max_rounds:
        content = {
            "used_rounds": used_rounds,
            "max_external_rounds": max_rounds,
            "reason": "external_reasoner_round_circuit_breaker",
            "next": "format_answer",
        }
        emit_runtime_event("reasoner_round_budget_exhausted", content)
        updated = merge_solve_state(
            solve_state,
            current_phase="reasoner_round_budget_exhausted",
            next_decision="format_answer",
            force_answer_output=True,
            reasoner_max_rounds_exhausted=True,
            answer_entry_reason="reasoner_round_budget_exhausted",
            best_effort_reason="reasoner_round_budget_exhausted",
            action_started_at=node_started,
            action_finished_at=time.monotonic(),
        )
        return {
            "solve_state": refresh_remaining_budget(updated),
            "trace": [
                _runtime_trace_event(
                    "reason", "reasoner_round_budget_exhausted", content
                )
            ],
        }
    if not module_enabled(solve_state, "reasoning"):
        updated = merge_solve_state(
            solve_state,
            current_phase="reasoning_disabled",
            next_decision="format_answer",
            force_answer_output=True,
            answer_entry_reason="reasoning_disabled",
            best_effort_reason="reasoning_disabled",
        )
        return {
            "solve_state": refresh_remaining_budget(updated),
            "trace": [],
        }

    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    round_number = int(solve_state.get("used_reasoning_rounds", 0) or 0) + 1
    request_messages = _conversation_messages(problem, solve_state)
    deadline_at = reasoning_deadline_at(solve_state)
    try:
        reasoner_budget = max(
            0.1,
            float(getattr(agent.config, "reasoner_request_timeout_seconds", 300.0)),
        )
    except (TypeError, ValueError):
        reasoner_budget = 300.0
    reason_wait_timeout = reasoner_budget + 1.0
    if round_number == 1:
        reason_wait_timeout = max(0.1, float(getattr(
            agent.config, "problem_understanding_timeout_seconds", 150.0,
        )))
        if deadline_at:
            reason_wait_timeout = min(reason_wait_timeout, max(0.001, deadline_at - node_started))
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
        reasoner_tool_route_recovery_pending=bool(
            solve_state.get("reasoner_tool_route_recovery_pending")
        ),
        reasoner_tool_route_recovery_attempts=int(
            solve_state.get("reasoner_tool_route_recovery_attempts", 0) or 0
        ),
        compute_request_repair_exhausted=bool(
            solve_state.get("compute_request_repair_exhausted")
        ),
        stagnation_recovery_requested=bool(
            solve_state.get("stagnation_recovery_requested")
        ),
        reasoning_repeat_count=int(
            solve_state.get("reasoning_repeat_count", 0) or 0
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
        response, output, report, elapsed = future.result(
            timeout=reason_wait_timeout
        )
    except (FutureTimeoutError, ProblemUnderstandingTimeout, ReasoningDeadlineReached) as exc:
        if round_number == 1 and not isinstance(exc, ReasoningDeadlineReached):
            return _skip_timed_out_understanding(solve_state, problem, exc, node_started, trace)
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
        if round_number == 1 and getattr(exc, "error_category", "") == "timeout":
            return _skip_timed_out_understanding(solve_state, problem, exc, node_started, trace)
        recovered_messages = getattr(exc, "reasoning_messages", None)
        recovered_trace = getattr(exc, "tool_trace", None)
        pending_request = bool(getattr(exc, "pending_request", False))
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
            "pending_request": pending_request,
        }
        emit_runtime_event(
            f"{event_name}_failed",
            failure_content,
        )
        executor.shutdown(wait=False, cancel_futures=True)
        updated = merge_solve_state(
            updated,
            current_phase="reasoning_failed",
            next_decision="format_answer",
            finish_reason="reasoner_error",
            used_reasoning_rounds=round_number,
            answer_entry_reason="reasoning_failed",
            reasoning_error=f"{type(exc).__name__}: {exc}",
            reasoner_request_failure_streak=int(
                solve_state.get("reasoner_request_failure_streak", 0) or 0
            ) + 1,
        )
        failure_streak = int(updated.get("reasoner_request_failure_streak", 0) or 0)
        failure_content["consecutive_failures"] = failure_streak
        emit_runtime_event("reasoner_request_failure_exhausted", failure_content)
        trace.append(
            _runtime_trace_event(
                "reason", "reasoner_request_failure_exhausted", failure_content
            )
        )
        # Client-level bounded retries have already finished. Do not start
        # another identical Reasoner turn after the failed action.
        fallback_reason = (
            "reasoner_request_pending_timeout" if pending_request
            else "reasoner_request_timeout"
            if getattr(exc, "error_category", "") == "timeout"
            else "reasoner_request_failure_exhausted"
        )
        updated = merge_solve_state(
            updated,
            current_phase="reasoning_request_failure_exhausted",
            next_decision="format_answer",
            force_answer_output=True,
            reasoner_request_failure_exhausted=True,
            answer_entry_reason=fallback_reason,
            best_effort_reason=fallback_reason,
            provider_request_pending=pending_request,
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
    finish_reason = str(getattr(response, "finish_reason", "") or "").lower()
    loop_candidate = (
        str(output or "").strip()
        if finish_reason in {"length", "token_limit"}
        else effective_clean_output
    )
    loop_report = (
        detect_cross_round_loop(
            _assistant_rounds(request_messages),
            loop_candidate,
        )
        if loop_candidate and not report.get("pending_tool_calls")
        else {"loop_detected": False, "signals": [], "current_hash": ""}
    )
    repeated_round = bool(loop_report.get("loop_detected"))
    repeat_count = (
        int(solve_state.get("reasoning_repeat_count", 0) or 0) + 1
        if repeated_round
        else 0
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
        "cross_round_repeat": repeated_round,
        "cross_round_repeat_count": repeat_count,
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
    for item in list(report.get("pending_tool_calls") or []):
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
        emit_runtime_event("reasoner_tool_call_requested", trace[-1]["content"])
    # A native tool round has no assistant prose by design.  Commit only the
    # assistant(tool_calls) message here.  The external compute node owns
    # execution and appends the tool observation in a separate graph step.
    solve_state = merge_solve_state(
        solve_state,
        reasoner_tool_route_recovery_pending=False,
        reasoner_tool_route_recovery_attempts=(
            0 if report.get("pending_tool_calls")
            else int(solve_state.get("reasoner_tool_route_recovery_attempts", 0) or 0)
        ),
    )
    if report.get("pending_tool_calls"):
        updated = _store_reasoning_round(
            solve_state=solve_state,
            response=response,
            output="",
            generation_report=report,
            round_number=round_number,
            request_messages=request_messages,
            reason_elapsed_seconds=elapsed,
        )
        updated = merge_solve_state(
            updated,
            problem=problem,
            current_phase="tool_call_requested",
            next_decision="compute",
            pending_tool_calls=list(report.get("pending_tool_calls") or []),
            reasoner_request_failure_streak=0,
            reasoner_request_failure_exhausted=False,
            reasoning_repeat_count=0,
            stagnation_recovery_requested=False,
            stagnation_recovery_exhausted=False,
            last_reasoning_evidence_signature="",
            action_started_at=node_started,
            action_finished_at=time.monotonic(),
        )
        return {"solve_state": refresh_remaining_budget(updated), "trace": trace}

    route_retries = int(solve_state.get("reasoner_tool_route_recovery_attempts", 0) or 0)
    route_retry_limit = max(
        0, int(getattr(agent.config, "reasoner_tool_route_recovery_attempts", 1) or 0)
    )
    if (
        report.get("forced_tool_choice")
        and route_retries < route_retry_limit
        and int(report.get("reasoner_empty_response_streak", 0) or 0)
        < max(
            1,
            int(
                getattr(agent.config, "reasoner_empty_stop_max_attempts", 3)
                or 3
            ),
        )
        and not report.get("request_completed_after_deadline")
    ):
        updated = _store_reasoning_round(
            solve_state=solve_state,
            response=response,
            output=output,
            generation_report=report,
            round_number=round_number,
            request_messages=request_messages,
            reason_elapsed_seconds=elapsed,
        )
        messages = list(updated.get("reasoning_messages") or [])
        messages.append({"role": "user", "content": _TOOL_ROUTE_RECOVERY_MESSAGE})
        updated = merge_solve_state(
            updated,
            problem=problem,
            reasoning_messages=messages,
            reasoning_context_tokens=_estimate_message_tokens(messages),
            current_phase="tool_route_recovery_pending",
            next_decision="reason",
            reasoner_tool_route_recovery_pending=True,
            reasoner_tool_route_recovery_attempts=route_retries + 1,
            reasoner_request_failure_streak=0,
            reasoner_request_failure_exhausted=False,
            reasoning_repeat_count=repeat_count,
            reasoning_stagnation_count=(
                int(solve_state.get("reasoning_stagnation_count", 0) or 0)
                + (1 if repeated_round else 0)
            ),
            last_reasoning_evidence_signature=str(
                loop_report.get("current_hash") or ""
            ),
            action_started_at=node_started,
            action_finished_at=time.monotonic(),
        )
        recovery_content = {
            "stage": "reason",
            "round": round_number,
            "retry": route_retries + 1,
            "retry_limit": route_retry_limit,
            "content_chars": len(output),
            "message": _TOOL_ROUTE_RECOVERY_MESSAGE,
            "next": "reason",
        }
        emit_runtime_event("reasoner_tool_route_recovery", recovery_content)
        trace.append(_runtime_trace_event("reason", "reasoner_tool_route_recovery", recovery_content))
        return {"solve_state": refresh_remaining_budget(updated), "trace": trace}

    if bool(report.get("response_empty")) or not output.strip():
        if report.get("initial_understanding_stages"):
            # Preserve the original problem without recycling the first short reply.
            preserved_messages = list(report.get("conversation_messages") or [])
            solve_state = merge_solve_state(
                solve_state,
                reasoning_messages=preserved_messages,
                reasoning_context_tokens=_estimate_message_tokens(preserved_messages),
            )
        empty_streak = int(report.get("reasoner_empty_response_streak") or 1)
        empty_finish_reason = str(getattr(response, "finish_reason", "") or "").lower()
        empty_limit = max(
            1,
            int(
                getattr(agent.config, "reasoner_empty_stop_max_attempts", 3)
                or 3
            ),
        )
        if empty_streak >= empty_limit:
            failure_content = {
                "round": round_number,
                "consecutive_empty_rounds": empty_streak,
                "reason": (
                    "Reasoner returned no text or tool call in "
                    f"{empty_limit} external rounds."
                ),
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
                used_reasoning_rounds=round_number,
                reasoner_empty_response_streak=empty_streak,
                reasoner_last_response_empty=True,
                reasoner_empty_response_finish_reason=empty_finish_reason,
                reasoner_request_failure_streak=0,
                force_answer_output=True,
                answer_entry_reason="reasoner_empty_response_exhausted",
                reasoning_error=(
                    "Reasoner returned no text or tool call in "
                    f"{empty_limit} consecutive external rounds. "
                    "Entering best-effort answer formatting."
                ),
                action_started_at=node_started,
                action_finished_at=time.monotonic(),
            )
            updated = _merge_request_timing(updated, report)
            return {"solve_state": refresh_remaining_budget(updated), "trace": trace}

        updated = merge_solve_state(
            solve_state,
            problem=problem,
            current_phase="reasoning_empty_response",
            next_decision="reason",
            finish_reason="empty_response",
            used_reasoning_rounds=round_number,
            reasoner_empty_response_streak=empty_streak,
            reasoner_last_response_empty=True,
            reasoner_empty_response_finish_reason=empty_finish_reason,
            reasoner_request_failure_streak=0,
            action_started_at=node_started,
            action_finished_at=time.monotonic(),
        )
        updated = _merge_request_timing(updated, report)
        return {"solve_state": refresh_remaining_budget(updated), "trace": trace}

    if repeated_round:
        updated = _store_reasoning_round(
            solve_state=solve_state,
            response=response,
            output=output,
            generation_report=report,
            round_number=round_number,
            request_messages=request_messages,
            reason_elapsed_seconds=elapsed,
        )
        recovery_limit = max(
            0,
            int(
                getattr(agent.config, "reasoner_stagnation_recovery_attempts", 1)
                or 0
            ),
        )
        exhausted = repeat_count > recovery_limit
        repeat_content = {
            "round": round_number,
            "repeat_count": repeat_count,
            "recovery_limit": recovery_limit,
            "signals": list(loop_report.get("signals") or []),
            "next": "format_answer" if exhausted else "reason",
        }
        event_type = (
            "reasoner_cross_round_repeat_exhausted"
            if exhausted
            else "reasoner_cross_round_repeat_detected"
        )
        emit_runtime_event(event_type, repeat_content)
        trace.append(_runtime_trace_event("reason", event_type, repeat_content))
        updated = merge_solve_state(
            updated,
            problem=problem,
            current_phase=event_type,
            next_decision="format_answer" if exhausted else "reason",
            finish_reason=(
                "stagnation_exhausted" if exhausted else "stagnation_recovery"
            ),
            reasoning_repeat_count=repeat_count,
            reasoning_stagnation_count=int(
                solve_state.get("reasoning_stagnation_count", 0) or 0
            )
            + 1,
            stagnation_recovery_requested=not exhausted,
            stagnation_recovery_exhausted=exhausted,
            last_reasoning_evidence_signature=str(
                loop_report.get("current_hash") or ""
            ),
            force_answer_output=exhausted,
            answer_entry_reason=(
                "reasoner_cross_round_repeat_exhausted" if exhausted else ""
            ),
            best_effort_reason=(
                "reasoner_cross_round_repeat_exhausted" if exhausted else ""
            ),
            reasoner_request_failure_streak=0,
            reasoner_request_failure_exhausted=False,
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
        reasoner_request_failure_streak=0,
        reasoner_request_failure_exhausted=False,
        reasoning_repeat_count=0,
        stagnation_recovery_requested=False,
        stagnation_recovery_exhausted=False,
        last_reasoning_evidence_signature=str(
            loop_report.get("current_hash") or ""
        ),
        reasoner_tool_route_recovery_attempts=(
            0
            if not report.get("forced_tool_choice")
            else int(solve_state.get("reasoner_tool_route_recovery_attempts", 0) or 0)
        ),
        action_started_at=node_started,
        action_finished_at=time.monotonic(),
    )
    return {"solve_state": refresh_remaining_budget(updated), "trace": trace}


def compute_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Execute pending compute_agent calls outside the Reasoner node.

    The node receives a completed ``assistant(tool_calls)`` turn, performs the
    isolated computation, and appends one ``tool`` message per requested call.
    Every outcome, including validation and sandbox failures, is therefore
    visible to the next Reasoner request.
    """

    node_started = time.monotonic()
    solve_state = _solve_state(state)
    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
    pending = [
        dict(item)
        for item in list(solve_state.get("pending_tool_calls") or [])
        if isinstance(item, Mapping)
    ]
    messages = _conversation_messages(problem, solve_state)
    if not pending:
        updated = merge_solve_state(
            solve_state,
            current_phase="tool_result_attached",
            next_decision="reason",
            pending_tool_calls=[],
        )
        return {
            "solve_state": refresh_remaining_budget(updated),
            "trace": [
                _runtime_trace_event(
                    "compute",
                    "compute_node_skipped",
                    {"reason": "no_pending_tool_calls", "next": "reason"},
                )
            ],
        }

    deadline_at = reasoning_deadline_at(solve_state)
    cache = _compute_result_cache(messages, problem)
    max_calls_raw = getattr(agent.config, "max_compute_agent_calls_per_turn", 1)
    max_calls = None if max_calls_raw is None else max(0, int(max_calls_raw))
    trace: list[Dict[str, Any]] = []
    tool_trace: list[Dict[str, Any]] = []
    completed_calls = 0
    atomic_started = False
    atomic_started_before_deadline = False
    atomic_completed = False
    atomic_completed_after_deadline = False
    repair_attempts = max(
        0, int(solve_state.get("compute_request_repair_attempts", 0) or 0)
    )
    repair_exhausted = bool(solve_state.get("compute_request_repair_exhausted"))
    repair_limit = max(
        1,
        int(getattr(agent.config, "compute_request_repair_max_attempts", 3) or 3),
    )

    for index, pending_call in enumerate(pending):
        call_id = str(pending_call.get("call_id") or f"tool_call_{index + 1}")
        name = str(pending_call.get("name") or "")
        arguments = {
            field: str(value or "").strip()
            for field, value in dict(pending_call.get("arguments") or {}).items()
        }
        raw_arguments = pending_call.get("raw_arguments", "")
        if not arguments:
            arguments, parse_ok, _canonical = _normalize_tool_arguments(
                raw_arguments,
                fallback_problem=problem,
            )
        else:
            parse_ok = bool(pending_call.get("arguments_parse_ok", True))
        fingerprint = str(
            pending_call.get("obligation_fingerprint")
            or _compute_obligation_fingerprint(problem, arguments)
        )
        missing = _missing_tool_parameters(arguments) if name == "compute_agent" else []
        call_started_at = time.monotonic()
        call_started_before_deadline = bool(
            not deadline_at or call_started_at < float(deadline_at)
        )
        emit_runtime_event(
            "compute_node_call_started",
            {
                "stage": "compute",
                "call_id": call_id,
                "tool_name": name,
                "arguments": arguments,
                "arguments_parse_ok": parse_ok,
                "missing_parameters": missing,
            },
        )

        if missing:
            repair_attempts += 1
            repair_exhausted = repair_attempts >= repair_limit
            result = _compute_tool_error(
                "missing_tool_parameters",
                stderr=(
                    "Missing or empty required fields: "
                    f"{', '.join(missing)}. No code was executed. "
                    "Return a new compute_agent request with all four non-empty fields. "
                    f"Repair attempt {repair_attempts} of {repair_limit}."
                    + (
                        " The repair limit is exhausted; continue solving without "
                        "another compute_agent request."
                        if repair_exhausted
                        else ""
                    )
                ),
            )
            result["missing_parameters"] = missing
            result["repair_attempt"] = repair_attempts
            result["repair_limit"] = repair_limit
            result["repair_exhausted"] = repair_exhausted
        elif name != "compute_agent":
            result = _compute_tool_error(f"unknown_tool:{name}")
        elif max_calls is not None and completed_calls >= max_calls and fingerprint not in cache:
            repair_attempts = 0
            repair_exhausted = False
            result = _compute_tool_error(
                "per_turn_tool_call_limit_reached",
                stderr="Only one computation may execute per round. Request the remaining task in the next round.",
            )
        elif fingerprint in cache:
            repair_attempts = 0
            repair_exhausted = False
            result = dict(cache[fingerprint])
            result["reused"] = True
        elif deadline_at and call_started_at >= float(deadline_at):
            repair_attempts = 0
            repair_exhausted = False
            result = _compute_tool_error(
                "deadline_before_tool_execution",
                stderr=(
                    "The task deadline was reached before compute_agent execution. "
                    "The request was preserved for the Reasoner."
                ),
            )
            result["deadline_before_execution"] = True
        else:
            repair_attempts = 0
            repair_exhausted = False
            started = time.perf_counter()
            atomic_started = True
            atomic_started_before_deadline = (
                atomic_started_before_deadline or call_started_before_deadline
            )
            try:
                result = _normalize_compute_tool_result(
                    ComputeAgentTool(
                        client=agent.client,
                        config=agent.config,
                        deadline_at=deadline_at,
                    ).execute(arguments)
                )
            except Exception as exc:  # pragma: no cover - defensive adapter boundary
                result = _compute_tool_error(
                    f"compute_tool_execution_exception:{type(exc).__name__}",
                    stderr=str(exc),
                )
            result["obligation_fingerprint"] = fingerprint
            cache[fingerprint] = dict(result)
            completed_calls += 1
            finished_at = time.monotonic()
            atomic_completed = True
            atomic_completed_after_deadline = (
                atomic_completed_after_deadline
                or bool(deadline_at and finished_at > float(deadline_at))
            )
            result["execution_time"] = result.get("execution_time") or round(
                time.perf_counter() - started, 3
            )

        feedback = _tool_context_content(
            result,
            arguments=arguments,
            raw_arguments=raw_arguments,
        )
        messages.append(
            {
                "role": "tool",
                "tool_call_id": call_id,
                "content": feedback,
            }
        )
        item = {
            "call_id": call_id,
            "name": name,
            "arguments": arguments,
            "result": result,
            "obligation_fingerprint": fingerprint,
            "reused": bool(result.get("reused")),
            "started_before_deadline": call_started_before_deadline,
            "completed_after_deadline": bool(
                result.get("completed_after_parent_deadline")
                or result.get("completed_after_deadline")
                or atomic_completed_after_deadline
            ),
        }
        tool_trace.append(item)
        trace.append(_runtime_trace_event("compute", "compute_node_call_completed", item))
        emit_runtime_event("compute_node_call_completed", {"stage": "compute", **item})
        attached = {"call_id": call_id, "tool_name": name, "result": result}
        emit_runtime_event("reasoner_tool_result_attached", {"stage": "compute", **attached})
        trace.append(_runtime_trace_event("compute", "reasoner_tool_result_attached", attached))

    updated = merge_solve_state(
        solve_state,
        problem=problem,
        reasoning_messages=messages,
        reasoning_context_tokens=_estimate_message_tokens(messages),
        pending_tool_calls=[],
        current_phase="tool_result_attached",
        next_decision="reason",
        request_completed=True,
        atomic_task_started=atomic_started,
        atomic_task_started_before_deadline=atomic_started_before_deadline,
        atomic_task_completed=atomic_completed,
        atomic_task_completed_after_deadline=atomic_completed_after_deadline,
        finish_reason="tool_result",
        compute_request_repair_attempts=repair_attempts,
        compute_request_repair_exhausted=repair_exhausted,
        **_merge_tool_trace(solve_state, tool_trace),
    )
    return {"solve_state": refresh_remaining_budget(updated), "trace": trace}


def reasoning_coverage_check_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Check the latest answer without mutating the supplied solving state."""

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
    unavailable_limit = max(
        1,
        int(getattr(agent.config, "coverage_unavailable_max_attempts", 2) or 2),
    )
    unavailable_exhausted = (
        status == "unavailable" and unavailable_streak >= unavailable_limit
    )
    # An unavailable checker is not evidence that the answer is complete, but
    # repeatedly calling an unavailable auxiliary model cannot advance a solve.
    next_decision = (
        "format_answer"
        if status == "sufficient" or unavailable_exhausted
        else "reason"
    )
    updated = merge_solve_state(
        solve_state,
        latest_coverage_check=record,
        coverage_status=status,
        coverage_unavailable_streak=unavailable_streak,
        next_decision=next_decision,
        force_answer_output=(
            True if unavailable_exhausted else solve_state.get("force_answer_output")
        ),
        answer_entry_reason=(
            "coverage_sufficient"
            if status == "sufficient"
            else "coverage_unavailable_exhausted"
            if unavailable_exhausted
            else ""
        ),
        best_effort_reason=(
            "coverage_unavailable_exhausted"
            if unavailable_exhausted
            else solve_state.get("best_effort_reason")
        ),
        action_started_at=started_at,
        action_finished_at=time.monotonic(),
    )
    finished_content = {
        "round": record["round"],
        "coverage_status": status,
        "missing": record["missing"],
        "reason": record["reason"],
        "unavailable_streak": unavailable_streak,
        "unavailable_limit": unavailable_limit,
        "unavailable_exhausted": unavailable_exhausted,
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


def length_review_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Check coverage and extract state concurrently from the same length turn."""

    started_at = time.monotonic()
    solve_state = _solve_state(state)
    with ThreadPoolExecutor(max_workers=2) as executor:
        coverage_future = _submit_with_runtime_context(
            executor, reasoning_coverage_check_node, agent, state
        )
        macro_future = (
            _submit_with_runtime_context(executor, macro_control_node, agent, state)
            if _macro_control_is_worth_calling(agent, solve_state)
            else None
        )
        coverage_result = coverage_future.result()
        macro_result = macro_future.result() if macro_future else {}

    # Both workers return a full snapshot; only merge the extractor's fields
    # so its old coverage feedback cannot overwrite the new check.
    macro_state = macro_result.get("solve_state", {})
    updated = merge_solve_state(
        coverage_result["solve_state"],
        **{
            key: macro_state[key]
            for key in (
                "macro_state",
                "macro_checkpoint_count",
                "macro_controller_failures",
                "macro_last_input_signature",
            )
            if key in macro_state
        },
    )
    updated = merge_solve_state(
        updated,
        current_phase="length_review_completed",
        atomic_task_completed=True,
        action_started_at=started_at,
        action_finished_at=time.monotonic(),
    )
    return {
        "solve_state": refresh_remaining_budget(updated),
        "trace": list(coverage_result.get("trace", [])) + list(macro_result.get("trace", [])),
    }


def empty_response_wait_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Pause before retrying one empty Reasoner stop response."""

    solve_state = _solve_state(state)
    delay = max(
        0.0,
        float(
            getattr(agent.config, "reasoner_empty_stop_retry_delay_seconds", 3.0)
            or 0.0
        ),
    )
    started_at = time.monotonic()
    deadline_at = reasoning_deadline_at(solve_state)
    wait_seconds = delay
    if deadline_at > 0:
        wait_seconds = min(wait_seconds, max(0.0, deadline_at - started_at))
    if wait_seconds > 0:
        time.sleep(wait_seconds)
    finished_at = time.monotonic()
    wait_count = int(solve_state.get("reasoner_empty_response_wait_count", 0) or 0) + 1

    if deadline_at > 0 and finished_at >= deadline_at:
        updated = mark_deadline_reached(solve_state, finished_at=finished_at)
        updated = merge_solve_state(
            updated,
            current_phase="deadline_reached_during_empty_response_wait",
            next_decision="deadline_format_answer",
            answer_entry_reason="deadline_reached_during_empty_response_wait",
            force_answer_output=True,
            reasoner_empty_response_wait_count=wait_count,
        )
        next_decision = "deadline_format_answer"
    else:
        updated = merge_solve_state(
            solve_state,
            current_phase="empty_response_retry_wait_completed",
            next_decision="reason",
            reasoner_empty_response_wait_count=wait_count,
        )
        next_decision = "reason"

    content = {
        "attempt": int(solve_state.get("reasoner_empty_response_streak", 0) or 0),
        "configured_wait_seconds": delay,
        "waited_seconds": round(max(0.0, finished_at - started_at), 3),
        "next": next_decision,
    }
    emit_runtime_event("reasoner_empty_response_retry_wait", content)
    return {
        "solve_state": refresh_remaining_budget(updated),
        "trace": [
            _runtime_trace_event(
                "empty_response_wait",
                "reasoner_empty_response_retry_wait",
                content,
            )
        ],
    }


def after_empty_response_wait(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(
        solve_state
    ):
        return "deadline_format_answer"
    return "reason"


def after_reason(agent: Any, state: Dict[str, Any]) -> str:
    solve_state = _solve_state(state)
    # Even at the deadline, close native calls with a tool diagnostic. The
    # compute node checks admission before starting any compute_agent request.
    if solve_state.get("pending_tool_calls"):
        return "compute"
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    finish_reason = str(solve_state.get("finish_reason") or "").lower()
    empty_limit = max(
        1,
        int(
            getattr(
                getattr(agent, "config", None),
                "reasoner_empty_stop_max_attempts",
                3,
            )
            or 3
        ),
    )
    if bool(
        solve_state.get("force_answer_output")
        or int(solve_state.get("reasoner_empty_response_streak", 0) or 0)
        >= empty_limit
        or int(solve_state.get("reasoner_request_failure_streak", 0) or 0) >= 2
    ):
        return "format_answer"
    if finish_reason == "empty_response" or bool(
        solve_state.get("reasoner_last_response_empty")
    ):
        if (
            str(solve_state.get("reasoner_empty_response_finish_reason") or "").lower()
            == "stop"
        ):
            return "empty_response_wait"
        return "reason"
    if finish_reason in {"length", "token_limit"}:
        return "length_postprocess"
    if finish_reason in {"tool_calls", "function_call"}:
        return "compute"
    if finish_reason == "stop":
        if int(solve_state.get("used_reasoning_rounds", 0) or 0) <= 1:
            return "reason"
        return "coverage_check"
    if solve_state.get("reasoner_tool_route_recovery_pending"):
        return "reason"
    if finish_reason == "reasoner_error":
        return "reason"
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
    del agent
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    # The first turn has already been stored and locally extracted by
    # _store_reasoning_round. Continue directly to the normal Reasoner loop;
    # coverage and macro-control requests belong to later solving turns.
    if int(solve_state.get("used_reasoning_rounds", 0) or 0) <= 1:
        return "reason"
    return "length_review"


def after_compute(agent: Any, state: Dict[str, Any]) -> str:
    """Route the isolated compute result to the next external Reasoner turn."""

    del agent
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(
        solve_state
    ):
        return "deadline_format_answer"
    return "reason"


def after_material_coverage(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    if bool(solve_state.get("force_answer_output")):
        return "format_answer"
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
    "after_empty_response_wait",
    "after_length_postprocess",
    "after_compute",
    "after_macro_control",
    "after_material_coverage",
    "after_reason",
    "length_postprocess_node",
    "length_review_node",
    "macro_control_node",
    "reason_node",
    "compute_node",
    "empty_response_wait_node",
    "reasoning_coverage_check_node",
]
