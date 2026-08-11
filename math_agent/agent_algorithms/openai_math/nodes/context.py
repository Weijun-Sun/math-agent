# OpenAI-Math 上下文节点：按当前路线检索规则并生成推理约束。
from __future__ import annotations

from typing import Any, Dict

from math_agent.skills import (
    discover_skill_children,
    load_derived_skill_context,
    load_skill_context,
    resolve_skill_layers,
)
from math_agent.schemas import RouteDecision, SkillContext

from ..state import NodeResult, merge_solve_state, parsed_problem_from_graph_state, route_from_graph_state


def build_skill_context_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """Load only the Skill guidance selected by the semantic router."""

    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    safety_constraints = [
        "do not divide by an expression unless nonzero is proven",
        "do not square both sides unless signs are known or cases are split",
        "do not apply a theorem before checking its domain and hypotheses",
    ]
    if parsed.domain == "integer":
        safety_constraints.append(
            "do not use real-continuity arguments for integer-only variables without justification"
        )
    skill_context = SkillContext(
        safety_constraints=safety_constraints,
        reference_files=list(route.reference_files),
        reference_text=_load_skill_context(route, state),
    )
    payload = {
        "safety_constraints": skill_context.safety_constraints,
        "reference_files": skill_context.reference_files,
        "reference_text": skill_context.reference_text,
    }
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="context",
        skill_context=payload,
    )
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "context",
                "event_type": "context_assembled",
                "content": {
                    "safety_constraint_count": len(skill_context.safety_constraints),
                    "reference_files": skill_context.reference_files,
                },
            }
        ],
    }


def _load_skill_context(route: RouteDecision, state: Dict[str, Any] | None = None) -> str:
    """Load the parent Skill and only the layers justified by current state."""

    if not route.skill_name:
        return ""
    try:
        context = load_skill_context(
            route.skill_name,
            references=route.reference_files,
            layers=resolve_skill_layers(
                route.skill_name,
                task_type=str(getattr(route, "task_type", "") or ""),
                has_failures=_has_skill_failures(state),
            ),
            max_chars=7000,
            layer_max_chars=1400,
        )
        sections = [str(context.get("body") or "")]
        for layer in context.get("layers") or []:
            if isinstance(layer, dict) and layer.get("body"):
                sections.append(f"## Skill layer: {layer.get('name')}\n{layer['body']}")
        for name, content in (context.get("references") or {}).items():
            sections.append(f"## Reference: {name}\n{content}")
        derived_name = str(getattr(route, "derived_skill", "") or "").strip().lower()
        if derived_name:
            derived = load_derived_skill_context(derived_name, max_chars=5000)
            sections.append(
                "## Selected cross-problem method Skill\n"
                f"name: {derived.get('name', derived_name)}\n"
                f"description: {derived.get('description', '')}\n"
                f"when_to_use: {derived.get('when_to_use', '')}\n"
                f"when_not_to_use: {derived.get('when_not_to_use', '')}\n"
                f"{derived.get('body', '')}"
            )
        topic_name = str(getattr(route, "skill_topic", "") or "").strip().lower()
        if topic_name:
            topic = next(
                (item for item in discover_skill_children(route.skill_name) if item.name == topic_name),
                None,
            )
            if topic is not None:
                topic_meta = topic.metadata or {}
                sections.append(
                    "## Selected Skill topic\n"
                    f"topic: {topic.name}\n"
                    f"when_to_use: {topic.when_to_use}\n"
                    f"when_not_to_use: {topic.when_not_to_use}\n"
                    f"signals: {topic_meta.get('signals', '')}\n"
                    f"methods: {topic_meta.get('primary_methods', '')}"
                )
        return "\n\n".join(part for part in sections if part)
    except (KeyError, FileNotFoundError, ValueError):
        return ""


def _has_skill_failures(state: Dict[str, Any] | None) -> bool:
    """Expose diagnostic Skill memory only after a real failed attempt exists."""

    if not isinstance(state, dict):
        return False
    solve_state = state.get("solve_state") or {}
    if not isinstance(solve_state, dict):
        return False
    for key in ("failures", "failed_methods", "failed_strategy_ledger", "error_log"):
        value = solve_state.get(key)
        if isinstance(value, (list, tuple, dict)) and value:
            return True
    return str(solve_state.get("current_phase") or "").lower() in {"blocked", "recovery", "replan"}
