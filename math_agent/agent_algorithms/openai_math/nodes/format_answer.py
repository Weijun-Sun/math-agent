# OpenAI-Math 答案整理节点：统一整理主循环与接力求解产生的候选答案。
from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.openai_math.answering import final_answer_formatter
from .reason import model_response_trace
from ..state import NodeResult, merge_solve_state, parsed_problem_from_graph_state, route_from_graph_state, state_value


def _failed_candidate(candidate: Dict[str, Any], error: str) -> Dict[str, Any]:
    failed = dict(candidate)
    policy = candidate.get("policy_artifact", {})
    failed_policy = dict(policy) if isinstance(policy, dict) else {}
    failed_policy.update(
        {
            "action": "stop",
            "conclusions": [],
            "answer_formatter_used": False,
            "answer_formatter_error": error,
        }
    )
    failed.update(
        {
            "policy_artifact": failed_policy,
            "answer": "UNKNOWN",
            "answer_valid": False,
            "precheck_valid": False,
            "failure_type": "answer_formatting_failed",
            "answer_formatter_used": True,
            "answer_formatter_error": error,
        }
    )
    return failed


def format_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    route = route_from_graph_state(state)
    parsed = parsed_problem_from_graph_state(state)
    candidates = list(state_value(state, "compiled_candidates", []) or [])
    expected_count = final_answer_formatter.expected_part_count(route, parsed)
    formatted_candidates = []
    trace = []

    for candidate in candidates:
        if not isinstance(candidate, dict):
            continue
        candidate_id = candidate.get("candidate_id", 0)
        round_id = candidate.get("round", state_value(state, "round_id", 0))
        response = None
        raw_response = ""
        parse_error = ""
        try:
            formatted = _maybe_bypass_formatter(candidate, route=route, parsed=parsed)
            if formatted is None:
                prompt = final_answer_formatter.build_prompt(
                    problem=str(state.get("problem") or ""),
                    candidate=candidate,
                    expected_count=expected_count,
                )
                response = agent.openai_answer_formatter_llm(
                    prompt,
                    temperature=0.0,
                    max_tokens=int(agent.config.answer_formatter_max_tokens),
                    thinking_mode=bool(getattr(agent.config, "answer_formatter_thinking_mode", False)),
                )
                raw_response = str(response.content or "")
                if response.was_truncated:
                    parse_error = "answer_formatter_response_truncated"
                    parts = {}
                else:
                    parts, parse_error = final_answer_formatter.extract_marked_parts(raw_response, expected_count)
                if parse_error:
                    formatted = _failed_candidate(candidate, parse_error)
                else:
                    formatted = final_answer_formatter.apply_parts(candidate, parts, route=route, parsed=parsed)
                    formatted["answer_formatter_raw_response"] = raw_response
        except Exception as exc:  # noqa: BLE001 - formatting failure must enter recovery.
            parse_error = f"answer_formatter_request_failed:{type(exc).__name__}:{exc}"
            formatted = _failed_candidate(candidate, parse_error)

        formatted_candidates.append(formatted)
        trace.append(
            {
                "step": "format_answer",
                "event_type": "answer_formatted",
                "content": {
                    "round": round_id,
                    "candidate_id": candidate_id,
                    "source": candidate.get("source", "reason"),
                    "success": not bool(parse_error),
                    "part_count": expected_count,
                    "answer": formatted.get("answer", "UNKNOWN"),
                    "parse_error": parse_error,
                    "model": model_response_trace(response),
                    "diagnostics": {
                        "raw_response": raw_response,
                        "model_response": response.to_dict() if response is not None else {},
                        "skipped": bool(formatted.get("answer_formatter_skipped", False)),
                    },
                },
            }
        )

    primary = formatted_candidates[0] if formatted_candidates else {}
    solve_state = merge_solve_state(
        state.get("solve_state", {}),
        current_phase="answer_formatting",
        compiled_candidates=formatted_candidates,
        policy_candidates=formatted_candidates,
        attempts=formatted_candidates,
        policy_artifact=primary.get("policy_artifact", {}) if isinstance(primary, dict) else {},
        answer_formatter_calls_used=int(state_value(state, "answer_formatter_calls_used", 0) or 0)
        + sum(1 for item in formatted_candidates if not bool(item.get("answer_formatter_skipped", False))),
    )
    return {
        "solve_state": solve_state,
        "trace": trace,
    }


def _maybe_bypass_formatter(
    candidate: Dict[str, Any],
    *,
    route: Any,
    parsed: Any,
) -> Dict[str, Any] | None:
    """Reuse an already verified structured answer without another LLM call."""

    compiler_artifact = candidate.get("compiled_artifact", {})
    if not isinstance(compiler_artifact, dict):
        return None
    answer = str(candidate.get("answer") or compiler_artifact.get("answer") or "").strip()
    if not answer or answer.upper() == "UNKNOWN":
        return None
    if not bool(candidate.get("answer_valid", False)) and not bool(compiler_artifact.get("answer_valid", False)):
        return None
    formatted = final_answer_formatter.apply_parts(
        candidate,
        {1: answer} if final_answer_formatter.expected_part_count(route, parsed) == 1 else {
            part.get("part_id", index): str(part.get("answer") or "").strip()
            for index, part in enumerate(list(compiler_artifact.get("parts", []) or []), start=1)
            if str(part.get("answer") or "").strip()
        },
        route=route,
        parsed=parsed,
    )
    formatted["answer_formatter_used"] = True
    formatted["answer_formatter_skipped"] = True
    formatted["answer_formatter_error"] = ""
    formatted["answer_formatter_raw_response"] = ""
    return formatted


__all__ = ["format_answer_node"]
