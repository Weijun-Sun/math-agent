# Intern 证明恢复节点：根据证明错误位置、剩余预算和接力状态决定下一步。
from __future__ import annotations

from typing import Any, Dict

from .tool_selection import adjust_route, route_to_dict, select_active_tools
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
from .plan_failure_ledger import record_failed_strategy


def proof_recover_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    repair_hint = str(
        state_value(state, "proof_repair_hint", "")
        or _error_hint(state)
        or "Complete every proof part and repair the reported logical gap."
    ).strip()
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
    return decision if decision in {"proof_reason", "proof_finalize"} else "proof_finalize"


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


def proof_reroute_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """只调整证明路线，然后返回证明推理。"""

    route = route_from_graph_state(state)
    request = state_value(state, "policy_reroute_request", {}) or {}
    if not isinstance(request, dict):
        request = {}
    capability = str(request.get("capability") or "").strip()
    repair_hint = str(
        request.get("reason")
        or capability
        or state_value(state, "proof_repair_hint", "")
        or ""
    ).strip()
    adjusted = adjust_route(route, repair_hint)
    active_tools = select_active_tools(agent, adjusted, parsed_problem_from_graph_state(state))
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
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "proof_reroute",
                "event_type": "proof_route_adjusted",
                "content": {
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
