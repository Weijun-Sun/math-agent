# Intern 答案整理节点：统一整理主循环与接力求解产生的候选答案。
from __future__ import annotations

from typing import Any, Dict

from math_agent.agent_algorithms.nodes import final_answer_formatter
from .reason import model_response_trace
from ..state import NodeResult, merge_solve_state, parsed_problem_from_graph_state, route_from_graph_state, state_value


def _failed_candidate(candidate: Dict[str, Any], error: str) -> Dict[str, Any]:
    """记录整理器失败，同时保留原始候选答案。"""

    failed = dict(candidate)
    policy = candidate.get("policy_artifact", {})
    failed_policy = dict(policy) if isinstance(policy, dict) else {}
    failed_policy.update(
        {
            "answer_formatter_used": False,
            "answer_formatter_error": error,
        }
    )
    failed.update(
        {
            "policy_artifact": failed_policy,
            "failure_type": "answer_formatting_failed",
            "answer_formatter_used": False,
            "answer_formatter_attempted": True,
            "answer_formatter_skipped": False,
            "answer_formatter_error": error,
        }
    )
    return failed


def format_answer_node(agent: Any, state: Dict[str, Any]) -> NodeResult:
    route = route_from_graph_state(state)
    parsed = parsed_problem_from_graph_state(state)
    compiled_candidates = [
        item
        for item in list(state_value(state, "compiled_candidates", []) or [])
        if isinstance(item, dict) and not bool(item.get("contradicted"))
    ]
    best_available_candidates = [
        item
        for item in list(state_value(state, "best_available_candidates", []) or [])
        if isinstance(item, dict) and not bool(item.get("contradicted"))
    ]
    candidates = compiled_candidates or best_available_candidates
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
            prompt = final_answer_formatter.build_prompt(
                problem=str(state.get("problem") or ""),
                candidate=candidate,
                expected_count=expected_count,
            )
            response = agent.intern_answer_formatter_llm(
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
                formatted["answer_formatter_attempted"] = True
                formatted["answer_formatter_skipped"] = False
        except Exception as exc:  # noqa: BLE001 - 整理失败必须进入恢复流程。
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
        + len(formatted_candidates),
    )
    return {
        "solve_state": solve_state,
        "trace": trace,
    }

__all__ = ["format_answer_node"]
