"""最终状态归一化。

平台只关心公开返回结构；内部状态可能很丰富，统一在这里收口。
"""

from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.presentation import build_public_result_summary
from math_agent.agent_algorithms.state import (
    math_state_from_graph_state,
    render_trace,
    state_summary,
)
from math_agent.agent_algorithms.schemas import StructuredResult


def normalize_final_state(final_state: Dict[str, Any]) -> Dict[str, Any]:
    """把 LangGraph 最终状态整理成 solve 的返回字典。"""

    idx = _extract_idx(final_state)
    trace = render_trace(final_state.get("event_log", []))
    public_error = _extract_public_error(final_state)
    if public_error is not None:
        return {
            "idx": idx,
            "status": "error",
            "final_response": "",
            "error": public_error,
            "trace": trace,
        }

    final_response = str(final_state.get("final_response", "") or "").strip()
    if not final_response or final_response.upper() == "UNKNOWN":
        return {
            "idx": idx,
            "status": "error",
            "final_response": "",
            "error": {
                "type": "RuntimeError",
                "message": "解题流程结束，但没有生成有效最终答案。",
            },
            "trace": trace,
        }

    structured_result = final_state.get("structured_result")
    if not isinstance(structured_result, dict):
        solve_state = final_state.get("solve_state", {})
        if not isinstance(solve_state, dict):
            solve_state = {}
        route_data = solve_state.get("route", {}) or {}
        structured_result = StructuredResult.llm(
            final_response,
            subject=route_data.get("subject", "general"),
            subfield=route_data.get("subfield", "general"),
            confidence=0.0,
            summary="解题流程结束，但没有生成结构化结果。",
            hint="请检查能力路由、答案整合和结果检查阶段。",
            metadata={
                "state_summary": state_summary(math_state_from_graph_state(final_state))
            },
        ).to_dict()

    return {
        "idx": idx,
        "status": "success",
        "final_response": final_response,
        "trace": trace,
        "result_summary": build_public_result_summary(structured_result),
    }


def _extract_idx(final_state: Dict[str, Any]) -> Any:
    """按平台约定优先从 metadata.idx 取题号。"""

    metadata = final_state.get("metadata")
    if isinstance(metadata, dict) and "idx" in metadata:
        return metadata.get("idx")

    solve_state = final_state.get("solve_state")
    if isinstance(solve_state, dict):
        for key in ("idx", "problem_id"):
            if key in solve_state:
                return solve_state.get(key)

    return None


def _extract_public_error(final_state: Dict[str, Any]) -> Dict[str, str] | None:
    """把内部中文错误状态收束为官方要求的 error.type/error.message。"""

    event_log = final_state.get("event_log", [])
    if isinstance(event_log, list):
        for event in reversed(event_log):
            if not isinstance(event, dict):
                continue
            if event.get("event_type") != "workflow_failed":
                continue
            content = event.get("content")
            if not isinstance(content, dict):
                content = {}
            return {
                "type": str(content.get("错误类型") or "RuntimeError"),
                "message": str(content.get("错误信息") or "工作流执行失败。"),
            }

    structured_result = final_state.get("structured_result")
    if isinstance(structured_result, dict):
        metadata = structured_result.get("metadata")
        if isinstance(metadata, dict) and ("错误类型" in metadata or "错误信息" in metadata):
            return {
                "type": str(metadata.get("错误类型") or "RuntimeError"),
                "message": str(metadata.get("错误信息") or "解题流程执行失败。"),
            }

    return None
