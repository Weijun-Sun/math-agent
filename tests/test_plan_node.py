from types import SimpleNamespace

from math_agent.agent_algorithms.openai_math.nodes.plan import plan_node
from math_agent.agent_algorithms.openai_math.reasoning.progress_context import build_message_context
from math_agent.agent_algorithms.openai_math.state import initial_solve_state, merge_solve_state
from math_agent.schemas import ParsedProblem, RouteDecision
from math_agent.schemas.model_response_adapter import ModelResponse


PLAN_RESPONSE = (
    "Step 1: GOAL: Establish the counting model | "
    "INPUT: ten labeled objects and a committee of three | "
    "EXPECTED_OUTPUT: the explicit expression C(10,3) | DEPENDENCIES: none\n"
    "Step 2: GOAL: Evaluate the resulting expression | "
    "INPUT: C(10,3)=120 | EXPECTED_OUTPUT: the integer 120 | "
    "DEPENDENCIES: step_1\n......."
)


class _PlannerAgent:
    class _Config:
        planner_max_tokens = 4096
        max_conversation_chars = 256 * 1024

    config = _Config()

    def __init__(self) -> None:
        self.requests = []

    def openai_step_planner_llm(self, prompt, **kwargs):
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
    )
    return {"problem": "Count the objects.", "solve_state": solve_state}


def test_plan_node_is_a_model_stage_without_native_tools() -> None:
    agent = _PlannerAgent()
    result = plan_node(agent, _state())
    solve_state = result["solve_state"]

    assert solve_state["plan_status"] == "success"
    assert len(solve_state["planned_steps"]) == 2
    assert solve_state["current_plan_step"]["step_id"] == "step_1"
    assert agent.requests[0]["kwargs"]["max_tokens"] == 4096
    assert agent.requests[0]["kwargs"]["thinking_mode"] is False
    assert "tools" not in agent.requests[0]["kwargs"]


def test_reasoning_context_exposes_current_step_only() -> None:
    agent = _PlannerAgent()
    state = _state()
    result = plan_node(agent, state)
    planned_state = {**state, "solve_state": result["solve_state"]}
    route = RouteDecision(**result["solve_state"]["route"])
    parsed = ParsedProblem(**result["solve_state"]["parsed"])
    context = build_message_context(
        planned_state,
        parsed=parsed,
        route=route,
        rule_context=SimpleNamespace(applicable_rules=[], forbidden_steps=[]),
        active_tools=["solve_code_agent"],
    )

    assert context["current_step"]["step_id"] == "step_1"
    assert "step_2" not in context["current_step"]
    assert "planned_steps" not in context
