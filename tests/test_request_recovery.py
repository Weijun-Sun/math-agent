from __future__ import annotations

from types import SimpleNamespace

from llm_client import classify_error
from math_agent.agent_algorithms.openai_math.verification_panel import run_verification_panel
from math_agent.schemas.model_response_adapter import ModelResponse
from math_agent.math_tools.discrete_mathematics.discrete_tools import graph_spanning_tree_count


def _response(status: str) -> ModelResponse:
    return ModelResponse(
        content=(
            "[[REVIEW_STATUS_BEGIN]]\n"
            f"{status}\n"
            "[[REVIEW_STATUS_END]]\n"
            "[[REVIEW_ISSUES_BEGIN]]\n\n[[REVIEW_ISSUES_END]]"
        ),
        finish_reason="stop",
    )


class _RetryOnlyFailedReviewer:
    def __init__(self) -> None:
        self.config = SimpleNamespace(
            enable_adversarial_verifier=True,
            enable_verification_arbitrator=False,
            positive_reviewer_max_tokens=256,
            adversarial_checker_max_tokens=256,
            verification_arbitrator_max_tokens=256,
        )
        self.calls: list[str] = []

    def openai_positive_reviewer_agent(self, prompt: str, **kwargs):
        self.calls.append("positive")
        return _response("passed")

    def openai_adversarial_checker_agent(self, prompt: str, **kwargs):
        self.calls.append("adversarial")
        if self.calls.count("adversarial") == 1:
            raise RuntimeError("-20048 request too frequent")
        return _response("no_flaw")


def test_rate_limit_is_not_a_math_error() -> None:
    assert classify_error(RuntimeError("provider error -20048 request too frequent")) == "rate_limit"


def test_panel_retries_only_the_failed_reviewer() -> None:
    agent = _RetryOnlyFailedReviewer()
    context = {
        "P_current_step": {"id": "step_1", "goal": "count"},
        "candidate": {"artifacts": [{"content": "candidate"}]},
        "B_budget": {"reasoning_rounds": 3},
    }
    first = run_verification_panel(agent, context)
    assert first["protocol_ok"] is False
    assert first["positive"]["status"] == "passed"
    assert first["error_category"] == "rate_limit"

    context["verification_panel_state"] = first
    second = run_verification_panel(agent, context)
    assert second["status"] == "passed"
    assert agent.calls == ["positive", "adversarial", "adversarial"]


def test_matrix_tree_tool_returns_checked_exact_result() -> None:
    report = graph_spanning_tree_count(
        6,
        removed_edges=[[1, 2], [2, 3], [3, 4], [4, 5], [5, 6], [6, 1]],
    )
    assert report["spanning_tree_count"] == 75
    assert all(report["checks"].values())
