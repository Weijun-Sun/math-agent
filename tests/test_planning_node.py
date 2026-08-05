from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.nodes.plan import plan_node
from math_agent.agent_algorithms.openai_math.state import initial_solve_state


PLAN = """
[[PLAN_BEGIN]]
[[STEP_BEGIN]]
[[STEP_ID_BEGIN]]step_1[[STEP_ID_END]]
[[GOAL_BEGIN]]Establish the valid counting model[[GOAL_END]]
[[INPUT_BEGIN]]ten labeled objects[[INPUT_END]]
[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]a justified counting expression is established[[SUCCESS_CRITERIA_END]]
[[DEPENDENCIES_BEGIN]]none[[DEPENDENCIES_END]]
[[STEP_END]]
[[STEP_BEGIN]]
[[STEP_ID_BEGIN]]step_2[[STEP_ID_END]]
[[GOAL_BEGIN]]Evaluate the resulting finite count[[GOAL_END]]
[[INPUT_BEGIN]]the expression from step_1[[INPUT_END]]
[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]a justified exact integer count is established[[SUCCESS_CRITERIA_END]]
[[DEPENDENCIES_BEGIN]]step_1[[DEPENDENCIES_END]]
[[STEP_END]]
[[PLAN_END]]
"""


def _state() -> dict:
    solve_state = initial_solve_state({}, session_id="test")
    solve_state.update(
        {
            "planning_requested": True,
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
        config=SimpleNamespace(
            planner_temperature=0.0,
            planner_max_tokens=4096,
            planner_thinking_mode=False,
            max_conversation_chars=256 * 1024,
        ),
        openai_planner_llm=planner,
    )
    result = plan_node(agent, _state())
    solve_state = result["solve_state"]

    assert solve_state["plan_status"] == "success"
    assert list(solve_state["plan_state"]["steps"]) == ["step_1", "step_2"]
    assert "discrete mathematics" in captured["prompt"]
    assert captured["history"] is None
    assert captured["thinking_mode"] is False
    assert result["trace"][0]["event_type"] == "plan_created"


def test_planning_failure_degrades_to_existing_reasoning_path() -> None:
    def planner(prompt, **kwargs):
        raise RuntimeError("planner unavailable")

    agent = SimpleNamespace(
        config=SimpleNamespace(
            planner_temperature=0.0,
            planner_max_tokens=4096,
            planner_thinking_mode=False,
            max_conversation_chars=256 * 1024,
        ),
        openai_planner_llm=planner,
    )
    result = plan_node(agent, _state())
    solve_state = result["solve_state"]

    assert solve_state["plan_status"] == "fallback"
    assert list(solve_state["plan_state"]["steps"]) == ["step_1"]
    assert "RuntimeError" in solve_state["planning_diagnostics"]["parse_error"]
    assert result["trace"][0]["event_type"] == "plan_created"
