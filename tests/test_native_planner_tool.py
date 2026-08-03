import json

from math_agent.agent_algorithms.openai_math.nodes.execute import (
    _commit_planner_result,
    _model_visible_result,
    _prepare_tool_requests,
)
from math_agent.agent_algorithms.openai_math.planning.planner_tool import StepPlannerTool
from math_agent.agent_algorithms.openai_math.state import initial_solve_state
from math_agent.mathmcp.tool_dispatcher import MathToolDispatcher
from math_agent.agent_algorithms.openai_math.reasoning.control_tools import control_action_from_call, control_tool_schemas
from math_agent.schemas.model_response_adapter import ModelResponse


def test_planner_is_registered_with_a_planning_only_native_contract():
    planner = StepPlannerTool(
        lambda *args, **kwargs: ModelResponse(
            content=(
                "Step 1: GOAL: Establish the counting model | INPUT: ten labeled objects | "
                "EXPECTED_OUTPUT: the explicit counting expression | DEPENDENCIES: none\n"
                "Step 2: GOAL: Compute the count | INPUT: the expression from step_1 | "
                "EXPECTED_OUTPUT: the integer count | DEPENDENCIES: step_1\n......."
            )
        )
    )
    dispatcher = MathToolDispatcher(planner_tool=planner)
    tool = dispatcher.openai_tools_for_names(["plan_solution_steps"])[0]

    assert tool["function"]["name"] == "plan_solution_steps"
    assert "does not solve" in tool["function"]["description"]
    assert "SymPy" not in tool["function"]["description"]
    assert tool["function"]["parameters"]["required"] == ["problem"]
    assert "problem" in tool["function"]["parameters"]["properties"]


def test_planner_result_becomes_the_current_plan_step():
    state = initial_solve_state({}, session_id="session")
    state, event = _commit_planner_result(
        state,
        {
            "tool_name": "plan_solution_steps",
            "status": "llm_returned",
            "result": {
                "status": "success",
                "mode": "initial",
                "steps": [
                    {
                        "step_id": "step_1",
                        "goal": "Count valid objects",
                        "input": "the finite object set",
                        "expected_output": "the integer count",
                    },
                    {
                        "step_id": "step_2",
                        "goal": "State the final count",
                        "input": "the count from step_1",
                        "expected_output": "the final integer",
                    },
                ],
            },
        },
    )

    assert state["plan_status"] == "success"
    assert state["current_plan_step"]["step_id"] == "step_1"
    assert len(state["planned_steps"]) == 2
    assert event["step_count"] == 2


def test_planner_context_is_isolated_by_problem_session():
    responses = iter([
        ModelResponse(content="Step 1: GOAL: Count the first set | INPUT: set A | EXPECTED_OUTPUT: integer count | DEPENDENCIES: none\n......."),
        ModelResponse(content="Step 1: GOAL: Count the second set | INPUT: set B | EXPECTED_OUTPUT: integer count | DEPENDENCIES: none\n......."),
    ])
    planner = StepPlannerTool(lambda *args, **kwargs: next(responses))
    first = planner.plan_solution_steps(problem="Problem A", session_id="A")
    second = planner.plan_solution_steps(problem="Problem B", session_id="B")

    assert first["status"] == "success"
    assert second["status"] == "success"
    assert len(planner._conversations) == 2


def test_empty_progress_lists_keep_initial_planning_mode():
    planner = StepPlannerTool(
        lambda *args, **kwargs: ModelResponse(content="Step 1: GOAL: Identify the model | INPUT: the finite model | EXPECTED_OUTPUT: an explicit model | DEPENDENCIES: none\n.......")
    )

    result = planner.plan_solution_steps(
        problem="Problem",
        completed_steps="[]",
        failed_steps="[]",
        session_id="initial-mode",
    )

    assert result["status"] == "success"
    assert result["mode"] == "initial"


