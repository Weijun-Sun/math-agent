"""工作流级错误整理。

节点内部能处理的问题应当由节点自己写入状态；这里只兜住 LangGraph
整体执行时抛出的异常，并转成中文、可读、可检查的结果。
"""

from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.state import (
    InternGraphState,
    math_state_from_graph_state,
    state_summary,
)
from math_agent.agent_algorithms.schemas import StructuredResult


def build_graph_error_state(
    exc: Exception,
    graph_state: InternGraphState,
) -> Dict[str, Any]:
    """构造工作流失败时的平台返回状态。"""

    summary = state_summary(math_state_from_graph_state(graph_state))
    event_log = list(graph_state.get("event_log", []) or [])
    event_log.append(
        {
            "event_id": f"event_{len(event_log) + 1:05d}",
            "node": "workflow",
            "step": "graph_error",
            "event_type": "workflow_failed",
            "content": {
                "错误类型": type(exc).__name__,
                "错误信息": str(exc),
                "状态摘要": summary,
            },
        }
    )

    return {
        "solve_state": dict(graph_state.get("solve_state", {})),
        "event_log": event_log,
        "llm_context": dict(graph_state.get("llm_context", {}) or {}),
        "final_response": "UNKNOWN",
        "structured_result": StructuredResult.llm(
            "UNKNOWN",
            subject="general",
            subfield="general",
            confidence=0.0,
            summary="解题流程执行失败。",
            hint="请检查题意抽取、能力路由、推理、工具执行、结果检查和答案总结阶段。",
            metadata={
                "状态摘要": summary,
                "错误类型": type(exc).__name__,
                "错误信息": str(exc),
            },
        ).to_dict(),
    }
