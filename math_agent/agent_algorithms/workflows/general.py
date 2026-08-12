# Intern 普通题工作流：定义计算题和常规问答题的节点拓扑。
from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from ..nodes import context as node_context
from ..nodes import commit_step as node_commit_step
from ..nodes import execute as node_execute
from ..nodes import finalize as node_finalize
from ..nodes import format_answer as node_format_answer
from ..nodes import integrate as node_integrate
from ..nodes import plan as node_plan
from ..nodes import reason as node_reason
from ..nodes import select_step as node_select_step
from ..nodes import recover as node_recover
from ..nodes import verify_complete as node_verify_complete
from ..nodes import verify_step as node_verify_step
from ..state import InternGraphState
from .logged_node import build_logged_node


def build_general_workflow(agent: Any):
    """在题目抽取后构建现有通用求解工作流。"""

    graph = StateGraph(InternGraphState)
    graph.add_node("context", build_logged_node(agent, "context", node_context.build_skill_context_node))
    graph.add_node("plan", build_logged_node(agent, "plan", node_plan.plan_node))
    graph.add_node("select_step", build_logged_node(agent, "select_step", node_select_step.select_step_node))
    graph.add_node("reason", build_logged_node(agent, "reason", node_reason.reason_node))
    graph.add_node("execute", build_logged_node(agent, "execute", node_execute.execute_node))
    graph.add_node("commit_step", build_logged_node(agent, "commit_step", node_commit_step.commit_step_node))
    graph.add_node("verify_step", build_logged_node(agent, "verify_step", node_verify_step.verify_step_node))
    graph.add_node("verify_complete", build_logged_node(agent, "verify_complete", node_verify_complete.verify_complete_node))
    graph.add_node("integrate", build_logged_node(agent, "integrate", node_integrate.integrate_node))
    graph.add_node("recover", build_logged_node(agent, "recover", node_recover.recover_node))
    graph.add_node("format_answer", build_logged_node(agent, "format_answer", node_format_answer.format_answer_node))
    graph.add_node("finalize", build_logged_node(agent, "finalize", node_finalize.finalize_answer_node))
    recover_destination = "recover" if agent.config.enable_recover else "reason"

    graph.add_conditional_edges(
        START,
        lambda state: _entry_node(agent, state),
        {
            "context": "context",
            "plan": "plan",
            "select_step": "select_step",
            "reason": "reason",
            "execute": "execute",
            "commit_step": "commit_step",
            "verify_step": "verify_step",
            "verify_complete": "verify_complete",
            "integrate": "integrate",
            "recover": "recover",
            "format_answer": "format_answer",
            "finalize": "finalize",
        },
    )
    # 规划是在选择首个步骤前显式执行的图阶段。
    graph.add_edge("context", "plan")
    graph.add_conditional_edges(
        "plan",
        _after_plan,
        {
            "select_step": "select_step",
            "reason": "reason",
            "finalize": "finalize",
        },
    )
    graph.add_conditional_edges(
        "select_step",
        _after_select_step,
        {
            "reason": "reason",
            "verify_complete": "verify_complete",
            "plan": "plan",
            "finalize": "finalize",
        },
    )
    graph.add_conditional_edges(
        "reason",
        lambda state: node_reason.after_reason(agent, state),
        {
            "reason": "reason",
            "execute": "execute",
            "commit_step": "commit_step",
            "format_answer": "format_answer",
            "finalize": "finalize",
            "reroute": recover_destination,
            "recover": recover_destination,
            "plan": "plan",
        },
    )
    graph.add_edge("execute", "reason")
    graph.add_edge("commit_step", "verify_step")
    graph.add_conditional_edges(
        "verify_step",
        lambda state: node_verify_step.after_step_verification(agent, state),
        {
            "select_step": "select_step",
            "reason": "reason",
            "verify_step": "verify_step",
            "verify_complete": "verify_complete",
            "plan": "plan",
            "verify_step": "verify_step",
            "format_answer": "format_answer",
            "finalize": "finalize",
        },
    )
    graph.add_conditional_edges(
        "verify_complete",
        lambda state: node_verify_complete.after_verify_complete(agent, state),
        {
            "integrate": "integrate",
            "verify_complete": "verify_complete",
            "plan": "plan",
            "finalize": "finalize",
        },
    )
    if agent.config.enable_answer_formatter:
        graph.add_edge("integrate", "format_answer")
    else:
        graph.add_edge("integrate", "finalize")
    graph.add_edge("format_answer", "finalize")
    graph.add_conditional_edges(
        "recover",
        lambda state: node_recover.after_recover(agent, state),
        {
            "reason": "reason",
            "finalize": "finalize",
        },
    )
    graph.add_edge("finalize", END)
    return graph.compile()


def _after_plan(state: InternGraphState) -> str:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        return "reason"
    if str(solve_state.get("plan_status") or "").strip().lower() == "blocked":
        return "finalize"
    plan = solve_state.get("plan_state", {})
    steps = plan.get("steps", {}) if isinstance(plan, dict) else {}
    return "select_step" if solve_state.get("planning_enabled") and steps else "reason"


def _entry_node(agent: Any, state: InternGraphState) -> str:
    """重放本地检查点时从失败节点恢复。"""

    candidate = str(state.get("resume_node") or "").strip()
    if candidate == "__continue__":
        source = str(state.get("resume_from_node") or "").strip()
        return _resume_destination(agent, source, state)
    allowed = {
        "context", "plan", "select_step", "reason", "execute",
        "commit_step", "verify_step", "verify_complete", "integrate",
        "recover", "format_answer", "finalize",
    }
    return candidate if candidate in allowed else "context"


def _resume_destination(agent: Any, source: str, state: InternGraphState) -> str:
    """解析已重放待处理写入的节点之后应走的边。"""

    fixed = {
        "context": "plan",
        "execute": "reason",
        "commit_step": "verify_step",
        "integrate": "format_answer" if agent.config.enable_answer_formatter else "finalize",
        "format_answer": "finalize",
        "finalize": "finalize",
    }
    if source in fixed:
        return fixed[source]
    if source == "plan":
        return _after_plan(state)
    if source == "select_step":
        return _after_select_step(state)
    if source == "reason":
        return node_reason.after_reason(agent, state)
    if source == "verify_step":
        return node_verify_step.after_step_verification(agent, state)
    if source == "verify_complete":
        return node_verify_complete.after_verify_complete(agent, state)
    if source == "recover":
        return node_recover.after_recover(agent, state)
    return "context"


def _after_select_step(state: InternGraphState) -> str:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        return "reason"
    if str(solve_state.get("verification_transport_status") or "").lower() in {
        "unavailable",
        "cooldown",
    } and solve_state.get("verification_pending_artifact_ids"):
        return "verify_step"
    decision = str(solve_state.get("planning_decision", "") or "").strip().lower()
    if decision == "verify_complete":
        return "verify_complete"
    if decision == "replan":
        return "plan"
    return "reason"


__all__ = ["build_general_workflow"]
