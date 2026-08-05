"""Ask a fast renderer to organize one step result before verification."""

from __future__ import annotations

from typing import Any

from ..answering import final_answer_formatter
from ..planning.models import plan_state_from_dict
from ..state import NodeResult, merge_solve_state, state_value


def format_step_node(agent: Any, state: dict[str, Any]) -> NodeResult:
    """Reuse the existing answer renderer for one local step."""

    solve_state = _solve_state(state)
    plan = plan_state_from_dict(solve_state.get("plan_state"))
    step_id = str(
        state_value(state, "current_step_id", "")
        or plan.current_step_id
        or ""
    ).strip()
    step = plan.steps.get(step_id)
    if not step:
        return _failure(solve_state, step_id, "active step not found")

    policy_artifact = state_value(state, "policy_artifact", {}) or {}
    if not isinstance(policy_artifact, dict):
        policy_artifact = {}
    action_request = state_value(state, "action_request", {}) or {}
    if not isinstance(action_request, dict):
        action_request = {}

    candidate = _candidate_text(policy_artifact, action_request)
    prompt = _build_prompt(step_id, step.goal, step.input, candidate)
    try:
        response = agent.openai_answer_formatter_llm(
            prompt,
            temperature=0.0,
            max_tokens=int(
                getattr(agent.config, "answer_formatter_max_tokens", 2048)
            ),
            thinking_mode=bool(
                getattr(agent.config, "answer_formatter_thinking_mode", False)
            ),
        )
        raw_response = str(response.content or "")
        parts, parse_error = final_answer_formatter.extract_marked_parts(raw_response, 1)
        formatted_result = parts.get(1, "") if not parse_error else ""
        if formatted_result.strip().upper() == "UNKNOWN":
            formatted_result = ""
    except Exception as exc:  # Formatting failure must not create a fact.
        return _failure(
            solve_state,
            step_id,
            f"step_answer_formatter_request_failed:{type(exc).__name__}:{exc}",
        )

    if not formatted_result:
        return _failure(solve_state, step_id, "step_answer_formatter_result_empty")

    source = _source_conclusion(policy_artifact)
    source.update(
        {
            "part_id": 1,
            "content": formatted_result,
            "proof": formatted_result,
            "status": "candidate",
        }
    )
    formatted_policy = dict(policy_artifact)
    formatted_policy.update(
        {
            "action": "submit_step_result",
            "conclusions": [source],
            "step_id": step_id,
            "step_formatter_used": True,
            "proof_artifact": dict(
                policy_artifact.get("proof_artifact")
                or action_request.get("proof_artifact")
                or {}
            ),
        }
    )
    updated = merge_solve_state(
        solve_state,
        current_phase="step_answer_formatted",
        policy_artifact=formatted_policy,
        step_formatting_status="passed",
        step_formatted_result=formatted_result,
        step_formatting_raw_response=raw_response,
    )
    return {
        "solve_state": updated,
        "trace": [
            {
                "step": "format_step",
                "event_type": "step_answer_formatted",
                "content": {
                    "step_id": step_id,
                    "success": True,
                    "result": formatted_result,
                },
            }
        ],
    }


def after_step_format(state: dict[str, Any]) -> str:
    solve_state = _solve_state(state)
    return (
        "commit_step"
        if str(solve_state.get("step_formatting_status") or "").lower() == "passed"
        else "reason"
    )


def _candidate_text(policy_artifact: dict[str, Any], action_request: dict[str, Any]) -> str:
    conclusions = [
        item
        for item in list(policy_artifact.get("conclusions", []) or [])
        if isinstance(item, dict)
    ]
    text = "\n".join(
        str(item.get("content") or item.get("proof") or "").strip()
        for item in conclusions
        if str(item.get("content") or item.get("proof") or "").strip()
    )
    if text:
        return text
    step_result = action_request.get("step_result", {})
    return str(step_result.get("result") or "").strip() if isinstance(step_result, dict) else ""


def _source_conclusion(policy_artifact: dict[str, Any]) -> dict[str, Any]:
    conclusions = policy_artifact.get("conclusions", [])
    if isinstance(conclusions, list):
        for item in conclusions:
            if isinstance(item, dict):
                return dict(item)
    return {}


def _build_prompt(step_id: str, goal: str, input_text: str, candidate: str) -> str:
    return (
        "Organize the candidate result for one local solving step only. "
        "Do not solve, verify, correct, or complete the original problem. "
        "Do not invent missing proof claims or close unresolved obligations. "
        "The returned content must be a complete, self-contained mathematical "
        "statement of the current step conclusion. Preserve all mathematical "
        "content needed for this local conclusion.\n"
        f"Current step id: {step_id}\n"
        f"Current step goal: {goal}\n"
        f"Current step input: {input_text}\n"
        "conclusions.content:\n"
        f"{candidate}\n\n"
        "Return the minimally organized local conclusion in the existing "
        "[[ANSWER_BEGIN]] ... [[ANSWER_END]] format."
    )


def _failure(solve_state: dict[str, Any], step_id: str, reason: str) -> NodeResult:
    updated = merge_solve_state(
        solve_state,
        current_phase="step_answer_formatting_failed",
        step_formatting_status="failed",
        step_formatting_error=reason,
        step_formatted_result="",
        planning_decision="retry_step",
    )
    return {
        "solve_state": updated,
        "trace": [
            {
                "step": "format_step",
                "event_type": "step_answer_formatting_failed",
                "content": {"step_id": step_id, "success": False, "reason": reason},
            }
        ],
    }


def _solve_state(state: dict[str, Any]) -> dict[str, Any]:
    value = state.get("solve_state", {}) if isinstance(state, dict) else {}
    return value if isinstance(value, dict) else {}


__all__ = ["after_step_format", "format_step_node"]
