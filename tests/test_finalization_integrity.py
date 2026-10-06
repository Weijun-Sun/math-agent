from __future__ import annotations

from types import SimpleNamespace

from math_agent.agent_algorithms.agents.thinking.finalizer_agent import (
    finalize_answer_node,
    format_answer_node,
)
from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.state import initial_solve_state


def test_verified_formatted_answer_is_solved_without_second_state_copy() -> None:
    state = initial_solve_state({})
    state.update(
        {
            "problem": "Find the exact value.",
            "formatted_answer": "42",
            "answer_mode": "answer_formatter",
            "coverage_status": "sufficient",
            "macro_state": {
                "working_conclusions": ["The answer was verified as 42."],
                "candidate_answer": "42",
                "failed_routes": [],
                "unfinished": [],
                "core_bottleneck": "NONE",
                "candidate_strategies": [],
            },
        }
    )

    result = finalize_answer_node(
        None, {"problem": state["problem"], "solve_state": state}
    )

    assert result["final_response"] == "42"
    assert result["structured_result"]["submission_status"] == "SOLVED"
    assert result["solve_state"]["macro_state"] == state["macro_state"]
    assert "process_state" not in result["solve_state"]


def test_deadline_formatter_uses_existing_candidate_as_fallback() -> None:
    state = initial_solve_state({})
    state.update(
        {
            "problem": "Find the exact value.",
            "force_answer_output": True,
            "deadline_forced": True,
            "reasoning_messages": [
                {"role": "assistant", "content": "Current best candidate answer: 17"}
            ],
        }
    )

    class _FailingClient:
        def chat(self, **kwargs):
            raise TimeoutError("formatter timeout")

    result = format_answer_node(
        SimpleNamespace(client=_FailingClient(), config=AgentConfig()),
        {"problem": state["problem"], "solve_state": state},
    )

    assert result["solve_state"]["formatted_answer"] == "17"
    assert result["solve_state"]["answer_mode"] == "best_effort"


def test_deadline_formatter_uses_macro_candidate_when_messages_have_none() -> None:
    state = initial_solve_state({})
    state.update(
        {
            "problem": "Find the exact value.",
            "force_answer_output": True,
            "deadline_forced": True,
            "reasoning_messages": [],
            "macro_state": {"candidate_answer": r"\boxed{23}"},
        }
    )

    class _FailingClient:
        def chat(self, **kwargs):
            raise TimeoutError("formatter timeout")

    result = format_answer_node(
        SimpleNamespace(client=_FailingClient(), config=AgentConfig()),
        {"problem": state["problem"], "solve_state": state},
    )

    assert result["solve_state"]["formatted_answer"] == r"\boxed{23}"
    assert result["solve_state"]["answer_mode"] == "best_effort"


def test_deadline_formatter_answer_is_still_labeled_fallback() -> None:
    state = initial_solve_state({})
    state.update(
        {
            "problem": "Find the exact value.",
            "force_answer_output": True,
            "deadline_forced": True,
        }
    )

    class _FormatterClient:
        def chat(self, **kwargs):
            return {
                "choices": [
                    {
                        "message": {"content": "<answer>0</answer>"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {},
            }

    formatted = format_answer_node(
        SimpleNamespace(client=_FormatterClient(), config=AgentConfig()),
        {"problem": state["problem"], "solve_state": state},
    )
    result = finalize_answer_node(
        None,
        {"problem": state["problem"], "solve_state": formatted["solve_state"]},
    )

    assert result["final_response"] == "0"
    assert result["structured_result"]["submission_status"] == "FALLBACK"
    assert result["structured_result"]["answer_mode"] == "best_effort"


def test_insufficient_coverage_cannot_be_labeled_solved() -> None:
    state = initial_solve_state({})
    state.update(
        {
            "problem": "Find all possible values.",
            "coverage_status": "insufficient",
            "latest_coverage_check": {
                "coverage_status": "insufficient",
                "missing": "exclude other cases",
            },
        }
    )

    class _FormatterClient:
        def chat(self, **kwargs):
            return {
                "choices": [
                    {
                        "message": {"content": "<answer>2026</answer>"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {},
            }

    formatted = format_answer_node(
        SimpleNamespace(client=_FormatterClient(), config=AgentConfig()),
        {"problem": state["problem"], "solve_state": state},
    )
    result = finalize_answer_node(
        None,
        {"problem": state["problem"], "solve_state": formatted["solve_state"]},
    )

    assert formatted["solve_state"]["formatted_answer"] == ""
    assert formatted["solve_state"]["next_decision"] == "reason"
    assert result["final_response"] == ""
    assert result["structured_result"]["submission_status"] == "EMPTY"
    assert result["structured_result"]["blockers"] == ["coverage_not_sufficient"]


def test_best_effort_answer_is_labeled_fallback() -> None:
    state = initial_solve_state({})
    state.update(
        {
            "problem": "Find the exact value.",
            "formatted_answer": "17",
            "answer_mode": "best_effort",
            "force_answer_output": True,
            "deadline_forced": True,
        }
    )

    result = finalize_answer_node(
        None, {"problem": state["problem"], "solve_state": state}
    )

    assert result["final_response"] == "17"
    assert result["structured_result"]["submission_status"] == "FALLBACK"
    assert result["structured_result"]["answer_mode"] == "best_effort"
