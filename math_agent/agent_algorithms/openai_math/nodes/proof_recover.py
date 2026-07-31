# OpenAI-Math 证明恢复节点：根据证明错误位置、剩余预算和接力状态决定下一步。
from __future__ import annotations

from typing import Any, Dict

from .route import adjust_route, route_to_dict, select_active_tools
from ..state import (
    NodeResult,
    merge_solve_state,
    parsed_problem_from_graph_state,
    refresh_remaining_budget,
    route_from_graph_state,
    safe_int,
    state_value,
)


def proof_recover_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    remaining = dict(state_value(state, "remaining_budget", {}) or {})
    remaining_rounds = safe_int(remaining.get("reasoning_rounds"), 0)
    fallback_used = bool(state_value(state, "proof_fallback_used", False))
    repair_hint = str(
        state_value(state, "proof_repair_hint", "")
        or _error_hint(state)
        or "Complete every proof part and repair the reported logical gap."
    ).strip()
    if fallback_used:
        decision = "proof_finalize"
    elif remaining_rounds > 0:
        decision = "proof_reason"
    elif bool(agent.config.enable_fallback_reason) and not _has_finalizable_proof(agent, state):
        decision = "proof_fallback"
    else:
        decision = "proof_finalize"

    round_id = safe_int(state_value(state, "round_id", 0), 0)
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="proof_recover",
        proof_repair_hint=repair_hint,
        proof_recovery_decision=decision,
        round_id=round_id + 1 if decision == "proof_reason" else round_id,
        current_strategy=str(state_value(state, "current_strategy", "") or ""),
        active_hypothesis=str(state_value(state, "active_hypothesis", "") or ""),
    )
    if decision != "proof_finalize":
        solve_state = _record_failed_strategy(
            solve_state,
            strategy=str(state_value(state, "current_strategy", "") or ""),
            hypothesis=str(state_value(state, "active_hypothesis", "") or ""),
            reason=repair_hint or decision,
            round_id=round_id,
        )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "proof_recover",
                "event_type": "proof_recovery_selected",
                "content": {
                    "decision": decision,
                    "repair_hint": repair_hint,
                    "remaining_reasoning_rounds": remaining_rounds,
                },
            }
        ],
    }


def after_proof_recover(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    decision = str(state_value(state, "proof_recovery_decision", "proof_finalize") or "proof_finalize")
    return decision if decision in {"proof_reason", "proof_fallback", "proof_finalize"} else "proof_finalize"


def _has_finalizable_proof(agent: Any, state: Dict[str, Any]) -> bool:
    verified = state_value(state, "verified_conclusions", {}) or {}
    verified_items = verified.values() if isinstance(verified, dict) else verified
    if any(
        isinstance(item, dict) and item.get("status") == "verified"
        for item in verified_items
    ):
        return True
    if bool(agent.config.enable_verifier):
        return False
    submissions = state_value(state, "proof_submissions", []) or []
    return any(
        isinstance(item, dict)
        and bool(str(item.get("content") or item.get("proof") or "").strip())
        for item in submissions
    )


def proof_reroute_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Adjust only the proof route and return to proof reasoning."""

    route = route_from_graph_state(state)
    request = state_value(state, "policy_reroute_request", {}) or {}
    if not isinstance(request, dict):
        request = {}
    requested_tool = str(request.get("tool_name") or request.get("tool") or "").strip()
    capability = str(request.get("capability") or "").strip()
    repair_hint = str(
        request.get("reason")
        or capability
        or state_value(state, "proof_repair_hint", "")
        or ""
    ).strip()
    adjusted = adjust_route(route, repair_hint)
    active_tools = select_active_tools(agent, adjusted, parsed_problem_from_graph_state(state))
    if requested_tool and agent.tool_dispatcher.has_available_tool(requested_tool):
        active_tools = [requested_tool, *(name for name in active_tools if name != requested_tool)][:8]
    elif capability:
        hinted = agent.tool_dispatcher.active_tool_names([capability], limit=8)
        active_tools = list(dict.fromkeys([*hinted, *active_tools]))[:8]
    adjusted.tools = active_tools
    route_payload = route_to_dict(adjusted)

    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="proof_route",
        route=route_payload,
        active_tools=active_tools,
        loaded_tools=active_tools,
    )
    solve_state["used_reroutes"] = safe_int(solve_state.get("used_reroutes"), 0) + 1
    solve_state = refresh_remaining_budget(solve_state)
    solve_state = merge_solve_state(
        solve_state,
        round_id=safe_int(state_value(state, "round_id", 0), 0) + 1,
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "proof_reroute",
                "event_type": "proof_route_adjusted",
                "content": {
                    "requested_tool": requested_tool,
                    "requested_tool_activated": requested_tool in active_tools,
                    "active_tools": active_tools,
                    "repair_hint": repair_hint,
                },
            }
        ],
    }


def _error_hint(state: Dict[str, Any]) -> str:
    errors = list(state_value(state, "errors", []) or [])
    if not errors or not isinstance(errors[-1], dict):
        return ""
    return str(errors[-1].get("repair_hint") or errors[-1].get("message") or "")


def _record_failed_strategy(
    solve_state: Dict[str, Any],
    *,
    strategy: str,
    hypothesis: str,
    reason: str,
    round_id: int,
) -> Dict[str, Any]:
    if not strategy and not hypothesis:
        return solve_state
    record = {
        "strategy": strategy or "unknown",
        "hypothesis": hypothesis or "",
        "reason": reason or "failed",
        "round": round_id,
        "status": "failed",
    }
    failed_strategies = list(solve_state.get("failed_strategies", []) or [])
    if record not in failed_strategies:
        failed_strategies.append(record)
    return merge_solve_state(solve_state, failed_strategies=failed_strategies)


__all__ = ["after_proof_recover", "proof_recover_node", "proof_reroute_node"]
