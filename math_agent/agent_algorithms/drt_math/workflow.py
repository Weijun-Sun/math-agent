# DRT-Math 工作流定义模块：描述 LangGraph 节点、边和条件分支，不实现节点内部业务。
from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from math_agent.schemas import MathGraphState

from .nodes import context as node_context
from .nodes import extract as node_extract
from .nodes import finalize as node_finalize
from .nodes import recover as node_recover
from .nodes import reason as node_reason
from .nodes import route as node_route
from .nodes import rule_solve as node_rule_solve
from .nodes import verify as node_verify


def build_workflow(agent: Any):
    """Build the DRT-Math execution graph.

    This module owns the graph topology only. Node internals stay in
    ``nodes/`` and are invoked through the bound ``agent`` instance.
    """

    graph = StateGraph(MathGraphState)
    graph.add_node("extract", lambda state: node_extract.extract_problem_node(agent, state))
    graph.add_node("route", lambda state: node_route.build_route_node(agent, state))
    graph.add_node("rule_context", lambda state: node_context.build_rule_context_node(agent, state))
    graph.add_node("rule_solve", lambda state: node_rule_solve.apply_rule_solve_node(agent, state))
    graph.add_node("policy_generate", lambda state: node_reason.generate_policy_node(agent, state))
    graph.add_node("score_candidates", lambda state: node_verify.score_candidates_node(agent, state))
    graph.add_node("action_router", lambda state: node_recover.action_router_node(agent, state))
    graph.add_node("protocol_repair", lambda state: node_recover.protocol_repair_node(agent, state))
    graph.add_node("route_adjust", lambda state: node_recover.route_adjust_node(agent, state))
    graph.add_node("finalize", lambda state: node_finalize.finalize_answer_node(agent, state))

    graph.add_edge(START, "extract")
    graph.add_edge("extract", "route")
    graph.add_edge("route", "rule_context")
    graph.add_edge("rule_context", "rule_solve")
    graph.add_conditional_edges(
        "rule_solve",
        lambda state: node_route.after_rule(state),
        {
            "policy_generate": "policy_generate",
            "finalize": "finalize",
        },
    )
    graph.add_edge("policy_generate", "score_candidates")
    graph.add_edge("score_candidates", "action_router")
    graph.add_conditional_edges(
        "action_router",
        lambda state: node_recover.after_action(state),
        {
            "policy_generate": "policy_generate",
            "protocol_repair": "protocol_repair",
            "route_adjust": "route_adjust",
            "finalize": "finalize",
        },
    )
    graph.add_edge("route_adjust", "policy_generate")
    graph.add_edge("protocol_repair", "policy_generate")
    graph.add_edge("finalize", END)
    return graph.compile()
