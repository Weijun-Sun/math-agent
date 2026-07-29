# OpenAI-Math 证明题工作流：定义证明搜索、工具反馈、预检、独立核验和修复循环。
from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from ..nodes import context as node_context
from ..nodes import execute as node_execute
from ..nodes import proof_fallback as node_proof_fallback
from ..nodes import proof_finalize as node_proof_finalize
from ..nodes import proof_precheck as node_proof_precheck
from ..nodes import proof_reason as node_proof_reason
from ..nodes import proof_recover as node_proof_recover
from ..nodes import proof_verify as node_proof_verify
from ..nodes import route as node_route
from ..state import OpenAIMathGraphState


def build_proof_workflow(agent: Any):
    """Build the proof-specific workflow after problem extraction."""

    graph = StateGraph(OpenAIMathGraphState)
    graph.add_node("route", lambda state: node_route.build_route_node(agent, state))
    graph.add_node("context", lambda state: node_context.build_rule_context_node(agent, state))
    graph.add_node("proof_reason", lambda state: node_proof_reason.proof_reason_node(agent, state))
    graph.add_node("execute", lambda state: node_execute.execute_node(agent, state))
    graph.add_node("proof_reroute", lambda state: node_proof_recover.proof_reroute_node(agent, state))
    graph.add_node("proof_precheck", lambda state: node_proof_precheck.proof_precheck_node(agent, state))
    graph.add_node("proof_verify", lambda state: node_proof_verify.proof_verify_node(agent, state))
    graph.add_node("proof_recover", lambda state: node_proof_recover.proof_recover_node(agent, state))
    graph.add_node("proof_fallback", lambda state: node_proof_fallback.proof_fallback_node(agent, state))
    graph.add_node("proof_finalize", lambda state: node_proof_finalize.proof_finalize_node(agent, state))

    graph.add_edge(START, "route")
    graph.add_edge("route", "context")
    graph.add_edge("context", "proof_reason")
    graph.add_conditional_edges(
        "proof_reason",
        lambda state: node_proof_reason.after_proof_reason(agent, state),
        {
            "execute": "execute",
            "reroute": "proof_reroute",
            "proof_precheck": "proof_precheck",
            "proof_recover": "proof_recover",
            "proof_fallback": "proof_fallback",
            "proof_finalize": "proof_finalize",
        },
    )
    graph.add_edge("execute", "proof_reason")
    graph.add_edge("proof_reroute", "proof_reason")
    graph.add_conditional_edges(
        "proof_precheck",
        lambda state: node_proof_precheck.after_proof_precheck(agent, state),
        {"proof_verify": "proof_verify", "proof_recover": "proof_recover"},
    )
    graph.add_conditional_edges(
        "proof_verify",
        lambda state: node_proof_verify.after_proof_verify(agent, state),
        {"proof_finalize": "proof_finalize", "proof_recover": "proof_recover"},
    )
    graph.add_conditional_edges(
        "proof_recover",
        lambda state: node_proof_recover.after_proof_recover(agent, state),
        {
            "proof_reason": "proof_reason",
            "proof_fallback": "proof_fallback",
            "proof_finalize": "proof_finalize",
        },
    )
    if agent.config.enable_verifier:
        graph.add_edge("proof_fallback", "proof_precheck")
    else:
        graph.add_edge("proof_fallback", "proof_finalize")
    graph.add_edge("proof_finalize", END)
    return graph.compile()


__all__ = ["build_proof_workflow"]
