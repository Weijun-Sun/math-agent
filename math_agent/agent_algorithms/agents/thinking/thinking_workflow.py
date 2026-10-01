"""Core mathematical conversation workflow.

The Reasoner conversation is the source of mathematical truth.  A bounded
macro state stores search-control decisions but never replaces proof text or
acts as a long-term solution draft.
"""

from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, TimeoutError as FutureTimeoutError
from contextvars import copy_context
import re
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
from math_agent.agent_algorithms.agents.thinking.dynamic_skills import (
    effective_trigger,
    nudge_for_trigger,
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
    """Gate the optional controller before it consumes a provider request."""

    config = getattr(agent, "config", None)
    if not bool(getattr(config, "macro_controller_enabled", True)):
        return False
    if not module_enabled(solve_state, "macro_control", True):
        return False
    failures = int(solve_state.get("macro_controller_failures", 0) or 0)
    checkpoints = int(solve_state.get("macro_checkpoint_count", 0) or 0)
    max_attempts = max(
        0, int(getattr(config, "macro_controller_max_attempts", 1))
    )
    if failures + checkpoints >= max_attempts:
        return False
    evidence = "\n".join(
        (
            str(solve_state.get("problem") or ""),
            _latest_assistant(solve_state),
            str(solve_state.get("problem_modeling") or ""),
        )
    ).lower()
    # Process signals only. These markers select a checkpoint; they do not
    # prescribe a theorem, algorithm, or answer.
    risk_markers = (
        "case", "enumerat", "branch", "all ", "every ", "always", "must",
        "counterexample", "反例", "枚举", "分支", "所有", "任意", "一定",
        "周期", "循环", "猜想", "conjecture", "prove", "证明",
    )
    return any(marker in evidence for marker in risk_markers)


def _recent_evidence(solve_state: Mapping[str, Any], *, max_chars: int = 16000) -> str:
    """Return the newest assistant/tool evidence without replaying the full history."""

    messages = solve_state.get("reasoning_messages")
    if not isinstance(messages, list):
        return ""
    chunks: list[str] = []
    used = 0
    for item in reversed(messages):
        if not isinstance(item, Mapping):
            continue
        role = str(item.get("role") or "").strip()
        if role not in {"assistant", "tool"}:
            continue
        content = str(item.get("content") or "").strip()
        if role == "assistant" and item.get("tool_calls"):
            content = f"{content}\n[tool_calls] {item.get('tool_calls')}".strip()
        if not content:
            continue
        chunk = f"[{role}]\n{content}"
        remaining = max_chars - used
        if remaining <= 0:
            break
        if len(chunk) > remaining:
            chunk = chunk[-remaining:]
        chunks.append(chunk)
        used += len(chunk)
    return "\n\n".join(reversed(chunks))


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
    generation_report["repeated_response_retry_used"] = bool(
        metadata.get("repeated_response_retry_used")
    )
    generation_report["repeated_response_retry_suppressed"] = bool(
        metadata.get("repeated_response_retry_suppressed")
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
        reasoner_repeat_retry_used=bool(
            solve_state.get("reasoner_repeat_retry_used")
            or generation_report.get("repeated_response_retry_used")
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
        "compute_tool_available": bool(
            getattr(agent.config, "enable_compute_tool", True)
            and round_number > 1
            and int(agent.config.max_compute_agent_calls_per_turn) > 0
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
    unavailable_streak = (
        int(solve_state.get("coverage_unavailable_streak", 0) or 0) + 1
        if status == "unavailable"
        else 0
    )
    # An unavailable checker is not evidence that the answer is complete.
    # Continue under the outer deadline instead of silently failing open.
    next_decision = "format_answer" if status == "sufficient" else "macro_control"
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
    """Update the compact decision state without changing the core dialogue."""

    started_at = time.monotonic()
    solve_state = _solve_state(state)
    problem = str(state.get("problem") or solve_state.get("problem") or "").strip()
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
    recent_evidence = _recent_evidence(solve_state)
    started_content = {
        **budget,
        "previous_checkpoint_count": int(solve_state.get("macro_checkpoint_count", 0) or 0),
        "recent_evidence_chars": len(recent_evidence),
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
                problem=problem,
                initial_modeling=str(solve_state.get("problem_modeling") or ""),
                previous_state=previous,
                recent_evidence=recent_evidence,
                coverage_feedback=solve_state.get("latest_coverage_check")
                if isinstance(solve_state.get("latest_coverage_check"), Mapping)
                else {},
                budget=budget,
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
            current_phase="macro_control_failed",
            next_decision="reason",
            action_started_at=started_at,
            action_finished_at=time.monotonic(),
        )
        content = {**budget, "error": error or "macro_controller_unavailable", "next": "reason"}
        emit_runtime_event("macro_control_failed", content)
        trace.append(_runtime_trace_event("macro_control", "macro_control_failed", content))
        return {"solve_state": refresh_remaining_budget(updated), "trace": trace}

    if str(result.get("sufficiency") or "").lower() == "ready" and not _has_explicit_answer(
        recent_evidence
    ):
        result["sufficiency"] = "not_ready"
        result["candidate_answer"] = "NONE"
        audit = str(result.get("premise_audit") or "").strip()
        result["premise_audit"] = (
            f"{audit}；控制器不得把未显式提交的候选结论升级为 ready。".strip("；")
        )
    if _contains_unresolved_claim(recent_evidence) and _prematurely_conclusive(
        str(result.get("chosen_next_step") or "")
    ):
        result["chosen_next_step"] = (
            "先核对 open_claims 中决定答案的最高风险命题；在给出定义依据、严格推导或合法反例前，"
            "不得使用其真假继续推出答案。"
        )
        result["done_when"] = "最高风险待证命题被明确证明、证伪或从最终答案依赖中移除。"
        result["progress"] = "limited"
    merged = merge_macro_state(previous, result)
    trigger_type = effective_trigger(merged.get("trigger_type"))
    trigger_evidence = str(merged.get("trigger_evidence") or "NONE").strip()
    previous_trigger = effective_trigger(previous.get("trigger_type"))
    previous_evidence = str(previous.get("trigger_evidence") or "NONE").strip()
    if trigger_type != "NONE" and trigger_evidence.upper() == "NONE":
        trigger_type = "NONE"
    if (
        trigger_type != "NONE"
        and trigger_type == previous_trigger
        and trigger_evidence == previous_evidence
    ):
        trigger_type = "NONE"
    merged["trigger_type"] = trigger_type
    merged["skill_nudge"] = nudge_for_trigger(trigger_type)
    merged["skill_injection_round"] = (round_number + 1) if trigger_type != "NONE" else 0
    if _needs_counterexample_gate(problem, recent_evidence, merged):
        merged["proof_gate"] = "check_counterexample"
        merged["falsification_test"] = (
            "保持原题的对象、方向、边界和量词，在最小合法规模中寻找一条违反该全局命题的状态或路径"
        )
        merged["chosen_next_step"] = (
            "先执行最小合法实例的反例测试；测试完成前不投入该全局命题的长篇证明"
        )
        merged["done_when"] = "已找到合法反例，或完成小规模核验并明确保留一般命题为待证。"
        merged["progress"] = "limited"
    falsification_test = str(merged.get("falsification_test") or "").strip()
    if (
        str(merged.get("proof_gate") or "") == "check_counterexample"
        and falsification_test
        and falsification_test.upper() != "NONE"
    ):
        merged["chosen_next_step"] = f"先核对高风险命题：{falsification_test}"
        merged["done_when"] = "给出符合原题的反例，或确认小实例无反例并将一般命题保持为待证。"
    history = [
        dict(item)
        for item in list(solve_state.get("macro_history", []) or [])
        if isinstance(item, Mapping)
    ]
    history.append({"round": round_number, **merged})
    history_limit = max(1, int(getattr(agent.config, "macro_history_limit", 8)))
    history = history[-history_limit:]
    prior_representation = str(previous.get("representation") or "").strip().upper()
    representation = str(merged.get("representation") or "").strip()
    first_representation_round = int(solve_state.get("first_representation_round", 0) or 0)
    if not first_representation_round and representation and representation.upper() != "NONE":
        first_representation_round = round_number
    first_sufficiency_round = int(solve_state.get("first_sufficiency_round", 0) or 0)
    if not first_sufficiency_round and str(merged.get("sufficiency") or "") == "ready":
        first_sufficiency_round = round_number
    updated = merge_solve_state(
        solve_state,
        macro_state=merged,
        macro_history=history,
        macro_checkpoint_count=int(solve_state.get("macro_checkpoint_count", 0) or 0) + 1,
        dynamic_skill_injections=(
            int(solve_state.get("dynamic_skill_injections", 0) or 0)
            + (1 if trigger_type != "NONE" else 0)
        ),
        dynamic_skill_none_count=(
            int(solve_state.get("dynamic_skill_none_count", 0) or 0)
            + (1 if trigger_type == "NONE" else 0)
        ),
        dynamic_skill_last_trigger=trigger_type,
        dynamic_skill_round=(round_number + 1) if trigger_type != "NONE" else 0,
        first_representation_round=first_representation_round,
        first_sufficiency_round=first_sufficiency_round,
        current_phase="macro_control_updated",
        next_decision="reason",
        action_started_at=started_at,
        action_finished_at=time.monotonic(),
    )
    content = {
        **budget,
        "representation_changed": bool(
            representation and representation.upper() != prior_representation
        ),
        "representation": representation,
        "bottleneck": str(merged.get("bottleneck") or ""),
        "chosen_next_step": str(merged.get("chosen_next_step") or ""),
        "progress": str(merged.get("progress") or ""),
        "complexity": str(merged.get("complexity") or ""),
        "sufficiency": str(merged.get("sufficiency") or ""),
        "trigger_type": trigger_type,
        "skill_injected": bool(trigger_type != "NONE"),
        "next": "reason",
    }
    emit_runtime_event("macro_control_updated", content)
    trace.append(_runtime_trace_event("macro_control", "macro_control_updated", content))
    return {"solve_state": refresh_remaining_budget(updated), "trace": trace}


def after_reason(agent: Any, state: Dict[str, Any]) -> str:
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    if str(solve_state.get("next_decision") or "").lower() == "format_answer":
        return "format_answer"
    finish_reason = str(solve_state.get("finish_reason") or "").lower()
    if finish_reason == "empty_response":
        return "reason"
    if finish_reason in {"length", "token_limit"}:
        return "length_postprocess"
    used_rounds = int(solve_state.get("used_reasoning_rounds", 0) or 0)
    if used_rounds <= 0:
        return "reason"
    if used_rounds == 1:
        return "macro_control" if _macro_control_is_worth_calling(agent, solve_state) else "reason"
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
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    return "macro_control" if _macro_control_is_worth_calling(agent, solve_state) else "reason"


def after_material_coverage(agent: Any, state: Dict[str, Any]) -> str:
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    status = str(solve_state.get("coverage_status") or "insufficient").lower()
    if status == "sufficient":
        return "format_answer"
    # An unavailable/insufficient coverage result is itself a useful control
    # signal. Allow the single bounded checkpoint for this path, even when the
    # text has no recognizable risk marker; later rounds remain gated.
    config = getattr(agent, "config", None)
    attempts = int(solve_state.get("macro_controller_failures", 0) or 0)
    attempts += int(solve_state.get("macro_checkpoint_count", 0) or 0)
    max_attempts = max(0, int(getattr(config, "macro_controller_max_attempts", 1)))
    if attempts < max_attempts:
        return "macro_control"
    return "macro_control" if _macro_control_is_worth_calling(agent, solve_state) else "reason"


def after_macro_control(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    solve_state = _solve_state(state)
    if bool(solve_state.get("deadline_forced")) or answer_finalization_deadline_reached(solve_state):
        return "deadline_format_answer"
    return "reason"


def _solve_state(state: Dict[str, Any]) -> Dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


def _has_explicit_answer(text: str) -> bool:
    value = str(text or "").lower()
    return "<answer" in value or "\\boxed" in value


def _contains_unresolved_claim(text: str) -> bool:
    value = str(text or "").lower()
    markers = (
        "尚未证明",
        "尚未严格",
        "仍属待证",
        "待确认",
        "需确认",
        "需要确认",
        "unproved",
        "unverified",
        "needs confirmation",
    )
    return any(marker in value for marker in markers)


def _prematurely_conclusive(text: str) -> bool:
    value = str(text or "").lower()
    markers = (
        "因此",
        "从而判定",
        "故判定",
        "提交最终",
        "结论为",
        "therefore",
        "hence",
        "submit the final",
    )
    return any(marker in value for marker in markers)


def _needs_counterexample_gate(
    problem: str,
    recent_evidence: str,
    macro_state: Mapping[str, Any],
) -> bool:
    """Stop a high-risk structural claim before the model invests in proof."""

    if str(macro_state.get("proof_gate") or "").lower() != "not_applicable":
        return False
    text = f"{problem}\n{recent_evidence}"
    topology = re.search(
        r"(?:\bmod\b|模\s*\d*|周期|环|cycle|graph|图|Hamilton|排列|permutation|有向|directed)",
        text,
        flags=re.IGNORECASE,
    )
    universal_claim = re.search(
        r"(?:必须|一定|只能|不可能|永远|所有|必然|cannot|must|always|never|only)",
        recent_evidence,
        flags=re.IGNORECASE,
    )
    unresolved = re.search(
        r"(?:尚未证明|未证明|待证|猜想|假设|待检验|uncertain|unproved|conjecture)",
        recent_evidence,
        flags=re.IGNORECASE,
    )
    already_attacked = re.search(
        r"(?:反例|反驳|最小合法|counterexample|falsif|已找到.*违反)",
        recent_evidence,
        flags=re.IGNORECASE,
    )
    return bool(topology and universal_claim and unresolved and not already_attacked)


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
