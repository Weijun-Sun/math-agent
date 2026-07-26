# DRT-Math 恢复节点：处理协议修复、重路由和验证失败后的控制分支。
from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict


def action_router_node(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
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
        "repair_hint": repair_hint,
        "active_tools": active_tools,
        "budgets": budgets,
        "verification_report": state.get("verification_report", {}),
    }
    if action == "call_tools" and round_id + 1 < max(1, agent.config.max_rounds):
        payload["round_id"] = round_id + 1
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="action_router",
        loaded_tools=active_tools,
        active_tools=active_tools,
        remaining_budget=budgets,
    )
    return {
        "solve_state": solve_state,
        **payload,
        "latest_observations": [
            {
                "step": "action_router",
                "content": {
                    "action": payload["action"],
                    "current_step": payload["current_step"],
                    "repair_hint": repair_hint,
                },
            }
        ],
        "trace": [
            {
                "step": "action_router",
                "content": payload,
            }
        ],
    }


def after_action(state: Dict[str, Any]) -> str:
    action = str(state.get("policy_action") or "").strip().lower()
    if action == "call_tools":
        return "policy_generate"
    if action == "request_reroute":
        return "route_adjust"
    if action in {"submit_answer", "stop"}:
        return "finalize"
    return "finalize"


def protocol_repair_node(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
    repair_hint = str(state.get("repair_hint") or state.get("policy_decision_summary") or "").strip()
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="protocol_repair",
    )
    solve_state["used_reasoning_rounds"] = int(solve_state.get("used_reasoning_rounds", 0)) + 1
    solve_state = agent._refresh_remaining_budget(solve_state)
    solve_state, observation = agent._commit_observation(
        solve_state,
        request_id=f"repair_{state.get('round_id', 0)}",
        source={"type": "controller", "name": "protocol_repair"},
        status="success",
        result={"repair_hint": repair_hint},
        result_type="repair_plan",
        verified=False,
        phase="protocol_repair",
    )
    return {
        "solve_state": solve_state,
        "repair_hint": repair_hint,
        "latest_observations": [observation],
        "trace": [
            {
                "step": "protocol_repair",
                "content": {
                    "repair_hint": repair_hint,
                    "policy_action": state.get("policy_action", ""),
                },
            }
        ],
    }


def route_adjust_node(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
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
        source={"type": "controller", "name": "route_adjust"},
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
                "step": "route_adjust",
                "content": {
                    "round": int(state.get("round_id", 0)) + 1,
                    "repair_hint": repair_hint,
                    "route": payload,
                },
            }
        ],
    }
