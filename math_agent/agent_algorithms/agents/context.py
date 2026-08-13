# Intern 上下文节点：按当前路线检索规则并生成推理约束。
from __future__ import annotations

from typing import Any, Dict

from .skill_router_agent import (
    apply_skill_route,
    discover_skill_children,
    load_derived_skill_context,
    load_skill_context,
    route_skill,
    resolve_skill_layers,
)
from ..state import (
    NodeResult,
    RouteDecision,
    SkillContext,
    merge_solve_state,
    module_enabled,
    parsed_problem_from_graph_state,
)


def build_skill_context_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """根据题意路由数学 Skill，并把选中的 Skill 内容装配给规划器。"""

    parsed = parsed_problem_from_graph_state(state)
    route = RouteDecision(
        subject="general",
        subfield="general",
        task_type="prove" if str(parsed.answer_type).strip() == "证明" else "compute",
    )
    skill_name = ""
    decision = None
    if module_enabled(state, "skill_context") and bool(
        getattr(agent.config, "enable_skill_routing", True)
    ) and module_enabled(state, "skill_routing"):
        decision = route_skill(
            str(state.get("problem") or ""),
            parsed,
            category_hint=str(parsed.subject or ""),
            subfield_hint=str(
                parsed.subfield_candidates[0]
                if parsed.subfield_candidates
                else ""
            ),
            router_llm=getattr(agent, "client", None),
            use_llm=bool(getattr(agent.config, "skill_router_use_llm", True)),
            retrieval_top_k=int(
                getattr(agent.config, "skill_router_retrieval_top_k", 10)
            ),
            selection_top_k=int(
                getattr(agent.config, "skill_router_selection_top_k", 1)
            ),
            max_tokens=int(getattr(agent.config, "skill_router_max_tokens", 512)),
            temperature=float(
                getattr(agent.config, "skill_router_temperature", 0.0)
            ),
        )
        route = apply_skill_route(route, decision)
        skill_name = str(decision.skill_name or "")
        selected_skills = list(decision.selected_skills or [])
    else:
        selected_skills = []

    skill_context = SkillContext(
        reference_text=(
            _load_skill_context(route, skill_name, state, selected_skills)
            if module_enabled(state, "skill_context")
            else ""
        ),
        selected_skills=selected_skills,
    )
    payload = {
        "skill_topic": route.skill_topic,
        "skill_topic_label": str(getattr(decision, "topic_label", "") or ""),
        "derived_skill": route.derived_skill,
        "derived_skill_label": str(getattr(decision, "derived_skill_label", "") or ""),
        "reference_text": skill_context.reference_text,
        "selected_skills": list(skill_context.selected_skills),
        "selected_skill_labels": list(
            getattr(decision, "selected_skill_labels", []) or []
        ),
        "skill_name": skill_name,
        "skill_label": str(getattr(decision, "skill_label", "") or ""),
        "confidence": float(getattr(decision, "confidence", 0.0) or 0.0),
        "reason": str(getattr(decision, "reason", "") or ""),
        "candidates": list(getattr(decision, "candidates", []) or []),
    }
    loaded_skills = [
        name
        for name in (skill_name, route.skill_topic, *(skill_context.selected_skills or []))
        if str(name).strip()
    ]
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="context",
        route={
            "subject": route.subject,
            "subfield": route.subfield,
            "methods": list(skill_context.selected_skills),
            "task_type": route.task_type,
            "skill_topic": route.skill_topic,
            "derived_skill": route.derived_skill,
        },
        loaded_skills=loaded_skills,
        skill_context=payload,
    )
    # 旧检查点可能带有上一次步骤的工具选择；规划前不得继承或暴露这些工具。
    solve_state.pop("active_tools", None)
    solve_state.pop("loaded_tools", None)
    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "context",
                "event_type": "context_assembled",
                "content": {
                    "skill": payload.get("skill_label", ""),
                    "skill_topic": payload.get("skill_topic_label", ""),
                    "derived_skill": payload.get("derived_skill_label", ""),
                    "selected_skills": list(
                        payload.get("selected_skill_labels", []) or []
                    ),
                    "confidence": payload.get("confidence", 0.0),
                },
            }
        ],
    }


def _load_skill_context(
    route: RouteDecision,
    skill_name: str,
    state: Dict[str, Any] | None = None,
    selected_skills: list[str] | None = None,
) -> str:
    """加载父级 Skill，并且只加载当前状态确有需要的层级。"""

    if not skill_name:
        return ""
    try:
        context = load_skill_context(
            skill_name,
            layers=resolve_skill_layers(
                skill_name,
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
        topic_name = str(getattr(route, "skill_topic", "") or "").strip().lower()
        if topic_name:
            topic_context = load_skill_context(topic_name, max_chars=6000)
            if topic_context.get("body"):
                sections.append(
                    "## Selected subfield Skill\n"
                    f"name: {topic_context.get('name', topic_name)}\n"
                    f"description: {topic_context.get('description', '')}\n"
                    f"{topic_context['body']}"
                )
        method_ids = [
            str(item or "").strip().lower()
            for item in (selected_skills or [str(getattr(route, "derived_skill", "") or "")])
            if str(item or "").strip()
        ][:3]
        for index, derived_name in enumerate(method_ids, start=1):
            derived = load_derived_skill_context(derived_name, max_chars=5000)
            sections.append(
                f"## Selected method Skill {index}\n"
                f"name: {derived.get('name', derived_name)}\n"
                f"description: {derived.get('description', '')}\n"
                f"when_to_use: {derived.get('when_to_use', '')}\n"
                f"when_not_to_use: {derived.get('when_not_to_use', '')}\n"
                f"{derived.get('body', '')}"
            )
        if topic_name:
            topic = next(
                (item for item in discover_skill_children(skill_name) if item.name == topic_name),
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
    """只有出现真实失败尝试后，才公开诊断型 Skill 记忆。"""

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
