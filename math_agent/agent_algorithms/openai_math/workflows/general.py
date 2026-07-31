# OpenAI-Math 普通题工作流：定义计算题和常规问答题的节点拓扑。
from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from ..nodes import context as node_context
from ..nodes import execute as node_execute
from ..nodes import fallback_reason as node_fallback_reason
from ..nodes import finalize as node_finalize
from ..nodes import format_answer as node_format_answer
from ..nodes import reason as node_reason
from ..nodes import recover as node_recover
from ..nodes import route as node_route
from ..nodes import verify as node_verify
from ..state import OpenAIMathGraphState
from ..state import normalize_node_result


def _logged_node(agent: Any, node_name: str, callback):
    def run(state: OpenAIMathGraphState):
        return normalize_node_result(callback(agent, state), state, node=node_name)

    return run


def build_general_workflow(agent: Any):
    """Build the existing general-purpose solving workflow after extraction."""

    graph = StateGraph(OpenAIMathGraphState)
    graph.add_node("route", _logged_node(agent, "route", node_route.build_route_node))
    graph.add_node("context", _logged_node(agent, "context", node_context.build_rule_context_node))
    graph.add_node("reason", _logged_node(agent, "reason", node_reason.reason_node))
    graph.add_node("execute", _logged_node(agent, "execute", node_execute.execute_node))
    graph.add_node("verify", _logged_node(agent, "verify", node_verify.verify_node))
    graph.add_node("recover", _logged_node(agent, "recover", node_recover.recover_node))
    graph.add_node("fallback_reason", _logged_node(agent, "fallback_reason", node_fallback_reason.fallback_reason_node))
    graph.add_node("format_answer", _logged_node(agent, "format_answer", node_format_answer.format_answer_node))
    graph.add_node("reroute", _logged_node(agent, "reroute", node_recover.reroute_node))
    graph.add_node("finalize", _logged_node(agent, "finalize", node_finalize.finalize_answer_node))
    recover_destination = "recover" if agent.config.enable_recover else "reason"

    graph.add_edge(START, "route")
    graph.add_edge("route", "context")
    graph.add_edge("context", "reason")
    graph.add_conditional_edges(
        "reason",
        lambda state: node_reason.after_reason(agent, state),
        {
            "execute": "execute",
            "format_answer": "format_answer",
            "verify": "verify",
            "finalize": "finalize",
            "reroute": "reroute",
            "fallback_reason": "fallback_reason",
            "recover": recover_destination,
        },
    )
    graph.add_edge("execute", "reason")
    if agent.config.enable_verifier:
        graph.add_edge("format_answer", "verify")
        graph.add_edge("verify", recover_destination)
    else:
        graph.add_edge("format_answer", "finalize")
    graph.add_conditional_edges(
        "recover",
        lambda state: node_recover.after_recover(agent, state),
        {
            "reason": "reason",
            "fallback_reason": "fallback_reason",
            "finalize": "finalize",
        },
    )
    if agent.config.enable_answer_formatter:
        graph.add_edge("fallback_reason", "format_answer")
    elif agent.config.enable_verifier:
        graph.add_edge("fallback_reason", "verify")
    else:
        graph.add_edge("fallback_reason", "finalize")
    graph.add_edge("reroute", "reason")
    graph.add_edge("finalize", END)
    return graph.compile()


__all__ = ["build_general_workflow"]
