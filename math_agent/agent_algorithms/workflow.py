"""Thinking-only LangGraph workflow."""

from __future__ import annotations

import time
from typing import Any

from langgraph.graph import END, START, StateGraph

from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    after_compute,
    after_empty_response_wait,
    after_length_postprocess,
    after_material_coverage,
    after_reason,
    length_postprocess_node,
    length_review_node,
    compute_node,
    empty_response_wait_node,
    reason_node,
    reasoning_coverage_check_node,
)
from math_agent.agent_algorithms.agents.thinking.finalizer_agent import (
    finalize_answer_node,
    format_answer_node,
)
from math_agent.agent_algorithms.agents.thinking.history_compression import (
    after_history_compression,
    history_compression_node,
    should_compress_solve_state,
)
from math_agent.agent_algorithms.state import (
    InternGraphState,
    answer_finalization_deadline_reached,
    mark_action_window,
    mark_deadline_reached,
    merge_solve_state,
    normalize_node_result,
)
from request_budget import current_request_budget


_FINALIZATION_NODES = {"format_answer", "deadline_format_answer", "finalize"}


def build_workflow(agent: Any):
    """Compile the reasoning loop and final answer path."""

    graph = StateGraph(InternGraphState)
    graph.add_node("reason", _node(agent, "reason", reason_node))
    graph.add_node(
        "empty_response_wait",
        _node(agent, "empty_response_wait", empty_response_wait_node),
    )
    graph.add_node("compute", _node(agent, "compute", compute_node))
    graph.add_node(
        "history_compression",
        _node(agent, "history_compression", history_compression_node),
    )
    graph.add_node(
        "coverage_check",
        _node(agent, "coverage_check", reasoning_coverage_check_node),
    )
    graph.add_node(
        "length_postprocess",
        _node(agent, "length_postprocess", length_postprocess_node),
    )
    graph.add_node(
        "length_review",
        _node(agent, "length_review", length_review_node),
    )
    graph.add_node("format_answer", _node(agent, "format_answer", format_answer_node))
    graph.add_node(
        "deadline_format_answer",
        _node(agent, "deadline_format_answer", format_answer_node),
    )
    graph.add_node("finalize", _node(agent, "finalize", finalize_answer_node))

    graph.add_edge(START, "reason")
    graph.add_conditional_edges(
        "reason",
        lambda state: _before_reason(agent, state, after_reason(agent, state)),
        {
            "reason": "reason",
            "empty_response_wait": "empty_response_wait",
            "history_compression": "history_compression",
            "compute": "compute",
            "coverage_check": "coverage_check",
            "length_postprocess": "length_postprocess",
            "format_answer": "format_answer",
            "deadline_format_answer": "deadline_format_answer",
        },
    )
    graph.add_conditional_edges(
        "empty_response_wait",
        lambda state: _before_reason(
            agent, state, after_empty_response_wait(agent, state)
        ),
        {
            "reason": "reason",
            "history_compression": "history_compression",
            "deadline_format_answer": "deadline_format_answer",
        },
    )
    graph.add_conditional_edges(
        "compute",
        lambda state: _before_reason(agent, state, after_compute(agent, state)),
        {
            "reason": "reason",
            "history_compression": "history_compression",
            "deadline_format_answer": "deadline_format_answer",
        },
    )
    graph.add_conditional_edges(
        "history_compression",
        lambda state: after_history_compression(agent, state),
        {
            "reason": "reason",
            "deadline_format_answer": "deadline_format_answer",
        },
    )
    graph.add_conditional_edges(
        "length_postprocess",
        lambda state: _before_reason(
            agent, state, after_length_postprocess(agent, state)
        ),
        {
            "reason": "reason",
            "history_compression": "history_compression",
            "length_review": "length_review",
            "deadline_format_answer": "deadline_format_answer",
        },
    )
    graph.add_conditional_edges(
        "coverage_check",
        lambda state: _before_reason(
            agent, state, after_material_coverage(agent, state)
        ),
        {
            "reason": "reason",
            "history_compression": "history_compression",
            "format_answer": "format_answer",
            "deadline_format_answer": "deadline_format_answer",
        },
    )
    graph.add_conditional_edges(
        "length_review",
        lambda state: _before_reason(
            agent, state, after_material_coverage(agent, state)
        ),
        {
            "reason": "reason",
            "history_compression": "history_compression",
            "format_answer": "format_answer",
            "deadline_format_answer": "deadline_format_answer",
        },
    )
    graph.add_conditional_edges(
        "format_answer",
        lambda state: _before_reason(agent, state, after_format_answer(state)),
        {
            "reason": "reason",
            "history_compression": "history_compression",
            "finalize": "finalize",
        },
    )
    graph.add_conditional_edges(
        "deadline_format_answer",
        lambda state: _before_reason(agent, state, after_format_answer(state)),
        {
            "reason": "reason",
            "history_compression": "history_compression",
            "finalize": "finalize",
        },
    )
    graph.add_edge("finalize", END)
    return graph.compile()


