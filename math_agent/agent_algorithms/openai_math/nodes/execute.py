# OpenAI-Math 工具执行节点：只执行 Reason 节点提交的工具请求，并把结果写回 ToolEvidence 与 tool_feedback。
from __future__ import annotations

import json
from typing import Any, Dict, List

from math_agent.agent_algorithms.openai_math.knowledge_state import record_evidence
from math_agent.agent_algorithms.openai_math.planning.models import plan_state_from_dict
from .route import select_active_tools
from ..reasoning import conversation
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
    evidence_step_id = str(state_value(state, "current_step_id", "") or "").strip()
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

    prepared_requests = _prepare_tool_requests(
        fresh_requests,
        state,
        parsed,
    )
    results = agent.tool_dispatcher.execute_many(
        prepared_requests,
        active_tools=active_tools,
    )
    model_visible_results = [_model_visible_result(result) for result in results]
    previous_feedback = list(state_value(state, "tool_feedback", []) or [])
    tool_feedback = previous_feedback + model_visible_results
    solve_progress = list(state_value(state, "solve_progress", []) or [])
    solve_progress.extend(
        _progress_steps_from_results(
            prepared_requests,
            model_visible_results,
            len(solve_progress),
            round_id=int(state_value(state, "round_id", 0) or 0) + 1,
            step_id=evidence_step_id,
        )
    )

    working_memory = _update_working_memory(
        state_value(state, "working_memory", {}),
        solve_progress,
        step_id=evidence_step_id,
    )

    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="execute",
        active_tools=active_tools,
        loaded_tools=active_tools,
        tool_feedback=tool_feedback,
        executed_tool_request_ids=sorted(executed_ids),
        round_id=int(state_value(state, "round_id", 0) or 0) + 1,
        tool_round_id=int(state_value(state, "tool_round_id", 0) or 0) + 1,
        # Keep the native assistant tool call and pair its result by request_id.
        conversation_messages=conversation.append_tool_results(
            list(state_value(state, "conversation_messages", []) or []),
            model_visible_results,
            max_messages=6,
            max_chars=256 * 1024,
        ),
        solve_progress=solve_progress,
        working_memory=working_memory,
    )

    tool_evidence: List[Dict[str, Any]] = []
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    solution_graph = solve_state.get("solution_graph", {})
    request_by_id = {
        str(request.get("id") or request.get("request_id") or ""): request
        for request in prepared_requests
        if isinstance(request, dict)
    }
    for index, result in enumerate(model_visible_results, start=1):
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
        solution_graph = record_evidence(
            solution_graph,
            evidence_id=str(tool_record.get("tool_id") or ""),
            step_id=evidence_step_id,
            plan_version=plan.version,
            tool_name=str(result.get("tool_name") or ""),
            status=status,
            usable=bool(tool_record.get("usable")),
        )

    solve_state = merge_solve_state(solve_state, solution_graph=solution_graph)

    return {
        "solve_state": solve_state,
        "trace": [
            {
                "step": "execute",
                "event_type": "tools_executed",
                "content": {
                    "round": int(state_value(state, "round_id", 0) or 0),
                    "active_tools": active_tools,
                    "requests": prepared_requests,
                    "results": results,
                    "model_visible_results": model_visible_results,
                    "skipped_duplicate_count": max(0, len(pending_requests) - len(fresh_requests)),
                    "context": {"solve_progress_count": len(solve_progress)},
                },
            }
        ],
    }


def _prepare_tool_requests(
    requests: List[Dict[str, Any]],
    state: Dict[str, Any],
    parsed: Any,
) -> List[Dict[str, Any]]:
    """Let MCP supply stable planner context instead of relying on model copying."""

    solve_state = state.get("solve_state", {}) or {}
    if not isinstance(solve_state, dict):
        solve_state = {}
    prepared: List[Dict[str, Any]] = []
    for request in requests:
        item = dict(request)
        arguments = dict(item.get("arguments") or {}) if isinstance(item.get("arguments"), dict) else {}
        item["arguments"] = arguments
        prepared.append(item)
    return prepared


def _model_visible_result(result: Dict[str, Any]) -> Dict[str, Any]:
    return result


def _progress_steps_from_results(
    requests: List[Dict[str, Any]],
    results: List[Dict[str, Any]],
    previous_count: int = 0,
    round_id: int = 0,
    step_id: str = "",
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
        tool_name = str(result.get("tool_name") or "").strip()
        goal = (
            arguments.get("local_goal")
            or arguments.get("goal")
            or arguments.get("problem")
            or f"Execute the requested operation: {tool_name}"
        )
        input_value = arguments.get("context") or {
            key: value
            for key, value in arguments.items()
            if key not in {"local_goal", "goal", "problem"}
        }
        if not input_value:
            input_value = arguments.get("expression") or arguments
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
                "step_id": str(step_id or "").strip(),
                "round_id": round_id,
                "request_id": str(result.get("request_id") or "").strip(),
                "goal": str(goal or "").strip(),
                "input": _result_text(input_value),
                "subproblem": str(goal or "").strip(),
                "tool_name": tool_name,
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


def _update_working_memory(
    value: Any,
    solve_progress: List[Dict[str, Any]],
    *,
    step_id: str,
) -> Dict[str, Any]:
    """Build a durable intermediate workspace for the active plan step."""

    memory = dict(value) if isinstance(value, dict) else {}
    current_id = str(step_id or memory.get("step_id") or "").strip()
    entries = [
        item for item in solve_progress
        if isinstance(item, dict)
        and (not current_id or str(item.get("step_id") or "") == current_id)
    ]
    derivations = []
    temporary_conclusions = []
    for item in entries:
        derivation = {
            "round_id": item.get("round_id", item.get("step", 0)),
            "tool_name": item.get("tool_name", ""),
            "operation": item.get("subproblem") or item.get("goal", ""),
            "input": item.get("input", ""),
            "result": item.get("result", ""),
            "status": item.get("status", ""),
            "result_status": item.get("result_status", ""),
            "usable": bool(item.get("usable", False)),
            "error": item.get("error", ""),
        }
        derivations.append(derivation)
        if derivation["usable"] and str(derivation["result"]).strip():
            temporary_conclusions.append(
                {
                    "id": f"T{len(temporary_conclusions) + 1}",
                    "statement": str(derivation["result"]).strip(),
                }
            )
    memory.update(
        {
            "step_id": current_id,
            "derivations": derivations,
            "temporary_conclusions": temporary_conclusions,
            "last_update": derivations[-1] if derivations else {},
        }
    )
    return memory


def _result_text(result: Any, fallback: Any = "") -> str:
    """Keep every tool result readable, including falsey structured values."""

    if result is not None:
        if isinstance(result, (dict, list, tuple, bool, int, float)):
            return json.dumps(result, ensure_ascii=False, default=str)
        return str(result).strip()
    return str(fallback or "").strip()

