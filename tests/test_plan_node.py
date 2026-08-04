from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.nodes.plan import plan_node
from math_agent.agent_algorithms.openai_math.nodes.select_step import select_step_node
from math_agent.agent_algorithms.openai_math.reasoning.progress_context import build_executor_context
from math_agent.agent_algorithms.openai_math.state import initial_solve_state, merge_solve_state
from math_agent.schemas import ParsedProblem, RouteDecision
from math_agent.schemas.model_response_adapter import ModelResponse


PLAN_RESPONSE = (
    "[[PLAN_BEGIN]]\n"
    "[[STEP_BEGIN]]\n[[STEP_ID_BEGIN]]step_1[[STEP_ID_END]]\n"
    "[[GOAL_BEGIN]]Establish the counting model[[GOAL_END]]\n"
    "[[INPUT_BEGIN]]ten labeled objects and a committee of three[[INPUT_END]]\n"
    "[[EXPECTED_OUTPUT_BEGIN]]the explicit expression C(10,3)[[EXPECTED_OUTPUT_END]]\n"
    "[[DEPENDENCIES_BEGIN]]none[[DEPENDENCIES_END]]\n[[STEP_END]]\n"
    "[[STEP_BEGIN]]\n[[STEP_ID_BEGIN]]step_2[[STEP_ID_END]]\n"
    "[[GOAL_BEGIN]]Evaluate the resulting expression[[GOAL_END]]\n"
    "[[INPUT_BEGIN]]C(10,3)=120[[INPUT_END]]\n"
    "[[EXPECTED_OUTPUT_BEGIN]]the integer 120[[EXPECTED_OUTPUT_END]]\n"
    "[[DEPENDENCIES_BEGIN]]step_1[[DEPENDENCIES_END]]\n[[STEP_END]]\n"
    "[[PLAN_END]]"
)


class _PlannerAgent:
    class _Config:
        planner_temperature = 0.0
        planner_max_tokens = 4096
        planner_thinking_mode = False
        max_conversation_chars = 256 * 1024

    config = _Config()

    def __init__(self) -> None:
        self.requests = []

    def openai_planner_llm(self, prompt, **kwargs):
        self.requests.append({"prompt": prompt, "kwargs": kwargs})
        return ModelResponse(content=PLAN_RESPONSE, finish_reason="stop")


def _state() -> dict:
    parsed = ParsedProblem(
        problem_type="discrete_mathematics",
        subfield_candidates=["combinatorics"],
        variables=["n"],
        conditions=["n >= 2"],
        target="count",
        domain="integer",
        answer_type="number",
    )
    route = RouteDecision(
        subject="discrete_mathematics",
        subfield="combinatorics",
        methods=["inclusion_exclusion"],
        fallback_methods=[],
        rules=["combinatorics_counting"],
        tools=["solve_code_agent"],
    )
    solve_state = initial_solve_state({}, session_id="test")
    solve_state = merge_solve_state(
        solve_state,
        problem="Count the objects.",
        parsed=parsed.__dict__,
        route=route.__dict__,
        active_tools=["solve_code_agent"],
        planning_requested=True,
    )
    return {"problem": "Count the objects.", "solve_state": solve_state}


def test_plan_node_is_a_model_stage_without_native_tools() -> None:
    agent = _PlannerAgent()
    result = plan_node(agent, _state())
    solve_state = result["solve_state"]

    assert solve_state["plan_status"] == "success"
    assert list(solve_state["plan_state"]["steps"]) == ["step_1", "step_2"]
    assert agent.requests[0]["kwargs"]["max_tokens"] == 4096
    assert agent.requests[0]["kwargs"]["thinking_mode"] is False
    assert "tools" not in agent.requests[0]["kwargs"]
    assert "Step N line protocol" in agent.requests[0]["prompt"]
    assert "GOAL, INPUT, EXPECTED_OUTPUT" in agent.requests[0]["prompt"]
    assert "Step N text protocol" not in agent.requests[0]["prompt"]


def test_reasoning_context_exposes_current_step_only() -> None:
    agent = _PlannerAgent()
    state = _state()
    result = plan_node(agent, state)
    selected = select_step_node(None, {**state, "solve_state": result["solve_state"]})
    context = build_executor_context(
        {**state, "solve_state": selected["solve_state"]},
        active_tools=["solve_code_agent"],
    )

    assert context["P_current_step"]["id"] == "step_1"
    assert context["P_current_step"]["goal"] == "Establish the counting model"
    assert "step_2" not in str(context["P_current_step"])
