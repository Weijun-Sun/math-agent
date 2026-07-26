# OpenAI-Math 状态契约：定义节点之间允许传递的最小数据边界。
from __future__ import annotations

import operator
from typing import Annotated, Any, Dict, TypedDict

from math_agent.schemas import MathState, SolveState


class OpenAIMathGraphState(TypedDict, total=False):
    """OpenAI-Math 的 LangGraph 外层状态。

    阶段数据统一放入 ``solve_state``，节点之间不再复制平行顶层字段。
    ``trace`` 只用于诊断记录，不参与流程决策。
    """

    raw_problem: str
    idx: Any
    session_id: str
    protocol_version: str
    solve_state: Dict[str, Any]
    trace: Annotated[list[Dict[str, Any]], operator.add]
    final_response: str
    structured_result: Dict[str, Any]


NodeResult = Dict[str, Any]

__all__ = ["OpenAIMathGraphState", "NodeResult", "MathState", "SolveState"]
