# OpenAI-Math 路由节点：完成领域分类、资源选择、工具暴露和预算规划。
from __future__ import annotations

from dataclasses import asdict, replace
from typing import Any, Dict, Iterable

from math_agent.knowledge.taxonomy import subjects as taxonomy
from math_agent.schemas import MethodRoute, ParsedProblem, RouteDecision

from ..state import NodeResult, merge_solve_state, parsed_problem_from_graph_state


def build_route_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Build and commit the complete route resource for one problem."""

    parsed = parsed_problem_from_graph_state(state)
    route = build_route(agent, state["raw_problem"], parsed)
    payload = route_to_dict(route)
    active_tools = select_active_tools(agent, route, parsed)
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="route",
        route=payload,
        routes=[payload],
        capabilities=route.capabilities,
        active_capabilities=route.capabilities,
        loaded_tools=active_tools,
        active_tools=active_tools,
        required_evidence=route.required_evidence,
        max_tool_calls=int(route.budgets.get("tool_calls", 0)),
        max_reasoning_rounds=int(route.budgets.get("reasoning_rounds", 0)),
        max_reroutes=int(route.budgets.get("reroutes", 0)),
        remaining_budget=dict(route.budgets),
        budgets=dict(route.budgets),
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


def build_route(agent: Any, problem: str, parsed: ParsedProblem | None = None) -> RouteDecision:
    subject = taxonomy.classify_subject(problem)
    if parsed and parsed.problem_type:
        normalized = [taxonomy.normalize_problem_type(item) for item in parsed.problem_type]
        subject = next((item for item in normalized if item != "general"), subject)
    subfield = taxonomy.classify_subfield(problem, subject)
    difficulty = _estimate_difficulty(problem, subject)
    if parsed and parsed.difficulty in {"easy", "medium", "hard"}:
        difficulty = parsed.difficulty

    candidate_count = _candidate_count(agent, subject, difficulty)
    subroutes = _build_subroutes(subject, subfield, parsed)
    rule_priority = taxonomy.rule_priority_for_subfield(subfield) or taxonomy.rule_priority_for_subject(subject)
    base_tools = taxonomy.tools_for_subfield(subfield) or taxonomy.tools_for_subject(subject)
    need_tools = _unique([*base_tools, *_rule_tool_names(rule_priority)])
    fallback = taxonomy.fallback_methods_for_subfield(subfield) or taxonomy.fallback_methods(subject)
    subfield_spec = taxonomy.get_subfield_spec(subfield)
    verifier_profile = subfield_spec.verifier_profile if subfield_spec else "llm_judge"
    if parsed and parsed.answer_format == "proof":
        answer_format = "proof"
    elif parsed and parsed.is_multi_part:
        answer_format = "multi_part"
    else:
        answer_format = subfield_spec.answer_format if subfield_spec else "auto"
    part_count = parsed.part_count if parsed else 1
    part_formats = [part.answer_type for part in parsed.parts] if parsed and parsed.parts else []
    method_candidates = [subroute.method for subroute in subroutes]
    budgets = _budgets(agent, difficulty)

    route = RouteDecision(
        subject=subject,
        subfield=subfield,
        difficulty=difficulty,
        rule_priority=rule_priority,
        candidate_count=candidate_count,
        verifier_enabled=bool(agent.config.enable_verifier),
        verifier_profile=verifier_profile,
        answer_format=answer_format,
        part_count=part_count,
        is_multi_part=bool(parsed.is_multi_part) if parsed else False,
        part_formats=part_formats,
        subroutes=subroutes,
        need_tools=need_tools,
        fallback=fallback,
        subject_candidates=_subject_candidates(subject, parsed),
        method_candidates=method_candidates,
        skills=_skills(subject, subfield, method_candidates),
        knowledge_cards=_knowledge_cards(subfield, method_candidates),
        verifiers=_verifiers(verifier_profile, answer_format, need_tools),
        budgets=budgets,
        capabilities=[],
        required_evidence=[],
    )
    route.capabilities = _capabilities(route, parsed)
    route.required_evidence = _required_evidence(route)
    return route


def select_active_tools(agent: Any, route: RouteDecision, parsed: ParsedProblem | None = None) -> list[str]:
    """Expose only the tools relevant to this route through the dispatcher catalog."""

    hints: list[str] = []
    hints.extend(route.need_tools)
    hints.extend(route.rule_priority)
    hints.extend(item.method for item in route.subroutes)
    hints.extend(route.method_candidates)
    hints.extend(route.skills)
    hints.extend(route.capabilities)
    hints.extend(route.required_evidence)
    if parsed:
        hints.extend(parsed.possible_methods)
        hints.extend(parsed.problem_type)
    return agent.tool_dispatcher.active_tool_names(hints, limit=8)


def adjust_route(route: RouteDecision, repair_hint: str) -> RouteDecision:
    """Apply one deterministic reroute without mutating the prior route object."""

    used = {item.method for item in route.subroutes}
    fallback_routes = [
        MethodRoute(method=method, priority=round(max(0.35, 0.82 - index * 0.12), 2))
        for index, method in enumerate(route.fallback)
        if method not in used
    ]
    subroutes = (fallback_routes + route.subroutes)[:4]
    return replace(
        route,
        subroutes=subroutes,
        fallback=route.fallback + ([repair_hint] if repair_hint else []),
        method_candidates=[item.method for item in subroutes],
    )


def route_to_dict(route: RouteDecision) -> Dict[str, Any]:
    return {
        "subject": route.subject,
        "subfield": route.subfield,
        "difficulty": route.difficulty,
        "rule_priority": route.rule_priority,
        "candidate_count": route.candidate_count,
        "verifier_enabled": route.verifier_enabled,
        "verifier_profile": route.verifier_profile,
        "answer_format": route.answer_format,
        "part_count": route.part_count,
        "is_multi_part": route.is_multi_part,
        "part_formats": route.part_formats,
        "subroutes": [asdict(subroute) for subroute in route.subroutes],
        "need_tools": route.need_tools,
        "fallback": route.fallback,
        "subject_candidates": route.subject_candidates,
        "method_candidates": route.method_candidates,
        "skills": route.skills,
        "knowledge_cards": route.knowledge_cards,
        "verifiers": route.verifiers,
        "budgets": route.budgets,
        "capabilities": route.capabilities,
        "required_evidence": route.required_evidence,
    }


def _estimate_difficulty(problem: str, subject: str) -> str:
    if len(problem) > 600:
        return "hard"
    return "medium" if taxonomy.is_medium_by_default(subject) else "easy"


def _candidate_count(agent: Any, subject: str, difficulty: str) -> int:
    maximum = max(1, int(agent.config.policy_sample_times))
    if subject in {"complex_analysis", "abstract_algebra"} or difficulty == "hard":
        return maximum
    return min(2, maximum) if difficulty == "medium" else 1


def _build_subroutes(subject: str, subfield: str, parsed: ParsedProblem | None) -> list[MethodRoute]:
    methods = parsed.possible_methods if parsed and parsed.possible_methods else taxonomy.methods_for_subfield(subfield)
    methods = methods or taxonomy.methods_for_subject(subject)
    return [
        MethodRoute(method=method, priority=round(max(0.35, 0.9 - rank * 0.15), 2))
        for rank, method in enumerate(methods[:4])
    ]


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


def _capabilities(route: RouteDecision, parsed: ParsedProblem | None) -> list[str]:
    values = [route.subject]
    if route.subfield and route.subfield != "general":
        values.append(f"{route.subject}.{route.subfield}")
    if parsed and parsed.is_multi_part:
        values.append("problem.multi_part")
    if route.need_tools:
        values.append("tools.reasoning")
    if any(tool in route.need_tools for tool in {"critical_points", "hessian_matrix", "hessian_determinant"}):
        values.append("calculus.multivariable")
    if any("integral" in tool for tool in route.need_tools):
        values.append("calculus.integration")
    if any("limit" in tool for tool in route.need_tools):
        values.append("calculus.limit")
    if any("matrix" in tool or "eigen" in tool or "determinant" in tool for tool in route.need_tools):
        values.append("linear_algebra.symbolic")
    return _unique(values)


def _required_evidence(route: RouteDecision) -> list[str]:
    required = ["critical_points", "hessian_matrix"] if route.subfield == "derivatives_extrema" else []
    supported = {
        "limit_expr",
        "indefinite_integral",
        "definite_integral",
        "derivative",
        "partial_derivative",
        "solve_equation",
        "matrix_determinant",
        "eigenvalues",
        "series_sum",
        "taylor_expand",
    }
    required.extend(name for name in route.need_tools if name in supported)
    return _unique(required)


def _subject_candidates(subject: str, parsed: ParsedProblem | None) -> list[Dict[str, Any]]:
    candidates = [{"name": subject, "confidence": 0.82}]
    if parsed:
        for item in parsed.problem_type:
            normalized = taxonomy.normalize_problem_type(item)
            if normalized != "general" and all(row["name"] != normalized for row in candidates):
                candidates.append({"name": normalized, "confidence": 0.45})
    return candidates[:3]


def _skills(subject: str, subfield: str, methods: list[str]) -> list[str]:
    values = [f"{subject}_reasoning"]
    if subfield != "general":
        values.append(f"{subfield}_skill")
    values.extend(f"{method}_skill" for method in methods[:3] if method)
    return _unique(values)


def _knowledge_cards(subfield: str, methods: list[str]) -> list[str]:
    values: list[str] = []
    if subfield != "general":
        values.extend([f"{subfield}:definitions_and_conditions", f"{subfield}:common_pitfalls"])
    values.extend(f"{method}:applicability" for method in methods[:3] if method)
    return _unique(values)


def _budgets(agent: Any, difficulty: str) -> Dict[str, int]:
    if not agent.config.enable_dynamic_tools and not agent.config.enable_verifier:
        return {"tool_calls": 0, "reasoning_rounds": 0, "reroutes": 0}
    reasoning_rounds = max(1, int(agent.config.max_rounds))
    if difficulty == "hard":
        return {"tool_calls": 8, "reasoning_rounds": reasoning_rounds, "reroutes": 1}
    if difficulty == "medium":
        return {"tool_calls": 5, "reasoning_rounds": reasoning_rounds, "reroutes": 1}
    return {"tool_calls": 3, "reasoning_rounds": reasoning_rounds, "reroutes": 1}


def _verifiers(profile: str, answer_format: str, tools: list[str]) -> list[str]:
    values = ["structure_check", profile]
    if any("sympy" in tool or "rule_" in tool for tool in tools):
        values.append("symbolic_or_rule_feedback_check")
    if answer_format in {"number_or_expression", "integer", "number_or_fraction"}:
        values.append("numeric_sampling")
    return _unique(values)


def _unique(values: Iterable[str]) -> list[str]:
    return list(dict.fromkeys(str(value).strip() for value in values if str(value).strip()))
