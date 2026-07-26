# DRT-Math 推理节点：调用策略推理能力，生成动作请求、计划和候选答案。
from __future__ import annotations

from typing import Any, Dict


def generate_policy_node(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
    parsed = agent._parsed_problem_from_graph_state(state)
    route = agent._route_from_graph_state(state)
    rule_context = agent._rule_context_from_graph_state(state)
    round_id = int(state.get("round_id", 0))
    active_tools = list(state.get("active_tools", [])) or agent._active_tool_names_for_policy(route, parsed)
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="reasoning",
        loaded_tools=active_tools,
        capabilities=route.capabilities,
        required_evidence=route.required_evidence,
        remaining_budget=dict(route.budgets),
    )
    solve_state["used_reasoning_rounds"] = int(solve_state.get("used_reasoning_rounds", 0)) + 1
    solve_state = agent._refresh_remaining_budget(solve_state)
    candidates, generation_trace = agent._generate_candidates(
        state["raw_problem"],
        state.get("idx", 0),
        route,
        rule_context,
        parsed,
        round_id,
    )
    solve_state, observation = agent._commit_observation(
        solve_state,
        request_id=f"policy_{round_id}",
        source={"type": "policy", "name": "policy_generate"},
        status="success",
        result={
            "round": round_id,
            "candidate_count": len(candidates),
            "active_tools": active_tools,
            "required_evidence": route.required_evidence,
        },
        result_type="policy_candidates",
        verified=False,
        phase="reasoning",
    )
    return {
        "policy_artifact": {
            "round": round_id,
            "candidate_count": len(candidates),
            "route_subject": route.subject,
            "route_subfield": route.subfield,
            "part_count": route.part_count,
            "is_multi_part": route.is_multi_part,
            "active_tools": active_tools,
            "budgets": dict(route.budgets),
            "reasoning_preview": agent._preview(candidates[0]["raw_response"], limit=400) if candidates else "",
        },
        "solve_state": solve_state,
        "active_tools": active_tools,
        "budgets": dict(route.budgets),
        "latest_observations": [observation],
        "policy_candidates": candidates,
        "attempts": candidates,
        "compiled_candidates": candidates,
        "trace": generation_trace,
    }
