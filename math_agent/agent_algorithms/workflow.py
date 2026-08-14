"""Thinking-only LangGraph 工作流。"""

from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from math_agent.agent_algorithms.agents.thinking.finalizer_agent import (
    after_coverage_check,
    check_coverage_node,
    finalize_answer_node,
    format_answer_node,
)
from math_agent.agent_algorithms.agents.thinking.summarizer_agent import summarize_node
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    after_reason,
    reason_node,
)
from math_agent.agent_algorithms.agents.thinking.verify_agent import (
    after_reasoning_verification,
    verify_reasoning_node,
)
from math_agent.agent_algorithms.state import InternGraphState, normalize_node_result


def build_workflow(agent: Any):
    """编译推理、总结、验证、覆盖检查和答案整理图。"""

    graph = StateGraph(InternGraphState)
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
    graph.add_node(
        "format_answer",
        _node(agent, "format_answer", format_answer_node),
    )
    graph.add_node("finalize", _node(agent, "finalize", finalize_answer_node))

    graph.add_edge(START, "reason")
    graph.add_conditional_edges(
        "reason",
        lambda state: after_reason(agent, state),
        {
            "summarize": "summarize",
            "verify_reasoning": "verify_reasoning",
            "format_answer": "format_answer",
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
        "verify_reasoning",
        lambda state: after_reasoning_verification(agent, state),
        {
            "check_coverage": "check_coverage",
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
    graph.add_edge("format_answer", "finalize")
    graph.add_edge("finalize", END)
    return graph.compile()


def _node(agent: Any, node_name: str, callback: Any):
    """把 Agent 节点函数包装为统一的 LangGraph 节点。"""

    def run(state: InternGraphState):
        """执行节点并规范化它返回的状态和事件。"""

        return normalize_node_result(callback(agent, state), state, node=node_name)

    return run


def _after_summarize(state: InternGraphState) -> str:
    """根据总结结果选择验证或结束分支。"""

    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        return "finalize"
    return (
        "verify_reasoning"
        if str(solve_state.get("lemma_next_decision") or "").lower()
        == "verify_reasoning"
        else "finalize"
    )


__all__ = ["build_workflow"]
