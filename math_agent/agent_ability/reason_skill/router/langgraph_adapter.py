"""Thin adapter for inserting the skill router before a LangGraph reasoner node."""
from __future__ import annotations

from typing import Any

from router import SkillRouter


def build_skill_router_node(router: SkillRouter, *, use_intern: bool = True,
                            top_k: int = 5, max_loaded_skills: int = 3):
    def skill_router_node(state: dict[str, Any]) -> dict[str, Any]:
        problem = state.get("problem") or state.get("problem_text")
        if not isinstance(problem, str) or not problem.strip():
            raise ValueError("state requires non-empty problem or problem_text")
        route = router.route(problem, top_k=top_k, use_intern=use_intern)
        loaded = router.load_skills(route, max_skills=max_loaded_skills)
        update = dict(state)
        update["skill_route"] = route
        update["routed_skill_names"] = [x["name"] for x in loaded]
        update["routed_skill_context"] = "\n\n".join(x["content"] for x in loaded)
        if route["needs_review"]:
            update["next_task"] = "确认题目的数学分类与主方法；不得直接开始长推理"
        return update
    return skill_router_node
