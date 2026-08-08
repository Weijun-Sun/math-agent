# OpenAI-Math 路由节点：完成领域分类、资源选择、工具暴露和预算规划。
from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict, Iterable

from math_agent.knowledge.taxonomy import route_subject_for_category
from math_agent.knowledge.taxonomy import subjects as taxonomy
from math_agent.schemas import ParsedProblem, RouteDecision

from ..state import (
    NodeResult,
    append_route_history,
    merge_solve_state,
    parsed_problem_from_graph_state,
)


def build_route_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Build and commit the complete route resource for one problem."""

    parsed = parsed_problem_from_graph_state(state)
    route = build_route(agent, state["problem"], parsed)
    payload = route_to_dict(route)
    active_tools = route.tools
    reroute_budget = 1 if agent.config.enable_dynamic_tools or agent.config.enable_verifier else 0
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="route",
        problem=state.get("problem", ""),
        route=payload,
        loaded_tools=active_tools,
        active_tools=active_tools,
        max_reroutes=reroute_budget,
        remaining_budget={"reroutes": reroute_budget},
        budgets={"reroutes": reroute_budget},
    )
    solve_state = append_route_history(
        solve_state,
        payload,
        event="initial_route",
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "route",
                "event_type": "route_selected",
                "content": payload,
            }
        ],
    }


def build_route(agent: Any, problem: str, parsed: ParsedProblem | None = None) -> RouteDecision:
    routing_text = _routing_text(problem, parsed)
    subject = taxonomy.classify_subject(routing_text)
    if parsed and parsed.problem_type:
        category_subject = route_subject_for_category(parsed.problem_type)
        if category_subject != "general":
            subject = category_subject
    subfield = _subfield_from_candidates(parsed, subject)
    if subfield == "general":
        subfield = taxonomy.classify_subfield(routing_text, subject)
    methods = (taxonomy.methods_for_subfield(subfield) or taxonomy.methods_for_subject(subject))[:4]
    rules = taxonomy.rule_priority_for_subfield(subfield) or taxonomy.rule_priority_for_subject(subject)
    base_tools = taxonomy.tools_for_subfield(subfield) or taxonomy.tools_for_subject(subject)
    tool_hints = _unique([*base_tools, *_rule_tool_names(rules)])
    fallback_methods = taxonomy.fallback_methods_for_subfield(subfield) or taxonomy.fallback_methods(subject)
    route = RouteDecision(
        subject=subject,
        subfield=subfield,
        methods=methods,
        fallback_methods=fallback_methods,
        rules=rules,
        tools=tool_hints,
    )
    route.tools = select_active_tools(agent, route, parsed)
    return route


def select_active_tools(agent: Any, route: RouteDecision, parsed: ParsedProblem | None = None) -> list[str]:
    """Expose only the tools relevant to this route through the dispatcher catalog."""

    hints: list[str] = [route.subject, route.subfield]
    hints.extend(route.tools)
    hints.extend(route.rules)
    hints.extend(route.methods)
    if parsed:
        hints.extend([
            parsed.target,
            *parsed.subfield_candidates,
            *parsed.conditions,
            parsed.problem_type,
            parsed.domain,
            parsed.answer_type,
        ])
    selected = agent.tool_dispatcher.active_tool_names(hints, limit=7)
    # Historical competition logs show that generic ``rule_*`` wrappers fail
    # more often than concrete deterministic functions.  Keep wrappers as a
    # fallback capability, but present direct tools first so Intern-S selects
    # the schema with the least indirection.
    selected = [
        *[name for name in selected if not str(name).startswith("rule_")],
        *[name for name in selected if str(name).startswith("rule_")],
    ]
    if agent.tool_dispatcher.has_available_tool("solve_local_goal"):
        selected.append("solve_local_goal")
    return list(dict.fromkeys(selected))[:8]


def _routing_text(problem: str, parsed: ParsedProblem | None) -> str:
    if parsed is None:
        return problem
    values = [
        problem,
        parsed.problem_type,
        *parsed.subfield_candidates,
        parsed.target,
        parsed.domain,
        parsed.answer_type,
        *parsed.variables,
        *parsed.conditions,
    ]
    return "\n".join(str(value).strip() for value in values if str(value).strip())


def _subfield_from_candidates(parsed: ParsedProblem | None, subject: str) -> str:
    if parsed is None:
        return "general"
    for candidate in parsed.subfield_candidates:
        normalized = taxonomy.normalize_subfield(candidate, subject)
        if normalized != "general":
            return normalized
    return "general"


def adjust_route(route: RouteDecision, repair_hint: str) -> RouteDecision:
    """Apply one deterministic reroute without mutating the prior route object."""

    used = set(route.methods)
    fallback_methods = [method for method in route.fallback_methods if method not in used]
    methods = _unique([*fallback_methods, *route.methods])[:4]
    return replace(
        route,
        methods=methods,
        fallback_methods=_unique([*route.fallback_methods, repair_hint]),
        tools=[],
    )


def route_to_dict(route: RouteDecision) -> Dict[str, Any]:
    return {
        "subject": route.subject,
        "subfield": route.subfield,
        "methods": route.methods,
        "fallback_methods": route.fallback_methods,
        "rules": route.rules,
        "tools": route.tools,
    }


def _rule_tool_names(rule_priority: Iterable[str]) -> list[str]:
    names = {
        "simple_residue": "rule_simple_residue",
        "elementary_calculus": "rule_elementary_calculus",
        "linear_algebra_symbolic": "rule_linear_algebra_symbolic",
        "number_theory_arithmetic": "rule_number_theory_arithmetic",
        "combinatorics_counting": "rule_combinatorics_counting",
        "finite_field_generator_count": "rule_finite_field_generator_count",
        "cyclic_group_generator_count": "rule_cyclic_group_generator_count",
        "zn_unit_count": "rule_zn_unit_count",
    }
    return [names[name] for name in rule_priority if name in names]


def _unique(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(str(value).strip() for value in values if str(value).strip()))
