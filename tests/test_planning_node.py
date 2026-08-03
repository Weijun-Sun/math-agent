from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.nodes.plan import plan_node
from math_agent.agent_algorithms.openai_math.state import initial_solve_state


PLAN = """
Step 1: GOAL: Establish the valid counting model | INPUT: ten labeled objects | EXPECTED_OUTPUT: the explicit counting expression | DEPENDENCIES: none
Step 2: GOAL: Evaluate the resulting finite count | INPUT: the expression from step_1 | EXPECTED_OUTPUT: the integer count | DEPENDENCIES: step_1
.......
"""


def _state() -> dict:
    solve_state = initial_solve_state({}, session_id="test")
    solve_state.update(
        {
            "parsed": {
                "problem_type": "discrete mathematics",
                "subfield_candidates": ["combinatorics"],
                "target": "count",
                "domain": "integer",
                "answer_type": "number",
            },
            "route": {
                "subject": "discrete mathematics",
                "subfield": "combinatorics",
                "methods": ["inclusion-exclusion"],
                "rules": ["counting"],
                "tools": ["solve_code_agent"],
            },
        }
    )
    return {"problem": "Count valid objects.", "solve_state": solve_state}


def test_planning_is_a_workflow_node_after_route() -> None:
    captured = {}

    def planner(prompt, **kwargs):
        captured["prompt"] = prompt
        captured["history"] = kwargs.get("conversation_messages")
        captured["thinking_mode"] = kwargs.get("thinking_mode")
        return SimpleNamespace(content=PLAN)

    agent = SimpleNamespace(
        config=SimpleNamespace(planner_max_tokens=4096, max_conversation_chars=256 * 1024),
        openai_step_planner_llm=planner,
    )
    result = plan_node(agent, _state())
    solve_state = result["solve_state"]

    assert solve_state["plan_status"] == "success"
    assert solve_state["current_plan_step"]["step_id"] == "step_1"
    assert len(solve_state["planned_steps"]) == 2
    assert '"subject": "discrete mathematics"' in captured["prompt"]
    assert captured["history"] == []
    assert captured["thinking_mode"] is False
    assert result["trace"][0]["event_type"] == "solving_plan_generated"


def test_planning_failure_degrades_to_existing_reasoning_path() -> None:
    def planner(prompt, **kwargs):
        raise RuntimeError("planner unavailable")

    agent = SimpleNamespace(
        config=SimpleNamespace(planner_max_tokens=4096, max_conversation_chars=256 * 1024),
        openai_step_planner_llm=planner,
    )
    result = plan_node(agent, _state())
    solve_state = result["solve_state"]

    assert solve_state["plan_status"] == "failed"
    assert solve_state["planned_steps"] == []
    assert solve_state["current_plan_step"] == {}
    assert "RuntimeError" in solve_state["plan_parse_error"]
    assert result["trace"][0]["event_type"] == "solving_plan_failed"
