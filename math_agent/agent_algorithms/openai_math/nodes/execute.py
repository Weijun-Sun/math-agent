# OpenAI-Math 工具执行节点：只执行 Reason 节点提交的工具请求，并把结果写回 ToolEvidence 与 tool_feedback。
from __future__ import annotations

from typing import Any, Dict, List

from math_agent.agent_algorithms.openai_math.reasoning import conversation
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

    remaining_budget = dict(state_value(state, "remaining_budget", {}) or {})
    remaining_tool_calls = max(0, int(remaining_budget.get("tool_calls", 0) or 0))
    results = agent.tool_dispatcher.execute_many(
        fresh_requests,
        max_calls=min(agent.config.max_tool_calls_per_round, remaining_tool_calls),
        active_tools=active_tools,
    )
    previous_feedback = list(state_value(state, "tool_feedback", []) or [])
    tool_feedback = previous_feedback + results
    conversation_messages = conversation.append_tool_results(
        list(state_value(state, "conversation_messages", []) or []),
        results,
        max_messages=int(agent.config.max_conversation_messages),
        max_chars=int(agent.config.max_conversation_chars),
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
        conversation_messages=conversation_messages,
    )

    tool_evidence: List[Dict[str, Any]] = []
    for index, result in enumerate(results, start=1):
        status = str(result.get("status") or "failed").strip().lower()
        solve_state, evidence_record = commit_tool_evidence(
            solve_state,
            request_id=str(result.get("request_id") or f"tool_{index}"),
            source={"type": "tool", "name": result.get("tool_name", "")},
            status=status,
            result=result.get("result"),
            result_type=str(result.get("result_type") or ""),
            verified=status == "success",
            error=str(result.get("message") or result.get("error") or ""),
            phase="execute",
            count_tool_call=True,
        )
        tool_evidence.append(evidence_record)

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
                    "context": conversation.diagnostics(conversation_messages),
                },
            }
        ],
    }

