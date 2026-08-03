from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.planning import (
    STEP_PLANNER_SYSTEM_PROMPT,
    StepPlanningLLM,
    parse_step_plan,
)


PLAN_RESPONSE = """
[[PLAN_BEGIN]]
[[STEP_BEGIN]]
STEP_ID: step_1
GOAL: Establish the counting model
INPUT: Ten labeled students and a committee of three
EXPECTED_OUTPUT: the explicit expression C(10,3)
DEPENDENCIES: none
[[STEP_END]]
[[STEP_BEGIN]]
STEP_ID: step_2
GOAL: Evaluate the counting expression
INPUT: The expression obtained in step_1
EXPECTED_OUTPUT: the integer 120
DEPENDENCIES: step_1
[[STEP_END]]
[[PLAN_END]]
"""


def test_parse_step_plan_marker_protocol() -> None:
    plan = parse_step_plan(PLAN_RESPONSE)

    assert plan.parse_ok is True
    assert [step.step_id for step in plan.steps] == ["step_1", "step_2"]
    assert plan.steps[1].dependencies == ["step_1"]
    assert plan.steps[0].status == "pending"


def test_parser_rejects_unstructured_model_output() -> None:
    plan = parse_step_plan("I will solve the whole problem now.")

    assert plan.parse_ok is False
    assert plan.parse_error == "plan_markers_missing"


def test_parse_compact_step_protocol() -> None:
    plan = parse_step_plan(
        "Step 1：GOAL: 识别题目中的组合结构 | INPUT: n=10 个对象 | "
        "EXPECTED_OUTPUT: 组合计数表达式 | DEPENDENCIES: none\n"
        ".......\n"
        "Step 2: GOAL: 建立计数模型 | INPUT: step_1 的表达式 | "
        "EXPECTED_OUTPUT: 整数计数值 | DEPENDENCIES: step_1"
    )

    assert plan.parse_ok is True
    assert plan.steps[0].goal == "识别题目中的组合结构"
    assert plan.steps[1].dependencies == ["step_1"]


def test_planner_only_builds_request_and_parses_response() -> None:
    captured = {}

    def fake_llm(prompt: str, **kwargs):
        captured["prompt"] = prompt
        captured["kwargs"] = kwargs
        return SimpleNamespace(content=PLAN_RESPONSE)

    planner = StepPlanningLLM(fake_llm, max_tokens=1024)
    result = planner(
        problem="Choose a committee.",
        problem_spec={"target": "count"},
        completed_steps=[{"step_id": "old", "result": "known fact"}],
        failed_steps=[{"step_id": "bad", "error": "tool timeout"}],
        replan_reason="the previous route was blocked",
        mode="replan",
    )

    assert result.parse_ok is True
    assert "known fact" in captured["prompt"]
    assert "tool timeout" in captured["prompt"]
    assert captured["kwargs"] == {
        "temperature": 0.0,
        "max_tokens": 1024,
        "thinking_mode": False,
    }
    assert "不得输出其他内容" in STEP_PLANNER_SYSTEM_PROMPT


def test_planner_has_no_step_count_limit() -> None:
    assert "Maximum new steps" not in STEP_PLANNER_SYSTEM_PROMPT
