# OpenAI-Math 恢复节点：处理协议修复、重路由和验证失败后的控制分支。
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
    if action == "call_tools" and round_id + 1 < max(1, agent.config.max_rounds):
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


def _fallback_reason_available(agent: Any, state: Dict[str, Any]) -> bool:
    if not bool(getattr(agent.config, "enable_fallback_reason", True)):
        return False
    used = safe_int(state_value(state, "fallback_calls_used", 0), 0)
    if used >= safe_int(getattr(agent.config, "max_fallback_calls", 1), 1):
        return False
    report = state_value(state, "verification_report", {}) or {}
    if isinstance(report, dict) and bool(report.get("passed")):
        return False
    if bool(state_value(state, "fallback_reason_used", False)):
        return False
    return _fallback_reason_has_material(agent, state) and _fallback_reason_needed(agent, state)


def _fallback_reason_has_material(agent: Any, state: Dict[str, Any]) -> bool:
    has_candidate = bool(
        state_value(state, "compiled_candidates", [])
        or state_value(state, "candidate_pool", [])
        or state_value(state, "attempts", [])
    )
    has_tool_feedback = bool(state_value(state, "tool_feedback", []))
    has_repair_hint = bool(str(state_value(state, "repair_hint", "") or "").strip())
    has_raw_response = False
    for collection_name in ("compiled_candidates", "policy_candidates", "attempts", "candidate_pool"):
        for item in list(state_value(state, collection_name, []) or []):
            if not isinstance(item, dict):
                continue
            artifact = item.get("policy_artifact", {})
            if isinstance(artifact, dict) and str(artifact.get("raw_response") or artifact.get("normalized_response") or "").strip():
                has_raw_response = True
                break
            if str(item.get("raw_response") or item.get("content") or "").strip():
                has_raw_response = True
                break
        if has_raw_response:
            break
    policy_artifact = state_value(state, "policy_artifact", {}) or {}
    if isinstance(policy_artifact, dict) and str(policy_artifact.get("raw_response") or "").strip():
        has_raw_response = True
    return has_candidate or has_tool_feedback or has_repair_hint or has_raw_response


def _fallback_reason_needed(agent: Any, state: Dict[str, Any]) -> bool:
    del agent
    report = state_value(state, "verification_report", {}) or {}
    verification_failed = isinstance(report, dict) and report.get("passed") is False
    errors = list(state_value(state, "errors", []) or [])
    if verification_failed or errors:
        return True

    for collection_name in ("compiled_candidates", "policy_candidates", "attempts", "candidate_pool"):
        for item in list(state_value(state, collection_name, []) or []):
            if not isinstance(item, dict):
                continue
            answer = str(item.get("answer") or "").strip()
            if not _usable_answer(answer):
                return True
            if item.get("precheck_valid") is False or item.get("answer_valid") is False:
                return True
            artifact = item.get("policy_artifact", {})
            if isinstance(artifact, dict) and artifact.get("parse_ok") is False:
                return True

    policy_artifact = state_value(state, "policy_artifact", {}) or {}
    if isinstance(policy_artifact, dict):
        if policy_artifact.get("parse_ok") is False:
            return True
        answer = str(policy_artifact.get("candidate_answer") or "").strip()
        if answer and not _usable_answer(answer):
            return True

    return False


def _usable_answer(answer: str) -> bool:
    normalized = str(answer or "").strip().upper()
    if not normalized or normalized in {"UNKNOWN", "NONE", "NULL", "N/A"}:
        return False
    return not normalized.endswith(("=", "+", "-", "*", "/", "\\", "^", "_", "{"))


def after_recover(agent: Any, state: Dict[str, Any]) -> str:
    report = state_value(state, "verification_report", {}) or {}
    if isinstance(report, dict) and report.get("passed") is True:
        return "finalize"
    if isinstance(report, dict) and report.get("passed") is False:
        if _fallback_reason_available(agent, state):
            return "fallback_reason"
        return "finalize"
    if _fallback_reason_available(agent, state):
        return "fallback_reason"
    return "finalize"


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
    payload = route_to_dict(adjusted_route)
    parsed = parsed_problem_from_graph_state(state)
    active_tools = select_active_tools(agent, adjusted_route, parsed)
    if requested_tool and agent.tool_dispatcher.has_available_tool(requested_tool):
        active_tools = [requested_tool, *(name for name in active_tools if name != requested_tool)][:8]
    elif capability_hint:
        hinted_tools = agent.tool_dispatcher.active_tool_names([capability_hint], limit=8)
        active_tools = list(dict.fromkeys([*hinted_tools, *active_tools]))[:8]
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="route",
        route=payload,
        routes=[payload],
        capabilities=adjusted_route.capabilities,
        active_capabilities=adjusted_route.capabilities,
        loaded_tools=active_tools,
        active_tools=active_tools,
        required_evidence=adjusted_route.required_evidence,
        remaining_budget=dict(adjusted_route.budgets),
    )
    solve_state["used_reroutes"] = int(solve_state.get("used_reroutes", 0)) + 1
    solve_state = refresh_remaining_budget(solve_state)
    solve_state = merge_solve_state(
        solve_state,
        round_id=int(state_value(state, "round_id", 0) or 0) + 1,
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

