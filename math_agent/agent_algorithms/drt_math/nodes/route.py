# DRT-Math 路由节点：根据题意选择能力、工具、证据要求和候选解法资源。
from __future__ import annotations

from dataclasses import asdict
from typing import Any, Dict


def build_route_node(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
    parsed = agent._parsed_problem_from_graph_state(state)
    route = agent._route_problem(state["raw_problem"], parsed)
    payload = agent._route_to_dict(route)
    active_tools = agent._active_tool_names_for_policy(route, parsed)
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="route",
        capabilities=route.capabilities,
        active_capabilities=route.capabilities,
        loaded_tools=active_tools,
        active_tools=active_tools,
        required_evidence=route.required_evidence,
        remaining_budget=dict(route.budgets),
    )
    solve_state, observation = agent._commit_observation(
        solve_state,
        request_id=f"route_{state.get('idx', 0)}",
        source={"type": "router", "name": "route_problem"},
        status="success",
        result={
            "subject": route.subject,
            "subfield": route.subfield,
            "difficulty": route.difficulty,
            "active_tools": active_tools,
            "required_evidence": route.required_evidence,
            "budgets": dict(route.budgets),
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
        "capabilities": route.capabilities,
        "required_evidence": route.required_evidence,
        "loaded_tools": active_tools,
        "budgets": dict(route.budgets),
        "latest_observations": [observation],
        "trace": [
            {
                "step": "meta_route",
                "content": {
                    "subject": route.subject,
                    "subfield": route.subfield,
                    "difficulty": route.difficulty,
                    "rule_priority": route.rule_priority,
                    "candidate_count": route.candidate_count,
                    "verifier_enabled": route.verifier_enabled,
                    "verifier_profile": route.verifier_profile,
                    "answer_format": route.answer_format,
                    "subroutes": [asdict(subroute) for subroute in route.subroutes],
                    "need_tools": route.need_tools,
                    "fallback": route.fallback,
                },
            },
            {"step": "route_agent", "content": payload},
        ],
    }


def after_rule(state: Dict[str, Any]) -> str:
    return "policy_generate"