def test_planner_thinking_flag_uses_the_native_top_level_request_mode():
    captured: list[dict] = []

    def llm(*args, **kwargs):
        captured.append(kwargs)
        return ModelResponse(content="Step 1: GOAL: Identify the valid model | INPUT: the finite model | EXPECTED_OUTPUT: an explicit model | DEPENDENCIES: none\n.......")

    fast = StepPlannerTool(llm, enable_thinking=False)
    thinking = StepPlannerTool(llm, enable_thinking=True)
    fast_result = fast.plan_solution_steps(problem="Problem", session_id="fast")
    thinking_result = thinking.plan_solution_steps(problem="Problem", session_id="thinking")

    assert fast_result["status"] == "success"
    assert thinking_result["status"] == "success"
    assert captured[0]["thinking_mode"] is False
    assert captured[1]["thinking_mode"] is True


def test_failed_planner_result_is_not_cached():
    calls = {"count": 0}

    def failing(*args, **kwargs):
        calls["count"] += 1
        return ModelResponse(content="not a step plan")

    planner = StepPlannerTool(failing)
    dispatcher = MathToolDispatcher(planner_tool=planner)
    request = {
        "tool_name": "plan_solution_steps",
        "arguments": {"problem": "Problem"},
    }
    first = dispatcher.execute(request, active_tools=["plan_solution_steps"])
    second = dispatcher.execute(request, active_tools=["plan_solution_steps"])

    assert first.result["status"] == "failed"
    assert second.result["status"] == "failed"
    assert calls["count"] == 2
    assert planner._conversations == {}


def test_main_sees_only_the_current_planner_step():
    visible = _model_visible_result(
        {
            "tool_name": "plan_solution_steps",
            "status": "llm_returned",
            "result": {
                "status": "success",
                "mode": "initial",
                "steps": [
                    {"step_id": "step_1", "goal": "first"},
                    {"step_id": "step_2", "goal": "future"},
                ],
            },
        }
    )

    assert visible["result"]["current_step"]["step_id"] == "step_1"
    assert "steps" not in visible["result"]
    assert visible["result"]["step_count"] == 2


def test_mcp_injects_independent_planner_context():
    state = {
        "problem": "Original problem",
        "session_id": "session-1",
        "solve_state": {
            "parsed": {"target": "count"},
            "P_solving_steps": [{"step_id": "step_1", "result": "known"}],
            "failed_plan_steps": [],
            "repair_hint": "",
            "session_id": "session-1",
        },
    }
    prepared = _prepare_tool_requests(
        [{"id": "p1", "tool_name": "plan_solution_steps", "arguments": {"problem": "Original problem"}}],
        state,
        None,
    )
    args = prepared[0]["arguments"]

    assert '"step_id": "step_1"' in args["completed_steps"]
    assert args["session_id"] == "session-1"
    assert json.loads(args["problem_spec"])["target"] == "count"


def test_mcp_planner_context_overrides_model_placeholder():
    state = {
        "problem": "Authoritative original problem",
        "session_id": "session-2",
        "solve_state": {
            "parsed": {},
            "P_solving_steps": [],
            "failed_plan_steps": [],
            "repair_hint": "",
            "session_id": "session-2",
        },
    }
    prepared = _prepare_tool_requests(
        [{"id": "p2", "tool_name": "plan_solution_steps", "arguments": {"problem": "wrong"}}],
        state,
        None,
    )

    assert prepared[0]["arguments"]["problem"] == "Authoritative original problem"


def test_submit_step_result_is_a_structured_control_action():
    schema = control_tool_schemas(["submit_step_result"])[0]
    action = control_action_from_call(
        "submit_step_result",
        {"step_id": "step_1", "result": "local conclusion", "status": "success"},
    )

    assert schema["function"]["parameters"]["required"] == ["step_id", "result", "status"]
    assert action["action"] == "submit_step_result"
    assert action["step_result"]["status"] == "success"
