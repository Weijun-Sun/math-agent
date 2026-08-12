# Intern 证明题工作流：定义证明搜索、工具反馈、确定性预检和修复循环。
from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from ..nodes import context as node_context
from ..nodes import commit_step as node_commit_step
from ..nodes import execute as node_execute
from ..nodes import format_answer as node_format_answer
from ..nodes import integrate as node_integrate
from ..nodes import plan as node_plan
from ..nodes import proof_finalize as node_proof_finalize
from ..nodes import proof_precheck as node_proof_precheck
from ..nodes import proof_reason as node_proof_reason
from ..nodes import proof_recover as node_proof_recover
from ..nodes import reason as node_reason
from ..nodes import recover as node_recover
from ..nodes import select_step as node_select_step
from ..nodes import verify_complete as node_verify_complete
from ..nodes import verify_step as node_verify_step
from ..state import InternGraphState
from ..nodes.plan_step_routing import active_step_route
from .logged_node import build_logged_node


def build_proof_workflow(agent: Any):
    """在题目抽取后构建证明专用工作流。"""

    graph = StateGraph(InternGraphState)
    graph.add_node("context", build_logged_node(agent, "context", node_context.build_skill_context_node))
    graph.add_node("plan", build_logged_node(agent, "plan", node_plan.plan_node))
    graph.add_node("select_step", build_logged_node(agent, "select_step", node_select_step.select_step_node))
    graph.add_node("proof_reason", build_logged_node(agent, "proof_reason", node_proof_reason.proof_reason_node))
    graph.add_node("reason", build_logged_node(agent, "reason", node_reason.reason_node))
    graph.add_node("execute", build_logged_node(agent, "execute", node_execute.execute_node))
    graph.add_node("commit_step", build_logged_node(agent, "commit_step", node_commit_step.commit_step_node))
    graph.add_node("verify_step", build_logged_node(agent, "verify_step", node_verify_step.verify_step_node))
    graph.add_node("verify_complete", build_logged_node(agent, "verify_complete", node_verify_complete.verify_complete_node))
    graph.add_node("integrate", build_logged_node(agent, "integrate", node_integrate.integrate_node))
    graph.add_node("format_answer", build_logged_node(agent, "format_answer", node_format_answer.format_answer_node))
    graph.add_node("proof_precheck", build_logged_node(agent, "proof_precheck", node_proof_precheck.proof_precheck_node))
    graph.add_node("proof_recover", build_logged_node(agent, "proof_recover", node_proof_recover.proof_recover_node))
    graph.add_node("recover", build_logged_node(agent, "recover", node_recover.recover_node))
    graph.add_node("proof_finalize", build_logged_node(agent, "proof_finalize", node_proof_finalize.proof_finalize_node))
    recover_destination = "proof_recover" if agent.config.enable_recover else "proof_reason"

    graph.add_conditional_edges(
        START,
        lambda state: _entry_node(agent, state),
        {
            "context": "context",
            "plan": "plan",
            "select_step": "select_step",
            "proof_reason": "proof_reason",
            "reason": "reason",
            "execute": "execute",
            "commit_step": "commit_step",
            "verify_step": "verify_step",
            "verify_complete": "verify_complete",
            "integrate": "integrate",
            "proof_precheck": "proof_precheck",
            "proof_recover": "proof_recover",
            "recover": "recover",
            "format_answer": "format_answer",
            "proof_finalize": "proof_finalize",
        },
    )
    graph.add_edge("context", "plan")
    graph.add_conditional_edges(
        "plan",
        _after_plan,
        {
            "select_step": "select_step",
            "proof_reason": "proof_reason",
            "proof_finalize": "proof_finalize",
        },
    )
    graph.add_conditional_edges(
        "select_step",
        _after_select_step,
        {
            "proof_reason": "proof_reason",
            "reason": "reason",
            "verify_step": "verify_step",
            "verify_complete": "verify_complete",
            "plan": "plan",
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
            "finalize": "proof_finalize",
            "reroute": recover_destination,
            "recover": "recover",
            "plan": "plan",
        },
    )
    graph.add_conditional_edges(
        "proof_reason",
        lambda state: node_proof_reason.after_proof_reason(agent, state),
        {
            "execute": "execute",
            "commit_step": "commit_step",
            "reroute": recover_destination,
            "proof_precheck": "proof_precheck",
            "proof_recover": recover_destination,
            "proof_finalize": "proof_finalize",
            "integrate": "integrate",
            "plan": "plan",
        },
    )
    graph.add_conditional_edges(
        "execute",
        _active_step_reasoner,
        {"proof_reason": "proof_reason", "reason": "reason"},
    )
    graph.add_edge("commit_step", "verify_step")
    graph.add_conditional_edges(
        "verify_step",
        lambda state: node_verify_step.after_step_verification(agent, state),
        {
            "verify_step": "verify_step",
            "select_step": "select_step",
            "verify_complete": "verify_complete",
            "plan": "plan",
            "finalize": "proof_finalize",
        },
    )
    graph.add_conditional_edges(
        "verify_complete",
        lambda state: node_verify_complete.after_verify_complete(agent, state),
        {
            "integrate": "integrate",
            "verify_complete": "verify_complete",
            "plan": "plan",
            "finalize": "proof_finalize",
        },
    )
    if agent.config.enable_answer_formatter:
        graph.add_edge("integrate", "format_answer")
        graph.add_edge("format_answer", "proof_finalize")
    else:
        graph.add_edge("integrate", "proof_finalize")
    graph.add_conditional_edges(
        "proof_precheck",
        lambda state: node_proof_precheck.after_proof_precheck(agent, state),
        {"integrate": "integrate", "proof_recover": recover_destination},
    )
    graph.add_conditional_edges(
        "recover",
        lambda state: node_recover.after_recover(agent, state),
        {
            "reason": "reason",
            "finalize": "proof_finalize",
        },
    )
    graph.add_conditional_edges(
        "proof_recover",
        lambda state: node_proof_recover.after_proof_recover(agent, state),
        {
            "proof_reason": "proof_reason",
            "proof_finalize": "proof_finalize",
        },
    )
    graph.add_edge("proof_finalize", END)
    return graph.compile()


