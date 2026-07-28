# OpenAI-Math 推理节点：调用策略推理能力，生成动作请求、计划和候选答案。
from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.reasoning import action_parser
from math_agent.agent_algorithms.openai_math.reasoning import conversation
from math_agent.agent_algorithms.openai_math.reasoning import progress_context
from ..state import NodeResult


def reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    parsed = agent._parsed_problem_from_graph_state(state)
    route = agent._route_from_graph_state(state)
    rule_context = agent._rule_context_from_graph_state(state)
    round_id = int(agent._state_value(state, "round_id", 0) or 0)
    active_tools = list(agent._state_value(state, "active_tools", []) or []) or agent._active_tool_names_for_policy(route, parsed)
    tool_feedback_in = list(agent._state_value(state, "tool_feedback", []) or [])
    conversation_in = list(agent._state_value(state, "conversation_messages", []) or [])
    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="reasoning",
        parsed=agent._state_value(state, "parsed", {}),
        route=agent._state_value(state, "route", {}),
        rule_context=agent._state_value(state, "rule_context", {}),
        loaded_tools=active_tools,
        active_tools=active_tools,
        capabilities=route.capabilities,
        required_evidence=route.required_evidence,
    )
    solve_state["used_reasoning_rounds"] = int(solve_state.get("used_reasoning_rounds", 0)) + 1
    solve_state = agent._refresh_remaining_budget(solve_state)
    reasoning_context = progress_context.build({**state, "solve_state": solve_state})
    candidates, generation_trace = agent._generate_candidates(
        state["raw_problem"],
        state.get("idx", 0),
        route,
        rule_context,
        parsed,
        round_id,
        tool_feedback=tool_feedback_in,
        conversation_messages=conversation_in,
        reasoning_context=reasoning_context,
    )
    primary_candidate = candidates[0] if candidates else {}
    primary_artifact = primary_candidate.get("policy_artifact", {}) if isinstance(primary_candidate, dict) else {}
    if not isinstance(primary_artifact, dict):
        primary_artifact = {}
    method_history = progress_context.record_method(
        list(solve_state.get("method_history", []) or []),
        primary_artifact,
        round_id=round_id,
    )
    context_diagnostics = progress_context.diagnostics(reasoning_context)
    for event in generation_trace:
        if not isinstance(event, dict) or event.get("step") != f"reason_{round_id}":
            continue
        content = event.get("content")
        if isinstance(content, dict):
            content["reasoning_context"] = context_diagnostics
    conversation_out = conversation_in
    conversation_turn = primary_candidate.get("conversation_turn", {}) if isinstance(primary_candidate, dict) else {}
    if isinstance(conversation_turn, dict):
        user_content = str(conversation_turn.get("user_content") or "")
        model_response = conversation_turn.get("model_response")
        if user_content and model_response is not None:
            conversation_out = conversation.append_turn(
                conversation_in,
                user_content=user_content,
                response=model_response,
                max_messages=int(agent.config.max_conversation_messages),
                max_chars=int(agent.config.max_conversation_chars),
            )
    for candidate in candidates:
        if isinstance(candidate, dict):
            candidate.pop("conversation_turn", None)
    remaining_tool_calls = solve_state.get("remaining_budget", {}).get("tool_calls")
    action_request, action_request_error = action_parser.parse_action_request(
        primary_artifact,
        session_id=str(solve_state.get("session_id") or state.get("session_id") or ""),
        active_tools=active_tools,
        remaining_tool_calls=int(remaining_tool_calls) if remaining_tool_calls is not None else None,
    )
    action_request_data = action_request.to_dict()
    primary_artifact["action_request"] = action_request_data
    protocol_error = action_request_error.to_dict() if action_request_error is not None else {}
    if protocol_error:
        primary_artifact["protocol_error"] = protocol_error
        policy_action = "stop"
        pending_tool_requests = []
        generation_trace.append(
            {
                "step": f"reason_{round_id}",
                "event_type": "action_rejected",
                "content": {
                    "action": action_request_data.get("action", ""),
                    "tool_call_count": len(action_request_data.get("tool_calls", []) or []),
                    "claim_count": len(action_request_data.get("claims", []) or []),
                    "error_code": protocol_error.get("error_code", ""),
                    "recoverable": bool(protocol_error.get("recoverable", False)),
                    "suggested_action": protocol_error.get("suggested_action", ""),
                },
            }
        )
    else:
        policy_action = action_request.action
        pending_tool_requests = [
            {
                "id": call.get("request_id"),
                "tool_name": call.get("tool_name"),
                "arguments": call.get("arguments"),
            }
            for call in action_request.tool_calls
        ]
    evidence_gate = agent._evidence_gate(route, tool_feedback_in, policy_artifact=primary_artifact)
    evidence_blocked = False
    updated_tool_feedback = list(tool_feedback_in)
    if policy_action == "submit_answer" and evidence_gate.get("blocked"):
        evidence_blocked = True
        gate_feedback = {
            "request_id": f"evidence_gate_{round_id}",
            "tool_name": "evidence_gate",
            "status": "failed",
            "result": None,
            "result_type": "gate",
            "evidence": "",
            "retryable": True,
            "error_type": "missing_required_evidence",
            "message": f"missing required evidence: {', '.join(evidence_gate.get('missing', []))}",
            "cached": False,
            "cache_key": "",
        }
        updated_tool_feedback.append(gate_feedback)
        primary_artifact["tool_feedback"] = updated_tool_feedback
        generation_trace.append(
            {
                "step": f"reason_{round_id}",
                "event_type": "evidence_blocked",
                "content": {
                    "round": round_id,
                    "required": evidence_gate.get("required", []),
                    "satisfied": evidence_gate.get("satisfied", []),
                    "missing": evidence_gate.get("missing", []),
                    "next_action": "repair",
                },
            }
        )
    solve_state, observation = agent._commit_observation(
        solve_state,
        request_id=f"reason_{round_id}",
        source={"type": "reason", "name": "reason"},
        status="success",
        result={
            "round": round_id,
            "candidate_count": len(candidates),
            "active_tools": active_tools,
            "required_evidence": route.required_evidence,
            "action_request": action_request_data,
            "action_accepted": not bool(protocol_error),
        },
        result_type="reason_candidates",
        verified=False,
        phase="reasoning",
    )
    solve_state = agent._merge_solve_state(
        solve_state,
        policy_action=policy_action,
        pending_tool_requests=pending_tool_requests,
        action_request=action_request_data,
        action_request_error=protocol_error,
        policy_plan=list(primary_artifact.get("plan", [])) if isinstance(primary_artifact.get("plan"), list) else [],
        policy_current_step=agent._safe_int(primary_artifact.get("current_step"), 0),
        policy_decision_summary=str(primary_artifact.get("decision_summary") or "").strip(),
        policy_candidate_answer=str(primary_artifact.get("candidate_answer") or "").strip(),
        policy_reroute_request=primary_artifact.get("reroute_request") if isinstance(primary_artifact.get("reroute_request"), dict) else {},
        policy_artifact=primary_artifact,
        evidence_blocked=evidence_blocked,
        tool_feedback=updated_tool_feedback,
        policy_candidates=candidates,
        attempts=candidates,
        compiled_candidates=candidates,
        errors=[protocol_error] if protocol_error else [],
        conversation_messages=conversation_out,
        method_history=method_history,
    )
    return {
        "solve_state": solve_state,
        "trace": generation_trace,
    }