def _before_reason(agent: Any, state: InternGraphState, decision: str) -> str:
    """Insert the isolated compressor only when the next action is Reasoner."""

    budget = current_request_budget()
    if budget is not None and budget.should_force_finalization() and decision not in {
        "format_answer",
        "deadline_format_answer",
        "finalize",
    }:
        solve_state = state.get("solve_state")
        if isinstance(solve_state, dict):
            solve_state.update(
                {
                    "force_answer_output": True,
                    "request_budget_threshold_reached": True,
                    "answer_entry_reason": "request_budget_threshold",
                    "next_decision": "deadline_format_answer",
                }
            )
        return "deadline_format_answer"

    if decision == "reason" and should_compress_solve_state(agent, state):
        return "history_compression"
    return decision


def _node(agent: Any, node_name: str, callback: Any):
    """Wrap a node with start/finish deadline gates."""

    def run(state: InternGraphState):
        started_at = time.monotonic()
        previous = state.get("solve_state", {}) if isinstance(state, dict) else {}
        if not isinstance(previous, dict):
            previous = {}

        # Never start another normal action after the reasoning deadline.
        if node_name not in _FINALIZATION_NODES and node_name != "compute" and answer_finalization_deadline_reached(
            previous,
            finished_at=started_at,
        ):
            solve_state = mark_deadline_reached(
                mark_action_window(
                    previous,
                    started_at=started_at,
                    finished_at=started_at,
                ),
                finished_at=started_at,
            )
            solve_state = merge_solve_state(
                solve_state,
                current_phase=f"deadline_reached_before_{node_name}",
                next_decision="deadline_format_answer",
                answer_entry_reason=f"deadline_reached_before_{node_name}",
                force_answer_output=True,
                stale_after_deadline=True,
                stale_after_deadline_action=node_name,
                stale_after_deadline_observed_at=started_at,
            )
            return {
                "solve_state": solve_state,
                "event_log": [
                    {
                        "stage": node_name,
                        "event_type": "deadline_reached_before_action",
                        "content": {
                            "action": node_name,
                            "action_started_at": started_at,
                            "action_finished_at": started_at,
                            "next": "deadline_format_answer",
                        },
                    }
                ],
            }

        result = normalize_node_result(callback(agent, state), state, node=node_name)
        finished_at = time.monotonic()
        returned = result.get("solve_state", {})
        if not isinstance(returned, dict):
            returned = {}
        action_late = node_name not in _FINALIZATION_NODES and answer_finalization_deadline_reached(
            previous,
            finished_at=finished_at,
        )
        if action_late:
            request_completed = bool(
                returned.get("request_completed")
                or returned.get("atomic_task_completed")
            )
            completed_after_deadline = bool(
                returned.get("request_completed_after_deadline")
                or returned.get("atomic_task_completed_after_deadline")
            )
            if request_completed:
                # Provider and CodeAgent requests are atomic. Preserve the
                # completed response first, then route to deadline formatting.
                solve_state = merge_solve_state(previous, **returned)
            else:
                # A normal node may finish after the cutoff without completing
                # its request. Its result is stale and must not advance state.
                solve_state = previous
            solve_state = mark_deadline_reached(solve_state, finished_at=finished_at)
            solve_state = merge_solve_state(
                solve_state,
                action_started_at=started_at,
                action_finished_at=finished_at,
                current_phase=f"deadline_reached_after_{node_name}",
                next_decision="deadline_format_answer",
                answer_entry_reason=f"deadline_reached_after_{node_name}",
                force_answer_output=True,
                stale_after_deadline=not request_completed,
                stale_after_deadline_action=node_name,
                stale_after_deadline_observed_at=finished_at,
                completed_request_after_deadline=completed_after_deadline,
            )
        else:
            # Nodes may return a partial solve_state. Do not erase prior material.
            solve_state = merge_solve_state(previous, **returned)
        solve_state = mark_action_window(
            solve_state,
            started_at=started_at,
            finished_at=finished_at,
        )

        if node_name not in _FINALIZATION_NODES and not action_late and answer_finalization_deadline_reached(
            solve_state,
            finished_at=finished_at,
        ):
            solve_state = mark_deadline_reached(solve_state, finished_at=finished_at)
            events = list(result.get("event_log", []) or [])
            events.append(
                {
                    "stage": node_name,
                    "event_type": "deadline_reached_after_action",
                    "content": {
                        "action": node_name,
                        "action_started_at": started_at,
                        "action_finished_at": finished_at,
                        "next": "deadline_format_answer",
                    },
                }
            )
            solve_state = merge_solve_state(
                solve_state,
                stale_after_deadline=True,
                stale_after_deadline_action=node_name,
                stale_after_deadline_observed_at=finished_at,
                force_answer_output=True,
            )
            result["event_log"] = events

        result["solve_state"] = solve_state
        return result

    return run


def after_format_answer(state: InternGraphState) -> str:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        return "reason"
    if bool(
        solve_state.get("deadline_forced")
        or solve_state.get("deadline_reached")
        or solve_state.get("force_answer_output")
        or int(solve_state.get("reasoner_empty_response_streak", 0) or 0) >= 3
        or int(solve_state.get("reasoner_request_failure_streak", 0) or 0) >= 2
    ):
        return "finalize"
    if str(solve_state.get("coverage_status") or "").strip().lower() == "sufficient":
        return "finalize"
    # A normal format node must never be able to finalize an uncovered state,
    # even if an old next_decision or formatted_answer survived in the state.
    return "reason"


__all__ = ["build_workflow"]