def _after_plan(state: InternGraphState) -> str:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        return "proof_reason"
    if str(solve_state.get("plan_status") or "").strip().lower() == "blocked":
        return "proof_finalize"
    plan = solve_state.get("plan_state", {})
    steps = plan.get("steps", {}) if isinstance(plan, dict) else {}
    return "select_step" if solve_state.get("planning_enabled") and steps else "proof_reason"


def _entry_node(agent: Any, state: InternGraphState) -> str:
    """工作流故障后从检查点记录的证明节点恢复。"""

    candidate = str(state.get("resume_node") or "").strip()
    if candidate == "__continue__":
        source = str(state.get("resume_from_node") or "").strip()
        return _resume_destination(agent, source, state)
    allowed = {
        "route", "context", "plan", "select_step", "proof_reason", "reason",
        "execute", "commit_step", "verify_step", "verify_complete", "integrate",
        "proof_precheck", "proof_recover", "recover",
        "format_answer", "proof_finalize",
    }
    return candidate if candidate in allowed else "context"


def _resume_destination(agent: Any, source: str, state: InternGraphState) -> str:
    fixed = {
        "context": "plan",
        "execute": "proof_reason",
        "commit_step": "verify_step",
        "integrate": "format_answer" if agent.config.enable_answer_formatter else "proof_finalize",
        "format_answer": "proof_finalize",
        "proof_precheck": "integrate" if bool(state.get("solve_state", {}).get("proof_precheck", {}).get("passed")) else "proof_recover",
        "proof_finalize": "proof_finalize",
    }
    if source in fixed:
        return fixed[source]
    if source == "plan":
        return _after_plan(state)
    if source == "select_step":
        return _after_select_step(state)
    if source == "proof_reason":
        return node_proof_reason.after_proof_reason(agent, state)
    if source == "reason":
        return node_reason.after_reason(agent, state)
    if source == "verify_step":
        return node_verify_step.after_step_verification(agent, state)
    if source == "verify_complete":
        return node_verify_complete.after_verify_complete(agent, state)
    if source == "proof_recover":
        return node_proof_recover.after_proof_recover(agent, state)
    if source == "recover":
        return node_recover.after_recover(agent, state)
    return "context"


def _after_select_step(state: InternGraphState) -> str:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if isinstance(solve_state, dict) and str(
        solve_state.get("verification_transport_status") or ""
    ).lower() in {"unavailable", "cooldown"} and solve_state.get(
        "verification_pending_artifact_ids"
    ):
        return "verify_step"
    decision = str(solve_state.get("planning_decision", "") or "").strip().lower()
    if decision == "verify_complete":
        return "verify_complete"
    if decision == "replan":
        return "plan"
    return _active_step_reasoner(state)


def _active_step_reasoner(state: InternGraphState) -> str:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return active_step_route(
        solve_state,
        unknown_reasoner="proof_reason",
    ).reasoner


__all__ = ["build_proof_workflow"]
