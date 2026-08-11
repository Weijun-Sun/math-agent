# OpenAI-Math 路由节点：完成领域分类、资源选择、工具暴露和预算规划。
from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict, Iterable

from math_agent.knowledge.taxonomy import route_subject_for_category
<<<<<<< HEAD
from math_agent.skills import apply_skill_route, route_skill
=======
from math_agent.knowledge.taxonomy import subjects as taxonomy
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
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
<<<<<<< HEAD
    routing_enabled = bool(getattr(agent.config, "enable_skill_routing", True))
    route = build_route(agent, state["problem"], parsed) if routing_enabled else build_fixed_initial_route(agent)
=======
    route = build_route(agent, state["problem"], parsed)
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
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
<<<<<<< HEAD
                "event_type": "route_selected" if routing_enabled else "route_disabled",
                "content": {
                    **payload,
                    "routing_enabled": routing_enabled,
                },
=======
                "event_type": "route_selected",
                "content": payload,
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
            }
        ],
    }


<<<<<<< HEAD
def build_fixed_initial_route(agent: Any) -> RouteDecision:
    """Return the small fixed capability set used before routing is enabled."""

    route = RouteDecision(
        subject="general",
        subfield="general",
        methods=[],
        fallback_methods=[],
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
    return route


def build_route(agent: Any, problem: str, parsed: ParsedProblem | None = None) -> RouteDecision:
    category = str(getattr(parsed, "problem_type", "") or "")
    subject = route_subject_for_category(category)
    subfield_hint = next(
        (str(item).strip() for item in getattr(parsed, "subfield_candidates", []) if str(item).strip()),
        "",
    )
    decision = route_skill(
        problem,
        parsed,
        subject_hint=subject,
        subfield_hint=subfield_hint,
        category_hint=category,
        router_llm=getattr(agent, "openai_skill_router_llm", None),
        use_llm=bool(getattr(agent.config, "skill_router_use_llm", True)),
        top_k=int(getattr(agent.config, "skill_router_retrieval_top_k", 10)),
        retrieval_top_k=int(getattr(agent.config, "skill_router_retrieval_top_k", 10)),
        selection_top_k=int(getattr(agent.config, "skill_router_selection_top_k", 1)),
        max_tokens=int(getattr(agent.config, "skill_router_max_tokens", 512)),
        temperature=float(getattr(agent.config, "skill_router_temperature", 0.0)),
    )
    base_route = RouteDecision(
        subject="general",
        subfield="general",
        methods=[decision.derived_skill] if decision.derived_skill else [],
        fallback_methods=[],
        tools=[],
        task_type=_task_type_from_answer(parsed),
        verifier_profile="llm_judge",
=======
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
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    )
    route = apply_skill_route(base_route, decision)
    route.tools = select_active_tools(agent, route, parsed)
    return route


def select_active_tools(agent: Any, route: RouteDecision, parsed: ParsedProblem | None = None) -> list[str]:
    """Expose only the tools relevant to this route through the dispatcher catalog."""

<<<<<<< HEAD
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

    hints: list[str] = [route.subject, route.subfield, route.skill_name, route.skill_topic]
=======
    hints: list[str] = [route.subject, route.subfield]
    hints.extend(route.tools)
    hints.extend(route.rules)
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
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
        "tools": route.tools,
<<<<<<< HEAD
        "task_type": route.task_type,
        "skill_name": route.skill_name,
        "reference_files": route.reference_files,
        "verifier_profile": route.verifier_profile,
        "skill_confidence": route.skill_confidence,
        "secondary_domains": route.secondary_domains,
        "skill_review_required": route.skill_review_required,
        "skill_candidates": route.skill_candidates,
        "skill_routing_method": route.skill_routing_method,
        "skill_routing_reason": route.skill_routing_reason,
        "skill_topic": route.skill_topic,
        "skill_topic_candidates": route.skill_topic_candidates,
        "skill_retrieval_candidates": route.skill_retrieval_candidates,
        "skill_routing_trace": route.skill_routing_trace,
        "derived_skill": route.derived_skill,
        "derived_skill_candidates": route.derived_skill_candidates,
        "derived_routing_method": route.derived_routing_method,
        "derived_routing_reason": route.derived_routing_reason,
=======
>>>>>>> 39f722a (sync: latest skill pack codebase and evaluation testsets)
    }


def _unique(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(str(value).strip() for value in values if str(value).strip()))
