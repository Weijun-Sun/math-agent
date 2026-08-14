"""Competition solving workflow."""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from math_agent.agent_algorithms.agents.context import build_skill_context_node
from math_agent.agent_algorithms.agents.extract_agent import extract_problem_node
from math_agent.agent_algorithms.agents.finalizer_agent import (
    after_coverage_check,
    check_coverage_node,
    finalize_answer_node,
    format_answer_node,
)
from math_agent.agent_algorithms.agents.reason_agent import after_reason, reason_node
from math_agent.agent_algorithms.agents.recover import after_recover, recover_node
from math_agent.agent_algorithms.agents.summarizer_agent import summarize_node
from math_agent.agent_algorithms.agents.verify_agent import (
    after_reasoning_verification,
    verify_reasoning_node,
)
from math_agent.agent_algorithms.state import (
    InternGraphState,
    merge_solve_state,
    module_enabled,
    normalize_node_result,
)


def build_workflow(agent: Any):
    extract_graph = StateGraph(InternGraphState)
    extract_graph.add_node("extract", _node(agent, "extract", extract_problem_node))
    extract_graph.add_edge(START, "extract")
    extract_graph.add_edge("extract", END)
    extract_workflow = extract_graph.compile()

    graph = StateGraph(InternGraphState)
    graph.add_node(
        "context",
        _node(agent, "context", build_skill_context_node),
    )
    graph.add_node("reason", _node(agent, "reason", reason_node))
    graph.add_node("summarize", _node(agent, "summarize", summarize_node))
    graph.add_node(
        "verify_reasoning",
        _node(agent, "verify_reasoning", verify_reasoning_node),
    )
    graph.add_node(
        "check_coverage",
        _node(agent, "check_coverage", check_coverage_node),
    )
    graph.add_node("recover", _node(agent, "recover", recover_node))
    graph.add_node(
        "format_answer",
        _node(agent, "format_answer", format_answer_node),
    )
    graph.add_node(
        "finalize",
        _node(agent, "finalize", finalize_answer_node),
    )

    graph.add_edge(START, "context")
    graph.add_edge("context", "reason")
    graph.add_conditional_edges(
        "reason",
        lambda state: _after_reason(agent, state),
        {
            "reason": "reason",
            "summarize": "summarize",
            "verify_reasoning": "verify_reasoning",
            "recover": "recover",
            "finalize": "finalize",
        },
    )
    graph.add_conditional_edges(
        "verify_reasoning",
        lambda state: after_reasoning_verification(agent, state),
        {
            "check_coverage": "check_coverage",
            "finalize": "finalize",
        },
    )
    graph.add_conditional_edges(
        "summarize",
        _after_summarize,
        {
            "verify_reasoning": "verify_reasoning",
            "finalize": "finalize",
        },
    )
    graph.add_conditional_edges(
        "check_coverage",
        lambda state: after_coverage_check(agent, state),
        {
            "reason": "reason",
            "format_answer": "format_answer",
            "finalize": "finalize",
        },
    )
    graph.add_conditional_edges(
        "recover",
        lambda state: after_recover(agent, state),
        {
            "reason": "reason",
            "finalize": "finalize",
        },
    )
    graph.add_edge("format_answer", "finalize")
    graph.add_edge("finalize", END)
    solver_workflow = graph.compile()
    return _Workflow(extract_workflow, solver_workflow)


class _Workflow:
    def __init__(self, extract_workflow: Any, solver_workflow: Any) -> None:
        self.extract_workflow = extract_workflow
        self.solver_workflow = solver_workflow

    def invoke(
        self,
        state: InternGraphState,
        config: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        extracted = self.extract_workflow.invoke(state, config=config)
        event_log = list(extracted.get("event_log", []) or [])
        workflow_state = {
            **extracted,
            "solve_state": merge_solve_state(
                extracted.get("solve_state", {}),
                selected_workflow="general",
            ),
            "event_log": [
                *event_log,
                {
                    "event_id": f"event_{len(event_log) + 1:05d}",
                    "node": "workflow",
                    "stage": "workflow",
                    "event_type": "workflow_selected",
                    "content": {"workflow": "general"},
                },
            ],
        }
        return self.solver_workflow.invoke(workflow_state, config=config)


def _node(agent: Any, node_name: str, callback: Any):
    def run(state: InternGraphState):
        return normalize_node_result(callback(agent, state), state, node=node_name)

    return run


def _after_summarize(state: InternGraphState) -> str:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        return "finalize"
    decision = str(solve_state.get("lemma_next_decision") or "").strip().lower()
    return "verify_reasoning" if decision == "verify_reasoning" else "finalize"


def _after_reason(agent: Any, state: InternGraphState) -> str:
    destination = after_reason(agent, state)
    if destination == "recover" and not module_enabled(state, "recover", False):
        return "finalize"
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    summary_requested = bool(
        solve_state.get("lemma_summary_requested")
    ) if isinstance(solve_state, dict) else False
    if (
        destination == "verify_reasoning"
        and summary_requested
        and module_enabled(state, "summarizer")
    ):
        return "summarize"
    return destination


__all__ = ["build_workflow"]
