# OpenAI-Math 上下文节点：组装规则上下文、能力资源和推理阶段可用信息。
from __future__ import annotations

from typing import Any, Dict

from ..state import NodeResult


def build_rule_context_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    parsed = agent._parsed_problem_from_graph_state(state)
    route = agent._route_from_graph_state(state)
    rule_context = agent._retrieve_rules(parsed, route)
    payload = {
        "applicable_rules": rule_context.applicable_rules,
        "forbidden_steps": rule_context.forbidden_steps,
    }
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="context",
        rule_context=payload,
        rules=payload,
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "context",
                "event_type": "context_assembled",
                "content": {
                    "applicable_rules": [
                        str(rule.get("name") or "")
                        for rule in rule_context.applicable_rules
                        if isinstance(rule, dict) and str(rule.get("name") or "").strip()
                    ],
                    "forbidden_step_count": len(rule_context.forbidden_steps),
                },
            }
        ],
    }

