# DRT-Math 恢复节点：处理协议修复、重路由和验证失败后的控制分支。
from __future__ import annotations

from typing import Any, Dict


def recover_node(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
    action = str(state.get("policy_action") or "").strip().lower()
    round_id = int(state.get("round_id", 0))
    active_tools = list(state.get("active_tools", []))
    budgets = dict(state.get("budgets", {}) or {})
    reroute_request = state.get("policy_reroute_request") or {}
    if not isinstance(reroute_request, dict):
        reroute_request = {}
    repair_hint = str(
        reroute_request.get("reason")
        or reroute_request.get("capability")
        or state.get("policy_decision_summary")
        or state.get("repair_hint")
        or ""
    ).strip()
    payload = {
        "action": action or "stop",
        "decision_summary": str(state.get("policy_decision_summary") or "").strip(),
        "plan": list(state.get("policy_plan", [])),
        "current_step": agent._safe_int(state.get("policy_current_step"), 0),
        "policy_action": action or "stop",
        "policy_candidate_answer": str(state.get("policy_candidate_answer") or "").strip(),
        "policy_reroute_request": reroute_request,
        "pending_tool_requests": list(state.get("pending_tool_requests", []) or []),
        "repair_hint": repair_hint,
        "active_tools": active_tools,
        "budgets": budgets,
        "verification_report": state.get("verification_report", {}),
    }
    if action == "call_tools" and round_id + 1 < max(1, agent.config.max_rounds):
        payload["round_id"] = round_id + 1
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="recover",
        loaded_tools=active_tools,
        active_tools=active_tools,
        remaining_budget=budgets,
    )
    return {
        "solve_state": solve_state,
        **payload,
        "latest_observations": [
            {
                "step": "recover",
                "content": {
                    "action": payload["action"],
                    "current_step": payload["current_step"],
                    "repair_hint": repair_hint,
                },
            }
        ],
        "trace": [
            {
                "step": "recover",
                "content": payload,
            }
        ],
    }


def _fallback_reason_available(agent: Any, state: Dict[str, Any]) -> bool:
    if not bool(getattr(agent.config, "enable_fallback_reason", True)):
        return False
    used = agent._safe_int(state.get("fallback_calls_used"), 0)
    if used >= agent._safe_int(getattr(agent.config, "max_fallback_calls", 1), 1):
        return False
    report = state.get("verification_report", {})
    if isinstance(report, dict) and bool(report.get("passed")):
        return False
    if bool(state.get("fallback_reason_used", False)):
        return False
    return _fallback_reason_has_material(agent, state) and _fallback_reason_needed(agent, state)


def _fallback_reason_has_material(agent: Any, state: Dict[str, Any]) -> bool:
    has_candidate = bool(state.get("compiled_candidates") or state.get("candidate_pool") or state.get("attempts"))
    has_tool_feedback = bool(state.get("tool_feedback"))
    has_repair_hint = bool(str(state.get("repair_hint") or "").strip())
    has_raw_response = False
    for collection_name in ("compiled_candidates", "policy_candidates", "attempts", "candidate_pool"):
        for item in list(state.get(collection_name, []) or []):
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
    policy_artifact = state.get("policy_artifact", {})
    if isinstance(policy_artifact, dict) and str(policy_artifact.get("raw_response") or "").strip():
        has_raw_response = True
    return has_candidate or has_tool_feedback or has_repair_hint or has_raw_response


def _fallback_reason_needed(agent: Any, state: Dict[str, Any]) -> bool:
    report = state.get("verification_report", {})
    verification_failed = isinstance(report, dict) and report.get("passed") is False
    errors = list(state.get("errors", []) or [])
    if verification_failed or errors:
        return True

    for collection_name in ("compiled_candidates", "policy_candidates", "attempts", "candidate_pool"):
        for item in list(state.get(collection_name, []) or []):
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

    policy_artifact = state.get("policy_artifact", {})
    if isinstance(policy_artifact, dict):
        if policy_artifact.get("parse_ok") is False:
            return True
        answer = str(policy_artifact.get("candidate_answer") or "").strip()
        if answer and agent._needs_answer_repair(answer):
            return True

    return False


def after_recover(agent: Any, state: Dict[str, Any]) -> str:
    action = str(state.get("policy_action") or "").strip().lower()
    if action == "call_tools":
        pending_requests = state.get("pending_tool_requests", [])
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


def repair_node(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
    repair_hint = str(state.get("repair_hint") or state.get("policy_decision_summary") or "").strip()
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="repair",
    )
    solve_state["used_reasoning_rounds"] = int(solve_state.get("used_reasoning_rounds", 0)) + 1
    solve_state = agent._refresh_remaining_budget(solve_state)
    solve_state, observation = agent._commit_observation(
        solve_state,
        request_id=f"repair_{state.get('round_id', 0)}",
        source={"type": "controller", "name": "repair"},
        status="success",
        result={"repair_hint": repair_hint},
        result_type="repair_plan",
        verified=False,
        phase="repair",
    )
    return {
        "solve_state": solve_state,
        "repair_hint": repair_hint,
        "latest_observations": [observation],
        "trace": [
            {
                "step": "repair",
                "content": {
                    "repair_hint": repair_hint,
                    "policy_action": state.get("policy_action", ""),
                },
            }
        ],
    }


def reroute_node(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
    route = agent._route_from_graph_state(state)
    repair_hint = str(state.get("repair_hint", ""))
    adjusted_route = agent._adjust_route(route, repair_hint)
    payload = agent._route_to_dict(adjusted_route)
    parsed = agent._parsed_problem_from_graph_state(state)
    active_tools = agent._active_tool_names_for_policy(adjusted_route, parsed)
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="route",
        capabilities=adjusted_route.capabilities,
        active_capabilities=adjusted_route.capabilities,
        loaded_tools=active_tools,
        active_tools=active_tools,
        required_evidence=adjusted_route.required_evidence,
        remaining_budget=dict(adjusted_route.budgets),
    )
    solve_state["used_reroutes"] = int(solve_state.get("used_reroutes", 0)) + 1
    solve_state = agent._refresh_remaining_budget(solve_state)
    solve_state, observation = agent._commit_observation(
        solve_state,
        request_id=f"reroute_{state.get('round_id', 0)}",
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
        "route": payload,
        "routes": [payload],
        "active_tools": active_tools,
        "capabilities": adjusted_route.capabilities,
        "required_evidence": adjusted_route.required_evidence,
        "loaded_tools": active_tools,
        "budgets": dict(adjusted_route.budgets),
        "latest_observations": [observation],
        "round_id": int(state.get("round_id", 0)) + 1,
        "trace": [
            {
                "step": "reroute",
                "content": {
                    "round": int(state.get("round_id", 0)) + 1,
                    "repair_hint": repair_hint,
                    "route": payload,
                },
            }
        ],
    }
