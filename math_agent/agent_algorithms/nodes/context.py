# Intern 上下文节点：按当前路线检索规则并生成推理约束。
from __future__ import annotations

from typing import Any, Dict

from ..skill_library import (
    discover_skill_children,
    load_derived_skill_context,
    load_skill_context,
    resolve_skill_layers,
)
from math_agent.agent_algorithms.schemas import RouteDecision, SkillContext

from ..state import NodeResult, merge_solve_state, parsed_problem_from_graph_state, route_from_graph_state


def build_skill_context_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    """装载通用安全约束和当前主线可用工具，不执行能力路由。"""

    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    active_tools = [
        name
        for name in ("solve_local_goal", "solve_code_agent")
        if agent.tool_dispatcher.has_available_tool(name)
    ]
    if not route.tools:
        route = RouteDecision(
            subject="general",
            subfield="general",
            tools=active_tools,
            task_type="prove" if str(parsed.answer_type).strip() == "证明" else "compute",
        )
    safety_constraints = [
        "除非已经证明表达式非零，否则不得用它作除数",
        "除非已经确定两边符号或完成分类讨论，否则不得直接对等式或不等式两边平方",
        "应用定理前必须检查定义域和全部前提",
    ]
    declared_objects = " ".join([*parsed.variables, *parsed.conditions]).lower()
    if any(marker in declared_objects for marker in ("整数", "integer", "\\mathbb{z}", "ℤ")):
        safety_constraints.append(
            "变量仅取整数时，不得在没有说明的情况下使用实数连续性论证"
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
        route={
            "subject": route.subject,
            "subfield": route.subfield,
            "tools": list(route.tools),
            "task_type": route.task_type,
            "skill_name": "",
            "reference_files": [],
            "verifier_profile": "llm_judge",
        },
        active_tools=list(route.tools),
        loaded_tools=list(route.tools),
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
    """加载父级 Skill，并且只加载当前状态确有需要的层级。"""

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
