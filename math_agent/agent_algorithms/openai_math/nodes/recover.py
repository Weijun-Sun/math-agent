# OpenAI-Math 恢复节点：处理协议修复、重路由和验证失败后的控制分支。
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


def recover_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    action = str(state_value(state, "policy_action", "") or "").strip().lower()
    round_id = int(state_value(state, "round_id", 0) or 0)
    active_tools = list(state_value(state, "active_tools", []) or [])
    budgets = dict(state_value(state, "remaining_budget", {}) or {})
    reroute_request = state_value(state, "policy_reroute_request", {}) or {}
    if not isinstance(reroute_request, dict):
        reroute_request = {}
    repair_hint = str(
        reroute_request.get("reason")
        or reroute_request.get("capability")
        or state_value(state, "policy_decision_summary", "")
        or state_value(state, "repair_hint", "")
        or ""
    ).strip()
    payload = {
        "action": action or "stop",
        "decision_summary": str(state_value(state, "policy_decision_summary", "") or "").strip(),
        "plan": list(state_value(state, "policy_plan", []) or []),
        "current_step": safe_int(state_value(state, "policy_current_step", 0), 0),
        "policy_action": action or "stop",
        "policy_candidate_answer": str(state_value(state, "policy_candidate_answer", "") or "").strip(),
        "policy_reroute_request": reroute_request,
        "pending_tool_requests": list(state_value(state, "pending_tool_requests", []) or []),
        "repair_hint": repair_hint,
        "active_tools": active_tools,
        "budgets": budgets,
        "verification_report": state_value(state, "verification_report", {}),
    }
    fallback_used = bool(state_value(state, "fallback_reason_used", False))
    if not fallback_used:
        payload["round_id"] = round_id + 1
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="recover",
        policy_action=payload["policy_action"],
        policy_plan=payload["plan"],
        policy_current_step=payload["current_step"],
        policy_decision_summary=payload["decision_summary"],
        policy_candidate_answer=payload["policy_candidate_answer"],
        policy_reroute_request=reroute_request,
        pending_tool_requests=payload["pending_tool_requests"],
        repair_hint=repair_hint,
        loaded_tools=active_tools,
        active_tools=active_tools,
        round_id=payload.get("round_id", round_id),
        current_strategy=str(state_value(state, "current_strategy", "") or ""),
        active_hypothesis=str(state_value(state, "active_hypothesis", "") or ""),
    )
    if (
        not bool(payload["verification_report"].get("passed") if isinstance(payload["verification_report"], dict) else False)
        and not _has_runtime_action_error(state)
    ):
        solve_state = _record_failed_strategy(
            solve_state,
            strategy=str(state_value(state, "current_strategy", "") or ""),
            hypothesis=str(state_value(state, "active_hypothesis", "") or ""),
            reason=repair_hint or "verification_failed",
            round_id=round_id,
        )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "recover",
                "event_type": "recovery_selected",
                "content": {
                    "action": payload["action"],
                    "round": payload.get("round_id", round_id),
                    "repair_hint": repair_hint,
                    "pending_tool_count": len(payload["pending_tool_requests"]),
                    "verification_passed": bool(
                        isinstance(payload["verification_report"], dict)
                        and payload["verification_report"].get("passed")
                    ),
                    "budgets": budgets,
                },
            }
        ],
    }


def after_recover(agent: Any, state: Dict[str, Any]) -> str:
    report = state_value(state, "verification_report", {}) or {}
    if isinstance(report, dict) and report.get("passed") is True:
        return "finalize"
    if bool(state_value(state, "fallback_reason_used", False)):
        return "finalize"
    # Exhausting helper/tool calls does not exhaust the Controller's ability
    # to submit a locally reasoned result or report a typed runtime failure.
    if (
        not bool(state_value(state, "planning_enabled", False))
        and
        bool(agent.config.enable_fallback_reason)
        and _system_exception_requires_fallback(agent, state)
        and not _has_finalizable_answer(agent, state)
    ):
        return "fallback_reason"
    return "reason"


