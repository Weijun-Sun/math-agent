# OpenAI-Math 普通题工作流：定义计算题和常规问答题的节点拓扑。
from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from ..nodes import context as node_context
from ..nodes import commit_step as node_commit_step
from ..nodes import execute as node_execute
from ..nodes import fallback_reason as node_fallback_reason
from ..nodes import finalize as node_finalize
from ..nodes import format_answer as node_format_answer
from ..nodes import integrate as node_integrate
from ..nodes import plan as node_plan
from ..nodes import reason as node_reason
from ..nodes import select_step as node_select_step
from ..nodes import recover as node_recover
from ..nodes import route as node_route
from ..nodes import verify_complete as node_verify_complete
from ..nodes import verify_step as node_verify_step
from ..state import OpenAIMathGraphState
from ..state import normalize_node_result


def _logged_node(agent: Any, node_name: str, callback):
    def run(state: OpenAIMathGraphState):
        runtime = getattr(agent, "workflow_runtime", None)
        if runtime is not None:
            runtime.before_node(state, node_name)
        result = normalize_node_result(callback(agent, state), state, node=node_name)
        if runtime is not None:
            result = runtime.commit_node_result(state, node_name, result)
            runtime.after_node(state, node_name, result)
        return result

    return run


def build_general_workflow(agent: Any):
    """Build the existing general-purpose solving workflow after extraction."""

    graph = StateGraph(OpenAIMathGraphState)
    graph.add_node("route", _logged_node(agent, "route", node_route.build_route_node))
    graph.add_node("context", _logged_node(agent, "context", node_context.build_skill_context_node))
    graph.add_node("plan", _logged_node(agent, "plan", node_plan.plan_node))
    graph.add_node("select_step", _logged_node(agent, "select_step", node_select_step.select_step_node))
    graph.add_node("reason", _logged_node(agent, "reason", node_reason.reason_node))
    graph.add_node("execute", _logged_node(agent, "execute", node_execute.execute_node))
    graph.add_node("commit_step", _logged_node(agent, "commit_step", node_commit_step.commit_step_node))
    graph.add_node("verify_step", _logged_node(agent, "verify_step", node_verify_step.verify_step_node))
    graph.add_node("verify_complete", _logged_node(agent, "verify_complete", node_verify_complete.verify_complete_node))
    graph.add_node("integrate", _logged_node(agent, "integrate", node_integrate.integrate_node))
    graph.add_node("recover", _logged_node(agent, "recover", node_recover.recover_node))
    graph.add_node("fallback_reason", _logged_node(agent, "fallback_reason", node_fallback_reason.fallback_reason_node))
    graph.add_node("format_answer", _logged_node(agent, "format_answer", node_format_answer.format_answer_node))
    graph.add_node("reroute", _logged_node(agent, "reroute", node_recover.reroute_node))
    graph.add_node("finalize", _logged_node(agent, "finalize", node_finalize.finalize_answer_node))
    recover_destination = "recover" if agent.config.enable_recover else "reason"

    graph.add_conditional_edges(
        START,
        lambda state: _entry_node(agent, state),
        {
            "route": "route",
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
            "fallback_reason": "fallback_reason",
            "format_answer": "format_answer",
            "reroute": "reroute",
            "finalize": "finalize",
        },
    )
    # Planning is an explicit graph stage before selecting the first step.
    graph.add_edge("route", "context")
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
            "reroute": "reroute",
            "fallback_reason": "fallback_reason",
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
            "fallback_reason": "fallback_reason",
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
            "fallback_reason": "fallback_reason",
            "finalize": "finalize",
        },
    )
    if agent.config.enable_answer_formatter:
        graph.add_edge("fallback_reason", "format_answer")
    else:
        graph.add_edge("fallback_reason", "finalize")
    graph.add_edge("reroute", "context")
    graph.add_edge("finalize", END)
    return graph.compile()


def _after_plan(state: OpenAIMathGraphState) -> str:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        return "reason"
    if str(solve_state.get("plan_status") or "").strip().lower() == "blocked":
        return "finalize"
    plan = solve_state.get("plan_state", {})
    steps = plan.get("steps", {}) if isinstance(plan, dict) else {}
    return "select_step" if solve_state.get("planning_enabled") and steps else "reason"


def _entry_node(agent: Any, state: OpenAIMathGraphState) -> str:
    """Resume at the failed node when a local checkpoint is replayed."""

    candidate = str(state.get("resume_node") or "").strip()
    if candidate == "__continue__":
        source = str(state.get("resume_from_node") or "").strip()
        return _resume_destination(agent, source, state)
    allowed = {
        "route", "context", "plan", "select_step", "reason", "execute",
        "commit_step", "verify_step", "verify_complete", "integrate",
        "recover", "fallback_reason", "format_answer", "reroute", "finalize",
    }
    return candidate if candidate in allowed else "route"


def _resume_destination(agent: Any, source: str, state: OpenAIMathGraphState) -> str:
    """Resolve the edge after a node whose pending write was replayed."""

    fixed = {
        "route": "context",
        "context": "plan",
        "execute": "reason",
        "commit_step": "verify_step",
        "integrate": "format_answer" if agent.config.enable_answer_formatter else "finalize",
        "format_answer": "finalize",
        "reroute": "context",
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
    if source == "fallback_reason":
        return "format_answer" if agent.config.enable_answer_formatter else "finalize"
    return "route"


def _after_select_step(state: OpenAIMathGraphState) -> str:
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
