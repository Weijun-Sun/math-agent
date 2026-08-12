"""主线工具激活与通用路线数据整理。"""

from __future__ import annotations

from dataclasses import replace
from typing import Any, Iterable

from ..schemas import RouteDecision


def select_active_tools(agent: Any, route: RouteDecision | None = None, parsed: Any = None) -> list[str]:
    """返回当前主线允许使用的两个局部工具。"""

    del route, parsed
    return [
        name
        for name in ("solve_local_goal", "solve_code_agent")
        if agent.tool_dispatcher.has_available_tool(name)
    ]


def adjust_route(route: RouteDecision, repair_hint: str = "") -> RouteDecision:
    """保留旧恢复状态所需的不可变裁剪，不执行任何重新路由。"""

    del repair_hint
    return replace(route, methods=list(route.methods)[:4], tools=[])


def route_to_dict(route: RouteDecision) -> dict[str, Any]:
    """把历史状态中的能力记录转换为普通字典。"""

    return {
        "subject": route.subject,
        "subfield": route.subfield,
        "methods": list(route.methods),
        "tools": list(route.tools),
        "task_type": route.task_type,
        "skill_name": route.skill_name,
        "reference_files": list(route.reference_files),
        "verifier_profile": route.verifier_profile,
        "skill_confidence": route.skill_confidence,
        "secondary_domains": list(route.secondary_domains),
        "skill_review_required": route.skill_review_required,
        "skill_candidates": list(route.skill_candidates),
        "skill_routing_method": route.skill_routing_method,
        "skill_routing_reason": route.skill_routing_reason,
        "skill_topic": route.skill_topic,
        "skill_topic_candidates": list(route.skill_topic_candidates),
        "skill_retrieval_candidates": list(route.skill_retrieval_candidates),
        "skill_routing_trace": list(route.skill_routing_trace),
        "derived_skill": route.derived_skill,
        "derived_skill_candidates": list(route.derived_skill_candidates),
        "derived_routing_method": route.derived_routing_method,
        "derived_routing_reason": route.derived_routing_reason,
    }


__all__ = ["select_active_tools", "adjust_route", "route_to_dict"]
