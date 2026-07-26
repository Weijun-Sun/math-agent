# DRT-Math 规则节点：尝试确定性规则能力，并把结果纳入后续推理流程。
from __future__ import annotations

from typing import Any, Dict


def apply_rule_solve_node(agent: Any, state: Dict[str, Any]) -> Dict[str, Any]:
    route = agent._route_from_graph_state(state)
    if not agent.config.enable_rules:
        return {
            "solve_state": agent._merge_solve_state(
                state.get("solve_state", {}),
                current_phase="rule_solve",
            ),
            "trace": [
                {
                    "step": "rule_solver_skip",
                    "content": {"reason": "rules_disabled", "route_subfield": route.subfield},
                }
            ],
        }

    return {
        "solve_state": agent._merge_solve_state(
            state.get("solve_state", {}),
            current_phase="rule_solve",
        ),
        "trace": [
            {
                "step": "rule_solver_skip",
                "content": {
                    "reason": "direct_rule_bypass_disabled",
                    "route_subfield": route.subfield,
                    "rule_priority": route.rule_priority,
                    "message": "Deterministic rules are exposed as math tools for the policy agent instead of finalizing here.",
                },
            }
        ],
    }


def after(state: Dict[str, Any]) -> str:
    return "policy_generate"
