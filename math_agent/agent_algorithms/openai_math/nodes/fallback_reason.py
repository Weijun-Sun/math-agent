# OpenAI-Math 接力求解节点：主循环失败时整理已有证据和推理片段，生成一个待验证的保底候选。
from __future__ import annotations

import json
from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.reasoning import fallback_reasoner
from math_agent.agent_algorithms.openai_math.reasoning import conversation
from ..state import NodeResult


def fallback_reason_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    parsed = agent._parsed_problem_from_graph_state(state)
    route = agent._route_from_graph_state(state)
    round_id = int(agent._state_value(state, "round_id", 0) or 0)
    fallback_calls_used = int(agent._state_value(state, "fallback_calls_used", 0) or 0) + 1
    candidate_id = 900 + fallback_calls_used

    policy_artifact, fallback_event = fallback_reasoner.generate(agent, state)
    if not isinstance(policy_artifact, dict):
        policy_artifact = {}
    conversation_messages = list(agent._state_value(state, "conversation_messages", []) or [])
    conversation_turn = policy_artifact.pop("_conversation_turn", {})
    if isinstance(conversation_turn, dict):
        user_content = str(conversation_turn.get("user_content") or "")
        model_response = conversation_turn.get("model_response")
        if user_content and model_response is not None:
            conversation_messages = conversation.append_turn(
                conversation_messages,
                user_content=user_content,
                response=model_response,
                max_messages=int(agent.config.max_conversation_messages),
                max_chars=int(agent.config.max_conversation_chars),
            )
    policy_artifact.setdefault("action", "submit_answer")
    policy_artifact.setdefault("status", "best_effort")
    policy_artifact.setdefault("method", "fallback_reasoning")
    policy_artifact.setdefault("confidence", 0.45)
    policy_artifact["tool_feedback"] = list(agent._state_value(state, "tool_feedback", []) or [])
    policy_artifact["active_tools"] = list(agent._state_value(state, "active_tools", []) or [])

    compiler_artifact, compiler_event = agent._compile_answer(
        state["raw_problem"],
        policy_artifact,
        state.get("idx", 0),
        candidate_id,
        route,
        parsed,
        round_id,
    )
    compiler_event["step"] = f"fallback_reason_{round_id}"
    compiler_event["event_type"] = "answer_compiled"
    answer = str(compiler_artifact.get("answer", "") or "")
    precheck_valid = bool(answer) and not agent._is_bad_short_answer(answer) and not agent._needs_answer_repair(answer)
    candidate = {
        "round": round_id,
        "candidate_id": candidate_id,
        "source": "fallback_reason",
        "raw_response": policy_artifact.get("raw_response", ""),
        "raw_policy_answer": policy_artifact.get("notes", ""),
        "policy_artifact": policy_artifact,
        "compiled_artifact": compiler_artifact,
        "tool_feedback": policy_artifact.get("tool_feedback", []),
        "content": json.dumps(policy_artifact, ensure_ascii=False),
        "answer": answer,
        "answer_valid": bool(answer) and not agent._is_bad_short_answer(answer),
        "precheck_valid": precheck_valid,
        "failure_type": "" if precheck_valid else "invalid_final_answer",
        "route_subject": route.subject,
        "route_subfield": route.subfield,
        "fallback_reason_used": True,
    }

    solve_state = agent._merge_solve_state(
        state.get("solve_state", {}),
        current_phase="fallback_reason",
        fallback_calls_used=fallback_calls_used,
        fallback_reason_used=True,
        policy_artifact=policy_artifact,
        policy_action=str(policy_artifact.get("action") or "submit_answer").strip().lower(),
        policy_plan=list(policy_artifact.get("plan", [])) if isinstance(policy_artifact.get("plan"), list) else [],
        policy_current_step=agent._safe_int(policy_artifact.get("current_step"), 0),
        policy_decision_summary=str(policy_artifact.get("decision_summary") or "").strip(),
        policy_candidate_answer=str(policy_artifact.get("candidate_answer") or "").strip(),
        policy_reroute_request=policy_artifact.get("reroute_request") if isinstance(policy_artifact.get("reroute_request"), dict) else {},
        pending_tool_requests=[],
        policy_candidates=[candidate],
        attempts=[candidate],
        compiled_candidates=[candidate],
        tool_feedback=list(policy_artifact.get("tool_feedback", []) or []),
        round_id=round_id,
        conversation_messages=conversation_messages,
    )
    solve_state["used_reasoning_rounds"] = int(solve_state.get("used_reasoning_rounds", 0) or 0) + 1
    solve_state = agent._refresh_remaining_budget(solve_state)
    solve_state, observation = agent._commit_observation(
        solve_state,
        request_id=f"fallback_reason_{round_id}_{fallback_calls_used}",
        source={"type": "reason", "name": "fallback_reason"},
        status="success",
        result={
            "candidate_id": candidate_id,
            "answer": answer,
            "precheck_valid": precheck_valid,
            "fallback_source": policy_artifact.get("fallback_source", ""),
        },
        result_type="fallback_candidate",
        verified=False,
        phase="fallback_reason",
    )

    return {
        "solve_state": solve_state,
        "trace": [
            fallback_event,
            compiler_event,
        ],
    }