def after_reason(agent: Any, state: Dict[str, Any]) -> str:
    action_error = agent._state_value(state, "action_request_error", {})
    compiled_candidates = list(agent._state_value(state, "compiled_candidates", []) or [])
    if action_error:
        return "format_answer" if compiled_candidates else "finalize"
    action = str(agent._state_value(state, "policy_action", "") or "").strip().lower()
    evidence_blocked = bool(agent._state_value(state, "evidence_blocked", False))
    remaining = dict(agent._state_value(state, "remaining_budget", {}) or {})
    remaining_tools = int(remaining.get("tool_calls", 0) or 0)
    remaining_reasoning = int(remaining.get("reasoning_rounds", 0) or 0)
    remaining_reroutes = int(remaining.get("reroutes", 0) or 0)
    if action == "call_tools":
        pending_requests = agent._state_value(state, "pending_tool_requests", [])
        if remaining_tools <= 0:
            return "format_answer" if compiled_candidates else "finalize"
        if isinstance(pending_requests, list) and pending_requests:
            return "execute"
        return "repair"
    if evidence_blocked:
        if remaining_reasoning <= 0:
            return "format_answer" if compiled_candidates else "finalize"
        return "repair"
    if action == "submit_answer":
        return "format_answer"
    if action == "request_reroute":
        return "reroute" if remaining_reroutes > 0 else ("format_answer" if compiled_candidates else "finalize")
    if compiled_candidates:
        return "format_answer"
    return "finalize"

