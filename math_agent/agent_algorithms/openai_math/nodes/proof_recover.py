# OpenAI-Math 证明恢复节点：根据证明错误位置、剩余预算和接力状态决定下一步。
from __future__ import annotations

from typing import Any, Dict

from .route import adjust_route, route_to_dict, select_active_tools
from ..state import (
    NodeResult,
    append_route_history,
    merge_solve_state,
    parsed_problem_from_graph_state,
    refresh_remaining_budget,
    route_from_graph_state,
    safe_int,
    state_value,
)
from ..planning.failure_ledger import record_failed_strategy


def proof_recover_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    fallback_used = bool(state_value(state, "proof_fallback_used", False))
    repair_hint = str(
        state_value(state, "proof_repair_hint", "")
        or _error_hint(state)
        or "Complete every proof part and repair the reported logical gap."
    ).strip()
    if fallback_used:
        decision = "proof_finalize"
    elif (
        not bool(state_value(state, "planning_enabled", False))
        and
        bool(agent.config.enable_fallback_reason)
        and _system_exception_requires_fallback(agent, state)
        and not _has_finalizable_proof(agent, state)
    ):
        decision = "proof_fallback"
    else:
        decision = "proof_reason"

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
    if decision != "proof_finalize" and not _has_runtime_action_error(state):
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
                },
            }
        ],
    }


def after_proof_recover(agent: Any, state: Dict[str, Any]) -> str:
    del agent
    decision = str(state_value(state, "proof_recovery_decision", "proof_finalize") or "proof_finalize")
    return decision if decision in {"proof_reason", "proof_fallback", "proof_finalize"} else "proof_finalize"


def _system_exception_requires_fallback(agent: Any, state: Dict[str, Any]) -> bool:
    """Allow proof fallback only for host/protocol/transport exhaustion."""

    request_error = str(
        state_value(state, "model_request_error", "")
        or state_value(state, "request_error", "")
        or ""
    ).strip()
    if request_error:
        return True

    action_error = state_value(state, "action_request_error", {}) or {}
    if isinstance(action_error, dict):
        error_code = str(action_error.get("error_code") or "").strip()
        if error_code == "TOOL_NOT_FOUND":
            return True
        if error_code in {"PROTOCOL_PARSE_ERROR", "INVALID_ACTION", "INVALID_ARGUMENTS"}:
            return safe_int(state_value(state, "action_failure_streak", 0), 0) >= 2

    return False


def _has_runtime_action_error(state: Dict[str, Any]) -> bool:
    error = state_value(state, "action_request_error", {}) or {}
    if not isinstance(error, dict):
        return False
    return str(error.get("error_code") or "").strip() in {
        "PROTOCOL_PARSE_ERROR",
        "SCHEMA_VALIDATION_FAILED",
        "INVALID_ACTION",
        "ACTION_NOT_ALLOWED",
        "INVALID_ARGUMENTS",
        "TOOL_NOT_FOUND",
        "TOOL_NOT_ACTIVE",
        "BUDGET_EXHAUSTED",
        "HARNESS_INVARIANT_VIOLATION",
    }


def _has_finalizable_proof(agent: Any, state: Dict[str, Any]) -> bool:
    verified = state_value(state, "verified_conclusions", {}) or {}
    verified_items = verified.values() if isinstance(verified, dict) else verified
    if any(
        isinstance(item, dict) and item.get("status") == "verified"
        for item in verified_items
    ):
        return True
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
        plan_status="pending",
        current_plan_step={},
        current_plan_step_index=0,
    )
    solve_state["used_reroutes"] = safe_int(solve_state.get("used_reroutes"), 0) + 1
    solve_state = refresh_remaining_budget(solve_state)
    solve_state = merge_solve_state(
        solve_state,
        round_id=safe_int(state_value(state, "round_id", 0), 0) + 1,
    )
    solve_state = append_route_history(
        solve_state,
        route_payload,
        event="proof_reroute",
        reason=repair_hint,
        requested_tool=requested_tool,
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
    failed_strategies = record_failed_strategy(
        solve_state.get("failed_strategies", []),
        method=strategy,
        hypothesis=hypothesis,
        reason=reason,
        round_id=round_id,
    )
    ledger = record_failed_strategy(
        solve_state.get("failed_strategy_ledger", []),
        method=strategy,
        hypothesis=hypothesis,
        reason=reason,
        round_id=round_id,
    )
    return merge_solve_state(
        solve_state,
        failed_strategies=failed_strategies,
        failed_strategy_ledger=ledger,
    )


__all__ = ["after_proof_recover", "proof_recover_node", "proof_reroute_node"]
