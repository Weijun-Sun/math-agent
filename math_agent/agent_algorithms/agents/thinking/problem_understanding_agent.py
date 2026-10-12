"""Build a competition problem representation with two isolated requests."""

from __future__ import annotations

from collections.abc import Mapping
from contextlib import nullcontext
import time
from typing import Any

from math_agent.agent_algorithms.agents.model_response import ModelResponse, normalize_model_response
from math_agent.agent_algorithms.state import emit_runtime_event
from .initial_reasoning_agent import INITIAL_REASONING_FOLLOWUP, build_initial_reasoning_messages


class ProblemUnderstandingDeadlineReached(RuntimeError):
    """The understanding stage cannot admit another request."""


class ProblemUnderstandingTimeout(TimeoutError):
    """Discard understanding and let the Reasoner solve from the problem."""


class ProblemUnderstandingAgent:
    """Identify the target, constraints and structure without solving the problem."""

    def __init__(self, client: Any, config: Any) -> None:
        self.client = client
        self.config = config

    def understand(
        self,
        problem: str,
        *,
        skill_context: str = "",
        deadline_at: float | None = None,
    ) -> tuple[ModelResponse, list[dict[str, Any]], list[dict[str, Any]]]:
        started = time.monotonic()
        timeout = max(0.1, float(getattr(
            self.config, "problem_understanding_timeout_seconds", 150.0,
        )))
        understanding_deadline = started + timeout
        if deadline_at:
            understanding_deadline = min(understanding_deadline, float(deadline_at))
        messages = build_initial_reasoning_messages(problem, skill_context)
        if deadline_at and time.monotonic() >= float(deadline_at):
            raise ProblemUnderstandingDeadlineReached()
        kwargs = {
            "messages": [dict(item) for item in messages],
            "temperature": float(self.config.reasoner_temperature),
            "max_tokens": max(1, int(self.config.reasoner_first_round_max_tokens)),
            "thinking_mode": True,
            "request_label": "reasoner_round_1",
        }
        first_raw = self._chat(kwargs, understanding_deadline)
        first = normalize_model_response(first_raw)
        stages = [{
            "max_tokens": kwargs["max_tokens"],
            "finish_reason": first.finish_reason,
            "usage": dict(first.usage),
        }]
        emit_runtime_event("initial_understanding_first_response", stages[0])
        messages.append({"role": "assistant", "content": _draft_text(first_raw, first)})
        messages.append({"role": "user", "content": INITIAL_REASONING_FOLLOWUP})
        if deadline_at and time.monotonic() >= float(deadline_at):
            raise ProblemUnderstandingDeadlineReached()
        kwargs.update(
            messages=[dict(item) for item in messages],
            max_tokens=max(1, int(self.config.reasoner_initial_followup_max_tokens)),
            request_label="reasoner_round_1_followup",
        )
        second_raw = self._chat(kwargs, understanding_deadline)
        second = normalize_model_response(second_raw)
        if second.was_truncated and not str(second.content or "").strip():
            second.content = _draft_text(second_raw, second)
        stages.append({
            "max_tokens": kwargs["max_tokens"],
            "finish_reason": second.finish_reason,
            "usage": dict(second.usage),
        })
        second.usage = {
            key: int(first.usage.get(key, 0)) + int(second.usage.get(key, 0))
            for key in first.usage.keys() | second.usage.keys()
        }
        return second, messages, stages

    def _chat(self, kwargs: dict[str, Any], deadline: float) -> Any:
        remaining = deadline - time.monotonic()
        if remaining <= 0:
            raise ProblemUnderstandingTimeout("Problem understanding time limit reached.")
        timeout = min(remaining, max(0.1, float(self.config.reasoner_request_timeout_seconds)))
        scope = getattr(self.client, "isolated_request_scope", None)
        if not callable(scope):
            scope = getattr(self.client, "request_scope", None)
        guard = (
            scope(deadline=min(deadline, time.monotonic() + timeout), timeout_seconds=timeout)
            if callable(scope) else nullcontext()
        )
        try:
            with guard:
                response = self.client.chat(**kwargs)
        except Exception as exc:
            if (
                isinstance(exc, TimeoutError)
                or getattr(exc, "error_category", "") == "timeout"
                or type(exc).__name__ == "APITimeoutError"
            ):
                error = ProblemUnderstandingTimeout(str(exc))
                error.pending_request = bool(getattr(exc, "pending_request", False))
                raise error from exc
            raise
        if time.monotonic() >= deadline:
            raise ProblemUnderstandingTimeout("Late problem understanding reply discarded.")
        return response


def _draft_text(raw: Any, response: ModelResponse) -> str:
    def value(obj: Any, key: str) -> Any:
        return obj.get(key) if isinstance(obj, Mapping) else getattr(obj, key, None)

    choices = value(raw, "choices") or []
    message = value(choices[0], "message") if choices else None
    reasoning = str(value(message, "reasoning_content") or "")
    return "\n".join(part for part in (reasoning, str(response.content or "")) if part)
