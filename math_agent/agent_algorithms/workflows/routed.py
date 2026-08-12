"""抽取后按题型分派到完整子工作流。"""

from __future__ import annotations

from typing import Any, Dict

from langgraph.graph import END, START, StateGraph

from math_agent.agent_algorithms.nodes import extract as node_extract
from math_agent.agent_algorithms.nodes import initialize_problem as node_initialize_problem
from math_agent.agent_algorithms.state import InternGraphState, merge_solve_state
from math_agent.agent_algorithms.workflows.general import build_general_workflow
from math_agent.agent_algorithms.workflows.logged_node import build_logged_node
from math_agent.agent_algorithms.workflows.proof import build_proof_workflow
from math_agent.agent_algorithms.workflows.selector import select_workflow


def build_extract_workflow(agent: Any):
    """只运行题意抽取节点的最小 LangGraph。"""

    graph = StateGraph(InternGraphState)
    graph.add_node(
        "extract",
        build_logged_node(agent, "extract", node_extract.extract_problem_node),
    )
    graph.add_node(
        "initialize_problem",
        build_logged_node(
            agent,
            "initialize_problem",
            node_initialize_problem.initialize_problem_node,
        ),
    )
    graph.add_edge(START, "extract")
    graph.add_edge("extract", "initialize_problem")
    graph.add_edge("initialize_problem", END)
    return graph.compile()


class RoutedInternWorkflow:
    """执行一次题目抽取，然后交给唯一一个完整子工作流。"""

    def __init__(self, agent: Any) -> None:
        self.extract = build_extract_workflow(agent)
        self.general = build_general_workflow(agent)
        self.proof = build_proof_workflow(agent)

    def invoke(
        self,
        state: InternGraphState,
        config: Dict[str, Any] | None = None,
    ) -> Dict[str, Any]:
        resume_node = str(state.get("resume_node") or "").strip()
        if resume_node and resume_node != "extract" and state.get("parsed"):
            extracted = state
        else:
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


__all__ = ["RoutedInternWorkflow"]
