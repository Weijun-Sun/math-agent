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


def build_proof_workflow(agent: Any):
    """Build the proof-specific workflow after problem extraction."""

    graph = StateGraph(OpenAIMathGraphState)
    graph.add_node("route", _logged_node(agent, "route", node_route.build_route_node))
<<<<<<< HEAD
    graph.add_node("context", _logged_node(agent, "context", node_context.build_skill_context_node))
    graph.add_node("plan", _logged_node(agent, "plan", node_plan.plan_node))
    graph.add_node("select_step", _logged_node(agent, "select_step", node_select_step.select_step_node))
=======
    graph.add_node("context", _logged_node(agent, "context", node_context.build_rule_context_node))
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    graph.add_node("proof_reason", _logged_node(agent, "proof_reason", node_proof_reason.proof_reason_node))
    graph.add_node("execute", _logged_node(agent, "execute", node_execute.execute_node))
    graph.add_node("proof_reroute", _logged_node(agent, "proof_reroute", node_proof_recover.proof_reroute_node))
    graph.add_node("proof_precheck", _logged_node(agent, "proof_precheck", node_proof_precheck.proof_precheck_node))
    graph.add_node("proof_verify", _logged_node(agent, "proof_verify", node_proof_verify.proof_verify_node))
    graph.add_node("proof_recover", _logged_node(agent, "proof_recover", node_proof_recover.proof_recover_node))
    graph.add_node("proof_fallback", _logged_node(agent, "proof_fallback", node_proof_fallback.proof_fallback_node))
    graph.add_node("proof_finalize", _logged_node(agent, "proof_finalize", node_proof_finalize.proof_finalize_node))
    recover_destination = "proof_recover" if agent.config.enable_recover else "proof_reason"

    graph.add_conditional_edges(
        START,
        lambda state: _entry_node(agent, state),
        {
            "route": "route",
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
            "proof_reroute": "proof_reroute",
            "proof_precheck": "proof_precheck",
            "proof_recover": "proof_recover",
            "recover": "recover",
            "proof_fallback": "proof_fallback",
            "format_answer": "format_answer",
            "proof_finalize": "proof_finalize",
        },
    )
    graph.add_edge("route", "context")
    graph.add_edge("context", "proof_reason")
    graph.add_conditional_edges(
        "proof_reason",
        lambda state: node_proof_reason.after_proof_reason(agent, state),
        {
            "execute": "execute",
            "reroute": "proof_reroute",
            "proof_precheck": "proof_precheck",
            "proof_recover": recover_destination,
            "proof_fallback": "proof_fallback",
            "proof_finalize": "proof_finalize",
        },
    )
    graph.add_edge("execute", "proof_reason")
    graph.add_edge("proof_reroute", "proof_reason")
    graph.add_conditional_edges(
        "proof_precheck",
        lambda state: node_proof_precheck.after_proof_precheck(agent, state),
        {"proof_verify": "proof_verify", "proof_recover": recover_destination},
    )
    graph.add_conditional_edges(
        "proof_verify",
        lambda state: node_proof_verify.after_proof_verify(agent, state),
        {"proof_finalize": "proof_finalize", "proof_recover": recover_destination},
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


<<<<<<< HEAD
def _after_plan(state: OpenAIMathGraphState) -> str:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        return "proof_reason"
    if str(solve_state.get("plan_status") or "").strip().lower() == "blocked":
        return "proof_finalize"
    plan = solve_state.get("plan_state", {})
    steps = plan.get("steps", {}) if isinstance(plan, dict) else {}
    return "select_step" if solve_state.get("planning_enabled") and steps else "proof_reason"


def _entry_node(agent: Any, state: OpenAIMathGraphState) -> str:
    """Resume at the checkpointed proof node after a workflow fault."""

    candidate = str(state.get("resume_node") or "").strip()
    if candidate == "__continue__":
        source = str(state.get("resume_from_node") or "").strip()
        return _resume_destination(agent, source, state)
    allowed = {
        "route", "context", "plan", "select_step", "proof_reason", "reason",
        "execute", "commit_step", "verify_step", "verify_complete", "integrate",
        "proof_reroute", "proof_precheck", "proof_recover", "recover",
        "proof_fallback", "format_answer", "proof_finalize",
    }
    return candidate if candidate in allowed else "route"


def _resume_destination(agent: Any, source: str, state: OpenAIMathGraphState) -> str:
    fixed = {
        "route": "context",
        "context": "plan",
        "execute": "proof_reason",
        "commit_step": "verify_step",
        "integrate": "format_answer" if agent.config.enable_answer_formatter else "proof_finalize",
        "format_answer": "proof_finalize",
        "proof_reroute": "proof_reason",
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
    if source == "proof_fallback":
        return _after_proof_fallback(agent, state)
    return "route"


def _after_select_step(state: OpenAIMathGraphState) -> str:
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


def _active_step_reasoner(state: OpenAIMathGraphState) -> str:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return active_step_route(
        solve_state,
        unknown_reasoner="proof_reason",
    ).reasoner


def _after_proof_fallback(agent: Any, state: OpenAIMathGraphState) -> str:
    solve_state = state.get("solve_state", {}) if isinstance(state, dict) else {}
    if not isinstance(solve_state, dict):
        return "proof_finalize"
    if bool(solve_state.get("proof_fallback_parse_failed")):
        plan = solve_state.get("plan_state", {})
        steps = plan.get("steps", {}) if isinstance(plan, dict) else {}
        if any(
            isinstance(step, dict)
            and str(step.get("status") or "").lower() in {"active", "pending", "ready"}
            for step in steps.values()
        ):
            return _active_step_reasoner(state)
    plan = solve_state.get("plan_state", {})
    steps = plan.get("steps", {}) if isinstance(plan, dict) else {}
    if any(
        isinstance(step, dict)
        and str(step.get("status") or "").lower() in {"active", "pending", "ready", "verifying"}
        for step in steps.values()
    ):
        # A full-proof fallback must never bypass the staged proof obligations.
        return "plan"
    return "proof_precheck"


=======
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
__all__ = ["build_proof_workflow"]
