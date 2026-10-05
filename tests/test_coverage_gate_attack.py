from __future__ import annotations

from types import SimpleNamespace

import pytest

from math_agent.agent_algorithms.agents.thinking.finalizer_agent import (
    finalize_answer_node,
    format_answer_node,
)
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    after_material_coverage,
    after_reason,
)
from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.state import initial_solve_state
from math_agent.agent_algorithms.workflow import after_format_answer


def _state(**updates):
    state = initial_solve_state({})
    state.update(updates)
    return state


@pytest.mark.parametrize(
    ("finish_reason", "rounds", "coverage", "next_route"),
    [
        ("stop", 1, "", "reason"),
        ("stop", 2, "insufficient", "coverage_check"),
        ("stop", 3, "insufficient", "coverage_check"),
        ("stop", 3, "unavailable", "coverage_check"),
        ("stop", 3, "sufficient", "coverage_check"),
        ("length", 3, "insufficient", "length_postprocess"),
        ("token_limit", 3, "insufficient", "length_postprocess"),
        ("empty_response", 3, "insufficient", "reason"),
        ("", 3, "insufficient", "reason"),
        # A stale formatter decision must not change any normal route.
        ("", 3, "insufficient", "reason"),
    ],
)
def test_reason_routes_never_skip_coverage(
    finish_reason: str,
    rounds: int,
    coverage: str,
    next_route: str,
) -> None:
    state = _state(
        finish_reason=finish_reason,
        used_reasoning_rounds=rounds,
        coverage_status=coverage,
        next_decision="format_answer",
    )
    assert after_reason(None, {"solve_state": state}) == next_route


@pytest.mark.parametrize(
    ("coverage", "next_route"),
    [
        ("", "reason"),
        ("insufficient", "reason"),
        ("unavailable", "reason"),
        ("invalid", "reason"),
        ("sufficient", "format_answer"),
    ],
)
def test_coverage_result_is_the_only_normal_format_gate(
    coverage: str, next_route: str
) -> None:
    state = _state(coverage_status=coverage)
    assert after_material_coverage(None, {"solve_state": state}) == next_route


@pytest.mark.parametrize(
    "coverage",
    ["", "insufficient", "unavailable", "invalid"],
)
def test_format_and_finalize_defend_against_uncovered_state(coverage: str) -> None:
    calls = []

    class Client:
        def chat(self, **kwargs):
            calls.append(kwargs)
            return {"choices": [{"message": {"content": "<answer>bad</answer>"}}]}

    state = _state(
        problem="Find the exact value.",
        coverage_status=coverage,
        formatted_answer="stale-answer",
        answer_mode="answer_formatter",
        next_decision="format_answer",
    )
    agent = SimpleNamespace(client=Client(), config=AgentConfig())

    formatted = format_answer_node(agent, {"problem": state["problem"], "solve_state": state})
    assert formatted["solve_state"]["next_decision"] == "reason"
    assert formatted["solve_state"]["formatted_answer"] == ""
    assert not calls

    finalized = finalize_answer_node(
        None,
        {"problem": state["problem"], "solve_state": formatted["solve_state"]},
    )
    assert finalized["final_response"] == ""
    assert finalized["structured_result"]["submission_status"] == "EMPTY"


def test_after_format_answer_rejects_stale_uncovered_finalize() -> None:
    assert (
        after_format_answer(
            {"solve_state": _state(coverage_status="insufficient", formatted_answer="17")}
        )
        == "reason"
    )
    assert (
        after_format_answer(
            {"solve_state": _state(coverage_status="sufficient", formatted_answer="17")}
        )
        == "finalize"
    )


def test_deadline_is_the_only_uncovered_fallback_gate() -> None:
    state = _state(
        problem="Find the exact value.",
        coverage_status="insufficient",
        deadline_forced=True,
        force_answer_output=True,
        reasoning_messages=[{"role": "assistant", "content": "Current best candidate: 17"}],
    )
    result = format_answer_node(
        SimpleNamespace(
            client=SimpleNamespace(
                chat=lambda **kwargs: {
                    "choices": [{"message": {"content": ""}}],
                    "usage": {},
                }
            ),
            config=AgentConfig(),
        ),
        {"problem": state["problem"], "solve_state": state},
    )
    assert result["solve_state"]["answer_mode"] == "best_effort"
    finalized = finalize_answer_node(None, {"solve_state": result["solve_state"]})
    assert finalized["structured_result"]["submission_status"] == "FALLBACK"
