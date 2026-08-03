"""Native-tool adapter for the independent step-planning LLM.

The adapter owns planner conversations separately from the main reasoning
conversation.  It is deliberately a planning-only capability: it never
executes a step, computes a result, verifies a claim, or submits an answer.
"""

from __future__ import annotations

import hashlib
import json
from typing import Any

from math_agent.schemas.model_response_adapter import ModelResponse, normalize_model_response

from .step_planner import StepPlan, build_step_planner_prompt, parse_step_plan
from ..reasoning import conversation


class StepPlannerTool:
    """Expose the step planner as one stateful, planning-only native tool."""

    def __init__(
        self,
        llm: Any,
        *,
        max_tokens: int = 4096,
        temperature: float = 0.0,
        enable_thinking: bool = False,
    ) -> None:
        self.llm = llm
        self.max_tokens = max(256, int(max_tokens))
        self.temperature = float(temperature)
        self.enable_thinking = bool(enable_thinking)
        self._conversations: dict[str, list[dict[str, Any]]] = {}

    def plan_solution_steps(
        self,
        *,
        problem: str,
        problem_spec: str = "",
        completed_steps: str = "",
        failed_steps: str = "",
        replan_reason: str = "",
        session_id: str = "",
    ) -> dict[str, Any]:
        """Generate a candidate path and return no non-planning artifact."""

        problem_text = str(problem or "").strip()
        if not problem_text:
            return {"status": "failed", "steps": [], "error": "problem is required"}

        session_key = self._session_key(problem_text, session_id)
        parsed_problem_spec = _parse_json_or_text(problem_spec)
        parsed_completed_steps = _parse_json_list(completed_steps)
        parsed_failed_steps = _parse_json_list(failed_steps)
        mode = "replan" if (
            str(replan_reason or "").strip()
            or parsed_completed_steps
            or parsed_failed_steps
        ) else "initial"
        prompt = build_step_planner_prompt(
            problem=problem_text,
            problem_spec=parsed_problem_spec,
            completed_steps=parsed_completed_steps,
            failed_steps=parsed_failed_steps,
            replan_reason=str(replan_reason or "").strip(),
            mode=mode,
        )
        history = list(self._conversations.get(session_key, []))
        try:
            request_kwargs: dict[str, Any] = {
                "conversation_messages": history,
                "temperature": self.temperature,
                "max_tokens": self.max_tokens,
                "thinking_mode": self.enable_thinking,
            }
            response = None
            plan = parse_step_plan("", mode=mode)
            request_prompt = prompt
            for attempt in range(2):
                raw = self.llm(request_prompt, **request_kwargs)
                response = normalize_model_response(raw)
                plan = parse_step_plan(str(response.content or ""), mode=mode)
                if plan.parse_ok and plan.steps:
                    # Keep only valid planner turns. A truncated or
                    # protocol-invalid response must not become context for
                    # the next retry/replan.
                    self._conversations[session_key] = conversation.append_turn(
                        history,
                        user_content=request_prompt,
                        response=response,
                        max_messages=6,
                        max_chars=256 * 1024,
                    )
                    break
                if attempt == 0:
                    request_prompt = (
                        f"{prompt}\n\n"
                        "The previous candidate was rejected because it did not satisfy the "
                        f"step contract ({plan.parse_error}). Regenerate the complete path. "
                        "Every line must include GOAL, INPUT, EXPECTED_OUTPUT, and "
                        "DEPENDENCIES, and INPUT/EXPECTED_OUTPUT must be concrete. "
                        "Return only the corrected Step N lines."
                    )
        except Exception as exc:
            return {
                "status": "failed",
                "steps": [],
                "error": f"{type(exc).__name__}: {exc}",
                "mode": mode,
            }

        if not plan.parse_ok or not plan.steps:
            return {
                "status": "failed",
                "steps": [],
                "error": plan.parse_error or "planner output did not contain a valid step plan",
                "mode": mode,
                "raw_response": plan.raw_response,
            }
        return {
            "status": "success",
            "steps": [step.to_dict() for step in plan.steps],
            "step_count": len(plan.steps),
            "mode": mode,
        }

    @staticmethod
    def _session_key(problem: str, session_id: str) -> str:
        explicit = str(session_id or "").strip()
        if explicit:
            return explicit
        return hashlib.sha256(problem.encode("utf-8")).hexdigest()


def _parse_json_or_text(value: str) -> Any:
    text = str(value or "").strip()
    if not text:
        return {}
    try:
        return json.loads(text)
    except (TypeError, ValueError):
        return text


def _parse_json_list(value: str) -> list[Any]:
    parsed = _parse_json_or_text(value)
    if isinstance(parsed, list):
        return parsed
    return [parsed] if parsed else []


__all__ = ["StepPlannerTool"]