def _system_exception_requires_fallback(agent: Any, state: Dict[str, Any]) -> bool:
    """Allow fallback only for host/protocol/transport exhaustion."""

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


def _has_finalizable_answer(agent: Any, state: Dict[str, Any]) -> bool:
    del agent
    candidate_answer = str(state_value(state, "policy_candidate_answer", "") or "").strip()
    if candidate_answer and candidate_answer.upper() != "UNKNOWN":
        return True

    candidates = state_value(state, "compiled_candidates", []) or []
    if not isinstance(candidates, list):
        return False
    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        compiled = candidate.get("compiled_artifact", {}) or {}
        if not isinstance(compiled, dict):
            compiled = {}
        for value in (candidate.get("answer"), compiled.get("answer"), candidate.get("content")):
            answer = str(value or "").strip()
            if answer and answer.upper() != "UNKNOWN":
                return True
    return False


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
        counterexample="",
        round_id=round_id,
    )
    ledger = record_failed_strategy(
        solve_state.get("failed_strategy_ledger", []),
        method=strategy,
        hypothesis=hypothesis,
        reason=reason,
        counterexample="",
        round_id=round_id,
    )
    return merge_solve_state(
        solve_state,
        failed_strategies=failed_strategies,
        failed_strategy_ledger=ledger,
    )


def reroute_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    route = route_from_graph_state(state)
    reroute_request = state_value(state, "policy_reroute_request", {}) or {}
    if not isinstance(reroute_request, dict):
        reroute_request = {}
    requested_tool = str(
        reroute_request.get("tool_name")
        or reroute_request.get("tool")
        or ""
    ).strip()
    capability_hint = str(reroute_request.get("capability") or "").strip()
    repair_hint = str(
        reroute_request.get("reason")
        or capability_hint
        or state_value(state, "repair_hint", "")
        or ""
    )
    adjusted_route = adjust_route(route, repair_hint)
    parsed = parsed_problem_from_graph_state(state)
    active_tools = select_active_tools(agent, adjusted_route, parsed)
    allowed_without_math = {"solve_code_agent", "solve_local_goal"}
    if (
        requested_tool
        and agent.tool_dispatcher.has_available_tool(requested_tool)
        and (
            bool(getattr(agent.config, "enable_math_tools", True))
            or requested_tool in allowed_without_math
        )
    ):
        active_tools = [requested_tool, *(name for name in active_tools if name != requested_tool)][:8]
    elif capability_hint and bool(getattr(agent.config, "enable_math_tools", True)):
        hinted_tools = agent.tool_dispatcher.active_tool_names([capability_hint], limit=8)
        active_tools = list(dict.fromkeys([*hinted_tools, *active_tools]))[:8]
    adjusted_route.tools = active_tools
    payload = route_to_dict(adjusted_route)
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="route",
        route=payload,
        loaded_tools=active_tools,
        active_tools=active_tools,
    )
    solve_state["used_reroutes"] = int(solve_state.get("used_reroutes", 0)) + 1
    solve_state = refresh_remaining_budget(solve_state)
    solve_state = merge_solve_state(
        solve_state,
        round_id=int(state_value(state, "round_id", 0) or 0) + 1,
        plan_status="pending",
        current_plan_step={},
        current_plan_step_index=0,
    )
    solve_state = append_route_history(
        solve_state,
        payload,
        event="reroute",
        reason=repair_hint,
        requested_tool=requested_tool,
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "reroute",
                "event_type": "route_adjusted",
                "content": {
                    "round": int(state_value(state, "round_id", 0) or 0) + 1,
                    "repair_hint": repair_hint,
                    "requested_tool": requested_tool,
                    "requested_tool_activated": requested_tool in active_tools,
                    "active_tools": active_tools,
                    "route": payload,
                },
            }
        ],
    }

