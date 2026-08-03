# OpenAI-Math 上下文节点：按当前路线检索规则并生成推理约束。
from __future__ import annotations

from typing import Any, Dict

import math_agent.rule_tools as rule_solvers
from math_agent.knowledge.skills.discrete_math import load_references
from math_agent.schemas import ParsedProblem, RouteDecision, RuleContext

from ..state import NodeResult, merge_solve_state, parsed_problem_from_graph_state, route_from_graph_state


def build_rule_context_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Assemble only the mathematical rules needed by the current route."""

    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    rule_context = _retrieve_rules(parsed, route) if agent.config.enable_rules else RuleContext()
    if route.reference_files and not rule_context.reference_text:
        rule_context.reference_files = list(route.reference_files)
        rule_context.reference_text = load_references(route.reference_files, max_chars=7000)
    payload = {
        "applicable_rules": rule_context.applicable_rules,
        "forbidden_steps": rule_context.forbidden_steps,
        "reference_files": rule_context.reference_files,
        "reference_text": rule_context.reference_text,
    }
    solve_state = merge_solve_state(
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
                    "reference_files": rule_context.reference_files,
                },
            }
        ],
    }


def _retrieve_rules(parsed: ParsedProblem, route: RouteDecision) -> RuleContext:
    rules: list[Dict[str, str]] = []
    catalog = rule_solvers.RULE_CATALOG
    for rule_name in route.rules:
        if rule_name in catalog:
            rules.append(catalog[rule_name])
    for method in route.methods:
        method_key = method.lower()
        for rule in catalog.values():
            if method_key and method_key in rule["name"].lower() and rule not in rules:
                rules.append(rule)

    forbidden = [
        "do not divide by an expression unless nonzero is proven",
        "do not square both sides unless signs are known or cases are split",
        "do not apply a theorem before checking its domain and equality conditions",
    ]
    if parsed.domain == "integer":
        forbidden.append("do not use real-continuity arguments for integer-only variables without justification")
    reference_files = list(route.reference_files)
    reference_text = load_references(reference_files, max_chars=7000) if reference_files else ""
    return RuleContext(
        applicable_rules=rules[:6],
        forbidden_steps=forbidden,
        reference_files=reference_files,
        reference_text=reference_text,
    )
