"""Thinking-only LangGraph workflow."""

from __future__ import annotations

import time
from typing import Any

from langgraph.graph import END, START, StateGraph

from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    after_length_postprocess,
    after_macro_control,
    after_material_coverage,
    after_reason,
    length_postprocess_node,
    macro_control_node,
    reason_node,
    reasoning_coverage_check_node,
)
from math_agent.agent_algorithms.agents.thinking.finalizer_agent import (
    finalize_answer_node,
    format_answer_node,
)
from math_agent.agent_algorithms.state import (
    InternGraphState,
    answer_finalization_deadline_reached,
    mark_action_window,
    mark_deadline_reached,
    merge_solve_state,
    normalize_node_result,
)


_FINALIZATION_NODES = {"format_answer", "deadline_format_answer", "finalize"}


def build_workflow(agent: Any):
    """Compile the reasoning loop and final answer path."""

    graph = StateGraph(InternGraphState)
    graph.add_node("reason", _node(agent, "reason", reason_node))
    graph.add_node(
        "coverage_check",
        _node(agent, "coverage_check", reasoning_coverage_check_node),
    )
    graph.add_node(
        "length_postprocess",
        _node(agent, "length_postprocess", length_postprocess_node),
    )
    graph.add_node(
        "macro_control",
        _node(agent, "macro_control", macro_control_node),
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
        lambda state: after_reason(agent, state),
        {
            "reason": "reason",
            "coverage_check": "coverage_check",
            "length_postprocess": "length_postprocess",
            "macro_control": "macro_control",
            "format_answer": "format_answer",
            "deadline_format_answer": "deadline_format_answer",
        },
    )
    graph.add_conditional_edges(
        "length_postprocess",
        lambda state: after_length_postprocess(agent, state),
        {
            "reason": "reason",
            "macro_control": "macro_control",
            "deadline_format_answer": "deadline_format_answer",
            "format_answer": "format_answer",
        },
    )
    graph.add_conditional_edges(
        "coverage_check",
        lambda state: after_material_coverage(agent, state),
        {
            "reason": "reason",
            "macro_control": "macro_control",
            "format_answer": "format_answer",
            "deadline_format_answer": "deadline_format_answer",
        },
    )
    graph.add_conditional_edges(
        "macro_control",
        lambda state: after_macro_control(agent, state),
        {
            "reason": "reason",
            "deadline_format_answer": "deadline_format_answer",
        },
    )
    graph.add_conditional_edges(
        "format_answer",
        after_format_answer,
        {
            "reason": "reason",
            "finalize": "finalize",
        },
    )
    graph.add_conditional_edges(
        "deadline_format_answer",
        after_format_answer,
        {"reason": "reason", "finalize": "finalize"},
    )
    graph.add_edge("finalize", END)
    return graph.compile()


def _node(agent: Any, node_name: str, callback: Any):
    """Wrap a node with start/finish deadline gates."""

    def run(state: InternGraphState):
        started_at = time.monotonic()
        previous = state.get("solve_state", {}) if isinstance(state, dict) else {}
        if not isinstance(previous, dict):
            previous = {}

        # Never start another normal action after the reasoning deadline.
        if node_name not in _FINALIZATION_NODES and answer_finalization_deadline_reached(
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
    if bool(solve_state.get("deadline_forced") or solve_state.get("deadline_reached")):
        return "finalize"
    if str(solve_state.get("coverage_status") or "").strip().lower() == "sufficient":
        return "finalize"
    # A normal format node must never be able to finalize an uncovered state,
    # even if an old next_decision or formatted_answer survived in the state.
    return "reason"


__all__ = ["build_workflow"]
