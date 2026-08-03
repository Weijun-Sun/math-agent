# OpenAI-Math 工具执行节点：只执行 Reason 节点提交的工具请求，并把结果写回 ToolEvidence 与 tool_feedback。
from __future__ import annotations

import json
from typing import Any, Dict, List

from math_agent.agent_algorithms.openai_math.planning.step_planner import validate_plan_step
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
        )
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
    )

    planner_events: list[dict[str, Any]] = []
    for result in results:
        if str(result.get("tool_name") or "").strip() != "plan_solution_steps":
            continue
        solve_state, planner_event = _commit_planner_result(solve_state, result)
        planner_events.append(planner_event)

    tool_evidence: List[Dict[str, Any]] = []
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
                    "planner_events": planner_events,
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
        tool_name = str(item.get("tool_name") or "").strip()
        arguments = dict(item.get("arguments") or {}) if isinstance(item.get("arguments"), dict) else {}
        if tool_name == "plan_solution_steps":
            # These fields are host-owned context. Do not let a model-supplied
            # placeholder replace the original problem or durable progress.
            arguments["problem"] = str(state.get("problem") or solve_state.get("problem") or "")
            arguments["problem_spec"] = json.dumps(
                solve_state.get("parsed", {}) or {}, ensure_ascii=False, default=str
            )
            arguments["completed_steps"] = json.dumps(
                solve_state.get("P_solving_steps", []) or [], ensure_ascii=False, default=str
            )
            arguments["failed_steps"] = json.dumps(
                solve_state.get("failed_plan_steps", []) or [], ensure_ascii=False, default=str
            )
            arguments["replan_reason"] = str(solve_state.get("repair_hint") or "").strip()
            arguments["session_id"] = str(
                solve_state.get("session_id") or state.get("session_id") or ""
            ).strip()
        item["arguments"] = arguments
        prepared.append(item)
    return prepared


def _model_visible_result(result: Dict[str, Any]) -> Dict[str, Any]:
    """Hide the rest of a plan from the main model until it reaches each step."""

    if str(result.get("tool_name") or "").strip() != "plan_solution_steps":
        return result
    payload = result.get("result") if isinstance(result.get("result"), dict) else {}
    steps = payload.get("steps") if isinstance(payload.get("steps"), list) else []
    current = steps[0] if steps and isinstance(steps[0], dict) else {}
    public = dict(result)
    public["result"] = {
        "status": str(payload.get("status") or "failed"),
        "mode": str(payload.get("mode") or ""),
        "step_count": len(steps),
        "current_step": {
            key: current.get(key, "")
            for key in ("step_id", "goal", "input", "expected_output")
            if current.get(key) not in (None, "")
        },
        "error": str(payload.get("error") or ""),
    }
    return public


def _commit_planner_result(
    solve_state: Dict[str, Any],
    result: Dict[str, Any],
) -> tuple[Dict[str, Any], Dict[str, Any]]:
    """Commit only the planning artifact returned by the native planner tool."""

    payload = result.get("result")
    payload = payload if isinstance(payload, dict) else {}
    inner_status = str(payload.get("status") or "").strip().lower()
    steps = payload.get("steps") if isinstance(payload.get("steps"), list) else []
    normalized_steps: list[dict[str, Any]] = []
    validation_error = ""
    for index, item in enumerate(steps, start=1):
        if not isinstance(item, dict):
            validation_error = f"invalid_step:not_an_object:step_{index}"
            break
        normalized = {
            "step_id": str(item.get("step_id") or f"step_{index}"),
            "goal": str(item.get("goal") or "").strip(),
            "input": str(item.get("input") or "").strip(),
            "expected_output": str(item.get("expected_output") or "").strip(),
            "dependencies": list(item.get("dependencies") or []),
            "status": "pending",
        }
        validation_error = validate_plan_step(normalized)
        if validation_error:
            break
        normalized_steps.append(normalized)
    success = inner_status == "success" and bool(normalized_steps) and not validation_error
    attempts = int(solve_state.get("planning_attempts", 0) or 0) + 1
    is_replan = (
        str(payload.get("mode") or "").strip().lower() == "replan"
        or str(solve_state.get("plan_status") or "").strip().lower() == "replan_required"
        or bool(solve_state.get("failed_plan_steps"))
    )
    path_id = f"path_{attempts}" if is_replan and success else ""
    if path_id:
        normalized_steps = _namespace_plan_steps(normalized_steps, path_id)
    updated = merge_solve_state(
        solve_state,
        current_phase="plan" if success else "reasoning",
        planned_steps=normalized_steps if success else list(solve_state.get("planned_steps", []) or []),
        current_plan_step=normalized_steps[0] if success else {},
        current_plan_step_index=0,
        plan_status="success" if success else "failed",
        plan_parse_error="" if success else (
            validation_error
            or str(payload.get("error") or result.get("message") or "planner_failed")
        ),
        planning_attempts=attempts,
        plan_revision=attempts,
        plan_path_id=path_id or str(solve_state.get("plan_path_id") or ""),
    )
    return updated, {
        "status": "success" if success else "failed",
        "step_count": len(normalized_steps),
        "error": "" if success else (
            validation_error
            or str(payload.get("error") or result.get("message") or "planner_failed")
        ),
        "mode": str(payload.get("mode") or ""),
        "path_id": path_id,
    }


def _namespace_plan_steps(steps: List[Dict[str, Any]], path_id: str) -> List[Dict[str, Any]]:
    """Give a replacement plan a distinct identity from the prior plan."""

    ids = {
        str(item.get("step_id") or ""): f"{path_id}.{item.get('step_id') or ''}"
        for item in steps
        if str(item.get("step_id") or "").strip()
    }
    namespaced: List[Dict[str, Any]] = []
    for item in steps:
        step = dict(item)
        old_id = str(step.get("step_id") or "")
        step["step_id"] = ids.get(old_id, f"{path_id}.{old_id}")
        dependencies = []
        for dependency in list(step.get("dependencies") or []):
            dependency_text = str(dependency)
            dependencies.append(ids.get(dependency_text, dependency_text))
        step["dependencies"] = dependencies
        namespaced.append(step)
    return namespaced


def _progress_steps_from_results(
    requests: List[Dict[str, Any]],
    results: List[Dict[str, Any]],
    previous_count: int = 0,
    round_id: int = 0,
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
        if tool_name == "plan_solution_steps":
            # Planning is a state transition, not a solved mathematical step.
            continue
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


def _result_text(result: Any, fallback: Any = "") -> str:
    """Keep every tool result readable, including falsey structured values."""

    if result is not None:
        if isinstance(result, (dict, list, tuple, bool, int, float)):
            return json.dumps(result, ensure_ascii=False, default=str)
        return str(result).strip()
    return str(fallback or "").strip()

