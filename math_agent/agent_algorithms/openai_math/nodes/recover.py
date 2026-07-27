# OpenAI-Math 恢复节点：处理协议修复、重路由和验证失败后的控制分支。
from __future__ import annotations

from typing import Any, Dict

from ..state import NodeResult


def recover_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    action = str(agent._state_value(state, "policy_action", "") or "").strip().lower()
    round_id = int(agent._state_value(state, "round_id", 0) or 0)
    active_tools = list(agent._state_value(state, "active_tools", []) or [])
    budgets = dict(agent._state_value(state, "budgets", {}) or {})
    reroute_request = agent._state_value(state, "policy_reroute_request", {}) or {}
    if not isinstance(reroute_request, dict):
        reroute_request = {}
    repair_hint = str(
        reroute_request.get("reason")
        or reroute_request.get("capability")
        or agent._state_value(state, "policy_decision_summary", "")
        or agent._state_value(state, "repair_hint", "")
        or ""
    ).strip()
    payload = {
        "action": action or "stop",
        "decision_summary": str(agent._state_value(state, "policy_decision_summary", "") or "").strip(),
        "plan": list(agent._state_value(state, "policy_plan", []) or []),
        "current_step": agent._safe_int(agent._state_value(state, "policy_current_step", 0), 0),
        "policy_action": action or "stop",
        "policy_candidate_answer": str(agent._state_value(state, "policy_candidate_answer", "") or "").strip(),
        "policy_reroute_request": reroute_request,
        "pending_tool_requests": list(agent._state_value(state, "pending_tool_requests", []) or []),
        "repair_hint": repair_hint,
        "active_tools": active_tools,
        "budgets": budgets,
        "verification_report": agent._state_value(state, "verification_report", {}),
    }
    if action == "call_tools" and round_id + 1 < max(1, agent.config.max_rounds):
        payload["round_id"] = round_id + 1
    solve_state = agent._merge_solve_state(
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
        remaining_budget=budgets,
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
    used = agent._safe_int(agent._state_value(state, "fallback_calls_used", 0), 0)
    if used >= agent._safe_int(getattr(agent.config, "max_fallback_calls", 1), 1):
        return False
    report = agent._state_value(state, "verification_report", {}) or {}
    if isinstance(report, dict) and bool(report.get("passed")):
        return False
    if bool(agent._state_value(state, "fallback_reason_used", False)):
        return False
    return _fallback_reason_has_material(agent, state) and _fallback_reason_needed(agent, state)


def _fallback_reason_has_material(agent: Any, state: Dict[str, Any]) -> bool:
    has_candidate = bool(
        agent._state_value(state, "compiled_candidates", [])
        or agent._state_value(state, "candidate_pool", [])
        or agent._state_value(state, "attempts", [])
    )
    has_tool_feedback = bool(agent._state_value(state, "tool_feedback", []))
    has_repair_hint = bool(str(agent._state_value(state, "repair_hint", "") or "").strip())
    has_raw_response = False
    for collection_name in ("compiled_candidates", "policy_candidates", "attempts", "candidate_pool"):
        for item in list(agent._state_value(state, collection_name, []) or []):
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
    policy_artifact = agent._state_value(state, "policy_artifact", {}) or {}
    if isinstance(policy_artifact, dict) and str(policy_artifact.get("raw_response") or "").strip():
        has_raw_response = True
    return has_candidate or has_tool_feedback or has_repair_hint or has_raw_response


def _fallback_reason_needed(agent: Any, state: Dict[str, Any]) -> bool:
    report = agent._state_value(state, "verification_report", {}) or {}
    verification_failed = isinstance(report, dict) and report.get("passed") is False
    errors = list(agent._state_value(state, "errors", []) or [])
    if verification_failed or errors:
        return True

    for collection_name in ("compiled_candidates", "policy_candidates", "attempts", "candidate_pool"):
        for item in list(agent._state_value(state, collection_name, []) or []):
            if not isinstance(item, dict):
                continue
            answer = str(item.get("answer") or "").strip()
            if not answer or agent._is_bad_short_answer(answer) or agent._needs_answer_repair(answer):
                return True
            if item.get("precheck_valid") is False or item.get("answer_valid") is False:
                return True
            artifact = item.get("policy_artifact", {})
            if isinstance(artifact, dict) and artifact.get("parse_ok") is False:
                return True

    policy_artifact = agent._state_value(state, "policy_artifact", {}) or {}
    if isinstance(policy_artifact, dict):
        if policy_artifact.get("parse_ok") is False:
            return True
        answer = str(policy_artifact.get("candidate_answer") or "").strip()
        if answer and agent._needs_answer_repair(answer):
            return True

    return False


def after_recover(agent: Any, state: Dict[str, Any]) -> str:
    action = str(agent._state_value(state, "policy_action", "") or "").strip().lower()
    if action == "call_tools":
        pending_requests = agent._state_value(state, "pending_tool_requests", [])
        if isinstance(pending_requests, list) and pending_requests:
            return "execute"
        return "repair"
    if action == "request_reroute":
        return "reroute"
    if _fallback_reason_available(agent, state):
        return "fallback_reason"
    if action in {"submit_answer", "stop"}:
        return "finalize"
    return "finalize"


def repair_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    next_round_id = int(agent._state_value(state, "round_id", 0) or 0) + 1
    repair_hint = str(
        agent._state_value(state, "repair_hint", "")
        or agent._state_value(state, "policy_decision_summary", "")
        or ""
    ).strip()
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="repair",
        round_id=next_round_id,
    )
    solve_state["used_reasoning_rounds"] = int(solve_state.get("used_reasoning_rounds", 0)) + 1
    solve_state = agent._refresh_remaining_budget(solve_state)
    solve_state, observation = agent._commit_observation(
        solve_state,
        request_id=f"repair_{agent._state_value(state, 'round_id', 0)}",
        source={"type": "controller", "name": "repair"},
        status="success",
        result={"repair_hint": repair_hint},
        result_type="repair_plan",
        verified=False,
        phase="repair",
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "repair",
                "event_type": "repair_planned",
                "content": {
                    "round": next_round_id,
                    "repair_hint": repair_hint,
                    "policy_action": agent._state_value(state, "policy_action", ""),
                },
            }
        ],
    }


def reroute_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    route = agent._route_from_graph_state(state)
    repair_hint = str(agent._state_value(state, "repair_hint", "") or "")
    adjusted_route = agent._adjust_route(route, repair_hint)
    payload = agent._route_to_dict(adjusted_route)
    parsed = agent._parsed_problem_from_graph_state(state)
    active_tools = agent._active_tool_names_for_policy(adjusted_route, parsed)
    solve_state = agent._merge_solve_state(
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
    solve_state = agent._refresh_remaining_budget(solve_state)
    solve_state = agent._merge_solve_state(
        solve_state,
        round_id=int(agent._state_value(state, "round_id", 0) or 0) + 1,
    )
    solve_state, observation = agent._commit_observation(
        solve_state,
        request_id=f"reroute_{agent._state_value(state, 'round_id', 0)}",
        source={"type": "controller", "name": "reroute"},
        status="success",
        result={
            "repair_hint": repair_hint,
            "active_tools": active_tools,
            "required_evidence": adjusted_route.required_evidence,
            "budgets": dict(adjusted_route.budgets),
        },
        result_type="route_plan",
        verified=True,
        phase="route",
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "reroute",
                "event_type": "route_adjusted",
                "content": {
                    "round": int(agent._state_value(state, "round_id", 0) or 0) + 1,
                    "repair_hint": repair_hint,
                    "route": payload,
                },
            }
        ],
    }

