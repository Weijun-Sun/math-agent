# OpenAI-Math 工作流入口：读题后选择普通题工作流或证明题工作流。
from __future__ import annotations

from typing import Any, Dict

from langgraph.graph import END, START, StateGraph

from ..nodes import extract as node_extract
from ..state import (
    OpenAIMathGraphState,
    merge_solve_state,
    normalize_node_result,
    parsed_problem_from_graph_state,
)
from .general import build_general_workflow
from .proof import build_proof_workflow


PROOF_ANSWER_TYPES = {"proof", "construction", "counterexample"}


def select_workflow(state: Dict[str, Any]) -> str:
    """Select a workflow from the normalized problem description."""

    parsed = parsed_problem_from_graph_state(state)
    if str(parsed.answer_type or "").strip().lower() in PROOF_ANSWER_TYPES:
        return "proof"
    return "general"


def _build_extract_workflow(agent: Any):
    graph = StateGraph(OpenAIMathGraphState)
    graph.add_node(
        "extract",
        lambda state: normalize_node_result(
            node_extract.extract_problem_node(agent, state), state, node="extract"
        ),
    )
    graph.add_edge(START, "extract")
    graph.add_edge("extract", END)
    return graph.compile()


class RoutedOpenAIMathWorkflow:
    """Run extraction once, then delegate to exactly one complete sub-workflow."""

    def __init__(self, agent: Any) -> None:
        self.extract = _build_extract_workflow(agent)
        self.general = build_general_workflow(agent)
        self.proof = build_proof_workflow(agent)

    def invoke(
        self,
        state: OpenAIMathGraphState,
        config: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        extracted = self.extract.invoke(state, config=config)
        workflow_name = select_workflow(extracted)
        solve_state = merge_solve_state(
            extracted.get("solve_state", {}),
            selected_workflow=workflow_name,
        )
        routed_state = {
            **extracted,
            "solve_state": solve_state,
            "event_log": [
                *list(extracted.get("event_log", []) or []),
                {
                    "event_id": f"event_{len(extracted.get('event_log', []) or []) + 1:05d}",
                    "node": "workflow",
                    "step": "workflow_select",
                    "event_type": "workflow_selected",
                    "content": {"workflow": workflow_name},
                },
            ],
        }
        workflow = self.proof if workflow_name == "proof" else self.general
        return workflow.invoke(routed_state, config=config)


def build_workflow(agent: Any) -> RoutedOpenAIMathWorkflow:
    return RoutedOpenAIMathWorkflow(agent)


__all__ = ["PROOF_ANSWER_TYPES", "RoutedOpenAIMathWorkflow", "build_workflow", "select_workflow"]
