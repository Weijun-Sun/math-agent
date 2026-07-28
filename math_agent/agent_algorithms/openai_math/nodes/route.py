# OpenAI-Math 路由节点：根据题意选择能力、工具、证据要求和候选解法资源。
from __future__ import annotations

from typing import Any, Dict

from ..state import NodeResult


def build_route_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    parsed = agent._parsed_problem_from_graph_state(state)
    route = agent._route_problem(state["raw_problem"], parsed)
    payload = agent._route_to_dict(route)
    active_tools = agent._active_tool_names_for_policy(route, parsed)
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="route",
        route=payload,
        capabilities=route.capabilities,
        active_capabilities=route.capabilities,
        loaded_tools=active_tools,
        active_tools=active_tools,
        required_evidence=route.required_evidence,
        remaining_budget=dict(route.budgets),
        budgets=dict(route.budgets),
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
        "trace": [
            {
                "step": "route",
                "event_type": "route_selected",
                "content": {
                    "subject": route.subject,
                    "subfield": route.subfield,
                    "difficulty": route.difficulty,
                    "answer_format": route.answer_format,
                    "part_count": route.part_count,
                    "active_tools": active_tools,
                    "required_evidence": route.required_evidence,
                    "verifier_profile": route.verifier_profile,
                    "budgets": dict(route.budgets),
                },
            }
        ],
    }


