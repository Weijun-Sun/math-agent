# OpenAI-Math 工具执行节点：只执行 Reason 节点提交的工具请求，并把结果写回 ToolEvidence 与 tool_feedback。
from __future__ import annotations

import json
from typing import Any, Dict, List

from .route import select_active_tools
from ..state import (
    NodeResult,
    commit_tool_evidence,
    merge_solve_state,
    parsed_problem_from_graph_state,
    route_from_graph_state,
    state_value,
)


def execute_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    parsed = parsed_problem_from_graph_state(state)
    route = route_from_graph_state(state)
    active_tools = list(state_value(state, "active_tools", []) or []) or select_active_tools(agent, route, parsed)
    pending_requests = state_value(state, "pending_tool_requests", [])
    if not isinstance(pending_requests, list):
        pending_requests = []

    executed_ids = {
        str(item)
        for item in state_value(state, "executed_tool_request_ids", [])
        if str(item).strip()
    }
    fresh_requests: List[Dict[str, Any]] = []
    for request in pending_requests:
        if not isinstance(request, dict):
            continue
        request_id = str(request.get("id") or request.get("request_id") or request.get("tool_name") or "").strip()
        if not request_id or request_id in executed_ids:
            continue
        fresh_requests.append(request)
        executed_ids.add(request_id)

    results = agent.tool_dispatcher.execute_many(
        fresh_requests,
        active_tools=active_tools,
    )
    previous_feedback = list(state_value(state, "tool_feedback", []) or [])
    tool_feedback = previous_feedback + results
    solve_progress = list(state_value(state, "solve_progress", []) or [])
    solve_progress.extend(_progress_steps_from_results(fresh_requests, results, len(solve_progress)))

    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="execute",
        active_tools=active_tools,
        loaded_tools=active_tools,
        tool_feedback=tool_feedback,
        executed_tool_request_ids=sorted(executed_ids),
        round_id=int(state_value(state, "round_id", 0) or 0) + 1,
        tool_round_id=int(state_value(state, "tool_round_id", 0) or 0) + 1,
        # The next model turn receives only this compact state summary. Raw
        # user/assistant/tool messages are intentionally not carried forward.
        solve_progress=solve_progress,
        conversation_messages=[],
    )

    tool_evidence: List[Dict[str, Any]] = []
    request_by_id = {
        str(request.get("id") or request.get("request_id") or ""): request
        for request in fresh_requests
        if isinstance(request, dict)
    }
    for index, result in enumerate(results, start=1):
        status = str(result.get("status") or "failed").strip().lower()
        request = request_by_id.get(str(result.get("request_id") or ""), {})
        arguments = request.get("arguments", {}) if isinstance(request, dict) else {}
        if not isinstance(arguments, dict):
            arguments = {}
        subproblem = (
            arguments.get("local_goal")
            or arguments.get("expression")
            or arguments.get("problem")
            or result.get("tool_name")
        )
        raw_result = result.get("result")
        result_status = (
            str(raw_result.get("status") or "").strip().lower()
            if isinstance(raw_result, dict)
            else ""
        )
        helper_result_usable = status == "llm_returned" and result_status == "success"
        solve_state, tool_record = commit_tool_evidence(
            solve_state,
            request_id=str(result.get("request_id") or f"tool_{index}"),
            source={"type": "tool", "name": result.get("tool_name", "")},
            status=status,
            result=result.get("result"),
            subproblem=str(subproblem or "").strip(),
            result_type=str(result.get("result_type") or ""),
            verified=status == "success",
            usable=status == "success" or helper_result_usable,
            result_status=result_status or ("success" if status == "success" else ""),
            error=str(result.get("message") or result.get("error") or ""),
            error_type=str(result.get("error_type") or ""),
            retryable=bool(result.get("retryable", False)),
            phase="execute",
            count_tool_call=True,
        )
        tool_evidence.append(tool_record)

    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "execute",
                "event_type": "tools_executed",
                "content": {
                    "round": int(state_value(state, "round_id", 0) or 0),
                    "active_tools": active_tools,
                    "requests": fresh_requests,
                    "results": results,
                    "skipped_duplicate_count": max(0, len(pending_requests) - len(fresh_requests)),
                    "context": {"solve_progress_count": len(solve_progress)},
                },
            }
        ],
    }


def _progress_steps_from_results(
    requests: List[Dict[str, Any]],
    results: List[Dict[str, Any]],
    previous_count: int = 0,
) -> List[Dict[str, Any]]:
    """Append concise completed steps without retaining raw model messages."""

    request_by_id = {
        str(request.get("id") or request.get("request_id") or ""): request
        for request in requests
        if isinstance(request, dict)
    }
    progress: List[Dict[str, Any]] = []
    for offset, result in enumerate(results, start=previous_count + 1):
        request = request_by_id.get(str(result.get("request_id") or ""), {})
        arguments = request.get("arguments", {}) if isinstance(request, dict) else {}
        if not isinstance(arguments, dict):
            arguments = {}
        subproblem = (
            arguments.get("local_goal")
            or arguments.get("expression")
            or arguments.get("problem")
            or result.get("tool_name")
        )
        raw_result = result.get("result")
        result_status = ""
        if isinstance(raw_result, dict):
            result_status = str(raw_result.get("status") or "").strip().lower()
        if isinstance(raw_result, dict) and "result" in raw_result:
            raw_result = raw_result.get("result")
        outer_status = str(result.get("status") or "failed").strip().lower()
        progress.append(
            {
                "step": offset,
                "request_id": str(result.get("request_id") or "").strip(),
                "subproblem": str(subproblem or "").strip(),
                "tool_name": str(result.get("tool_name") or "").strip(),
                "result": _result_text(raw_result, result.get("message")),
                "status": outer_status,
                "result_status": result_status,
                "usable": outer_status == "success" or (
                    outer_status == "llm_returned" and result_status == "success"
                ),
                "error_type": str(result.get("error_type") or "").strip(),
                "error": str(result.get("message") or result.get("error") or "").strip(),
                "retryable": bool(result.get("retryable", False)),
            }
        )
    return progress


def _result_text(result: Any, fallback: Any = "") -> str:
    """Keep every tool result readable, including falsey structured values."""

    if result is not None:
        if isinstance(result, (dict, list, tuple, bool, int, float)):
            return json.dumps(result, ensure_ascii=False, default=str)
        return str(result).strip()
    return str(fallback or "").strip()

