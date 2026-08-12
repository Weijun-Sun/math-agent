"""普通题与证明题工作流选择。"""

from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.state import parsed_problem_from_graph_state


PROOF_ANSWER_TYPES = {"证明", "构造", "反例"}


def select_workflow(state: Dict[str, Any]) -> str:
    """根据规范化题目描述选择工作流。"""

    parsed = parsed_problem_from_graph_state(state)
    if str(parsed.answer_type or "").strip().lower() in PROOF_ANSWER_TYPES:
        return "proof"
    return "general"


__all__ = ["PROOF_ANSWER_TYPES", "select_workflow"]
