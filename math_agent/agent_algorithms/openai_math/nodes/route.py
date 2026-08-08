# OpenAI-Math 路由节点：完成领域分类、资源选择、工具暴露和预算规划。
from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict, Iterable

from math_agent.knowledge.taxonomy import competition_category_for_subject, route_subject_for_category
from math_agent.knowledge.taxonomy import subjects as taxonomy
from math_agent.skills import resolve_skill
from math_agent.skills.discrete_math_runtime import (
    SKILL_NAME,
    classify as classify_discrete,
    is_discrete_subject,
)
from math_agent.schemas import ParsedProblem, RouteDecision

from ..discovery_mode import DISCOVERY_MODE, classify_discovery_problem
from ..state import (
    NodeResult,
    append_route_history,
    merge_solve_state,
    parsed_problem_from_graph_state,
)


def build_route_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Build and commit the complete route resource for one problem."""

    parsed = parsed_problem_from_graph_state(state)
    routing_enabled = bool(getattr(agent.config, "enable_routing", True))
    route = (
        build_route(agent, state["problem"], parsed)
        if routing_enabled
        else build_fixed_initial_route(agent)
    )
    discovery = classify_discovery_problem(state.get("problem", ""), parsed)
    discovery_enabled = bool(
        getattr(agent.config, "enable_discovery_mode", True)
        and discovery.enabled
    )
    if discovery_enabled:
        # The ordinary route can remain general.  Discovery is an orthogonal
        # controller mode and must also work while enable_routing=False.
        active = list(route.tools)
        for name in ("discover_exact_sequence", "verify_discovery_formula", "solve_code_agent", "solve_local_goal"):
            if agent.tool_dispatcher.has_available_tool(name) and name not in active:
                active.append(name)
        route.tools = active[:8]
    discovery_profile = {
        "max_states": discovery.state_budget,
        "max_transitions": discovery.transition_budget,
        "require_exact": discovery.exact_arithmetic_required,
        "small_parameter_limit": discovery.small_parameter_limit,
        "minimum_hypotheses": discovery.minimum_hypotheses,
    }
    payload = route_to_dict(route)
    active_tools = route.tools
    reroute_budget = 1 if agent.config.enable_dynamic_tools else 0
    existing_budget = dict(
        (state.get("solve_state", {}) or {}).get("remaining_budget", {}) or {}
    )
    existing_budget["reroutes"] = reroute_budget
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="route",
        problem=state.get("problem", ""),
        route=payload,
        loaded_tools=active_tools,
        active_tools=active_tools,
        problem_mode=DISCOVERY_MODE if discovery_enabled else "direct",
        discovery_task_kind=discovery.target_family if discovery_enabled else "",
        discovery_decision=discovery.to_dict(),
        discovery_profile=discovery_profile,
        discovery_reasons=list(discovery.reasons),
        discovery_stage="routing" if discovery_enabled else "inactive",
        planning_requested=(
            True
            if discovery_enabled
            else bool((state.get("solve_state", {}) or {}).get("planning_requested", False))
        ),
        max_reroutes=reroute_budget,
        remaining_budget=existing_budget,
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
                "event_type": "route_selected" if routing_enabled else "route_disabled",
                "content": {
                    **payload,
                    "routing_enabled": routing_enabled,
                    "problem_mode": DISCOVERY_MODE if discovery_enabled else "direct",
                    "discovery_score": discovery.score,
                    "discovery_reasons": list(discovery.reasons),
                },
            }
        ],
    }


def build_fixed_initial_route(agent: Any) -> RouteDecision:
    """Return the small fixed capability set used before routing is enabled."""

    route = RouteDecision(
        subject="general",
        subfield="general",
        methods=[],
        fallback_methods=[],
        rules=[],
        tools=[],
        task_type="general",
        skill_name="",
        reference_files=[],
        verifier_profile="llm_judge",
        skill_confidence=0.0,
        secondary_domains=[],
        skill_review_required=False,
    )
    route.tools = [
        name
        for name in ("solve_code_agent", "solve_local_goal")
        if agent.tool_dispatcher.has_available_tool(name)
    ]
    if bool(getattr(getattr(agent, "config", None), "enable_math_tools", False)):
        for name in ("graph_spanning_tree_count",):
            if agent.tool_dispatcher.has_available_tool(name):
                route.tools.append(name)
    return route


def build_route(agent: Any, problem: str, parsed: ParsedProblem | None = None) -> RouteDecision:
    routing_text = _routing_text(problem, parsed)
    subject = taxonomy.classify_subject(routing_text)
    discrete = classify_discrete(
        routing_text,
        answer_type=parsed.answer_type if parsed else "",
    )
    if parsed and parsed.problem_type:
        category_subject = route_subject_for_category(parsed.problem_type)
        if category_subject != "general":
            subject = category_subject
    if discrete.subtype != "general" and (
        subject == "general" or is_discrete_subject(subject)
    ):
        subject = (
            "number_theory"
            if discrete.subtype == "discrete_number_theory"
            else "combinatorics"
            if discrete.subtype == "combinatorial_counting"
            else "probability_statistics"
            if discrete.subtype == "discrete_probability"
            else "abstract_algebra"
            if discrete.subtype == "algebraic_structures"
            else "discrete_math"
        )
    subfield = _subfield_from_candidates(parsed, subject)
    if subfield == "general":
        subfield = discrete.subtype if discrete.subtype != "general" else taxonomy.classify_subfield(routing_text, subject)
    methods = (
        list(discrete.methods)
        if discrete.subtype == subfield
        else (taxonomy.methods_for_subfield(subfield) or taxonomy.methods_for_subject(subject))
    )[:4]
    rules = list(discrete.rule_priority) if discrete.subtype == subfield else (
        taxonomy.rule_priority_for_subfield(subfield) or taxonomy.rule_priority_for_subject(subject)
    )
    base_tools = list(discrete.tools) if discrete.subtype == subfield else (
        taxonomy.tools_for_subfield(subfield) or taxonomy.tools_for_subject(subject)
    )
    tool_hints = _unique([*base_tools, *_rule_tool_names(rules)])
    fallback_methods = list(discrete.fallback_methods) if discrete.subtype == subfield else (
        taxonomy.fallback_methods_for_subfield(subfield) or taxonomy.fallback_methods(subject)
    )
    category = competition_category_for_subject(subject)
    selected_skill = resolve_skill(category=category, subject=subject)
    route = RouteDecision(
        subject=subject,
        subfield=subfield,
        methods=methods,
        fallback_methods=fallback_methods,
        rules=rules,
        tools=tool_hints,
        task_type=discrete.task_type if discrete.subtype != "general" else _task_type_from_answer(parsed),
        skill_name=str(selected_skill.get("skill") or ""),
        reference_files=list(discrete.reference_files),
        verifier_profile=discrete.verifier_profile if discrete.subtype != "general" else "llm_judge",
        skill_confidence=discrete.confidence if discrete.subtype != "general" else 0.0,
        secondary_domains=list(discrete.secondary_domains),
        skill_review_required=bool(discrete.ambiguous),
    )
    route.tools = select_active_tools(agent, route, parsed)
    return route


def select_active_tools(agent: Any, route: RouteDecision, parsed: ParsedProblem | None = None) -> list[str]:
    """Expose only the tools relevant to this route through the dispatcher catalog."""

    if not bool(getattr(agent.config, "enable_math_tools", True)):
        return [
            name
            for name in ("solve_code_agent", "solve_local_goal")
            if agent.tool_dispatcher.has_available_tool(name)
        ]

    if bool(getattr(agent.config, "code_helper_only", False)):
        return [
            name
            for name in ("solve_code_agent", "solve_local_goal")
            if agent.tool_dispatcher.has_available_tool(name)
        ]

    if bool(getattr(agent.config, "helper_only", False)):
        return ["solve_local_goal"] if agent.tool_dispatcher.has_available_tool("solve_local_goal") else []

    if route.subject in {"discrete_math", "combinatorics", "number_theory", "abstract_algebra", "probability_statistics"}:
        # Discrete Skill specs contain concrete dispatcher names. Avoid broad
        # keyword matching so unrelated tools are not exposed accidentally.
        # Avoid broad keyword matching here: a proof about matchings should
        # not expose unrelated counting or calculus tools merely because the
        # route methods contain words such as "counting" or "path".
        selected = [
            name
            for name in _unique(route.tools)
            if agent.tool_dispatcher.has_available_tool(name)
        ]
        if agent.tool_dispatcher.has_available_tool("solve_local_goal"):
            selected.append("solve_local_goal")
        return list(dict.fromkeys(selected))[:8]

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
    # Planning is a graph node, not a normal solving capability.  The planner
    # runs between context assembly and step selection, so it must never remain
    # in the executor's native-tool whitelist.
    selected = agent.tool_dispatcher.active_tool_names(hints, limit=6)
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
        "task_type": route.task_type,
        "skill_name": route.skill_name,
        "reference_files": route.reference_files,
        "verifier_profile": route.verifier_profile,
        "skill_confidence": route.skill_confidence,
        "secondary_domains": route.secondary_domains,
        "skill_review_required": route.skill_review_required,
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


def _task_type_from_answer(parsed: ParsedProblem | None) -> str:
    if parsed is None:
        return "compute"
    answer_type = str(parsed.answer_type or "").strip().lower()
    return {
        "proof": "prove",
        "construction": "construct",
        "counterexample": "disprove",
    }.get(answer_type, "compute")
