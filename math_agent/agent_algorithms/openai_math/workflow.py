# OpenAI-Math 工作流定义模块：描述 LangGraph 节点、边和条件分支，不实现节点内部业务。
from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from .nodes import context as node_context
from .nodes import execute as node_execute
from .nodes import fallback_reason as node_fallback_reason
from .nodes import format_answer as node_format_answer
from .nodes import extract as node_extract
from .nodes import finalize as node_finalize
from .nodes import recover as node_recover
from .nodes import reason as node_reason
from .nodes import route as node_route
from .nodes import verify as node_verify
from .state import OpenAIMathGraphState


def build_workflow(agent: Any):
    """Build the OpenAI-Math execution graph.

    This module owns the graph topology only. Node internals stay in
    ``nodes/`` and are invoked through the bound ``agent`` instance.
    """

    graph = StateGraph(OpenAIMathGraphState)
    graph.add_node("extract", lambda state: node_extract.extract_problem_node(agent, state))
    graph.add_node("route", lambda state: node_route.build_route_node(agent, state))
    graph.add_node("context", lambda state: node_context.build_rule_context_node(agent, state))
    graph.add_node("reason", lambda state: node_reason.reason_node(agent, state))
    graph.add_node("execute", lambda state: node_execute.execute_node(agent, state))
    graph.add_node("verify", lambda state: node_verify.verify_node(agent, state))
    graph.add_node("recover", lambda state: node_recover.recover_node(agent, state))
    graph.add_node("fallback_reason", lambda state: node_fallback_reason.fallback_reason_node(agent, state))
    graph.add_node("format_answer", lambda state: node_format_answer.format_answer_node(agent, state))
    graph.add_node("repair", lambda state: node_recover.repair_node(agent, state))
    graph.add_node("reroute", lambda state: node_recover.reroute_node(agent, state))
    graph.add_node("finalize", lambda state: node_finalize.finalize_answer_node(agent, state))

    graph.add_edge(START, "extract")
    graph.add_edge("extract", "route")
    graph.add_edge("route", "context")
    graph.add_edge("context", "reason")
    graph.add_conditional_edges(
        "reason",
        lambda state: node_reason.after_reason(agent, state),
        {
            "execute": "execute",
            "format_answer": "format_answer",
            "repair": "repair",
            "reroute": "reroute",
            "finalize": "finalize",
        },
    )
    graph.add_edge("execute", "reason")
    graph.add_edge("verify", "recover")
    graph.add_conditional_edges(
        "recover",
        lambda state: node_recover.after_recover(agent, state),
        {
            "execute": "execute",
            "reason": "reason",
            "fallback_reason": "fallback_reason",
            "repair": "repair",
            "reroute": "reroute",
            "finalize": "finalize",
        },
    )
    graph.add_edge("fallback_reason", "format_answer")
    graph.add_edge("format_answer", "verify")
    graph.add_edge("reroute", "reason")
    graph.add_edge("repair", "reason")
    graph.add_edge("finalize", END)
    return graph.compile()

