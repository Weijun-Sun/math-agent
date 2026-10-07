from __future__ import annotations

from dataclasses import replace

import pytest

from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.state import reasoning_deadline_at
from user_agent import _build_initial_state


def test_answer_formatter_reserve_and_safety_buffer_fit_inside_item_budget() -> None:
    config = replace(
        AgentConfig(),
        problem_timeout_seconds=1200.0,
        reasoning_soft_deadline_seconds=1080.0,
        answer_finalization_deadline_seconds=1080.0,
        answer_formatter_reserve_seconds=240.0,
        reasoning_deadline_safety_buffer_seconds=45.0,
    )

    state = _build_initial_state("P", {"idx": 1}, config)
    solve_state = state["solve_state"]
    allotted = reasoning_deadline_at(solve_state) - solve_state["reasoning_started_at"]

    assert allotted == pytest.approx(915.0)
    assert allotted + config.reasoning_deadline_safety_buffer_seconds < config.problem_timeout_seconds
