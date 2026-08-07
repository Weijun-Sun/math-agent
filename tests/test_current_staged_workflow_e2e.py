from __future__ import annotations

import json

from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.solver import OpenAIMathSolver


class _CurrentStagedClient:
    """Offline client matching the current graph-node planner contract."""

    def __init__(self) -> None:
        self.step_calls = 0
        self.tool_sets: list[list[str]] = []

    def chat(self, messages, tools=None, **kwargs):
        del kwargs
        tools = tools or []
        names = [item.get("function", {}).get("name") for item in tools]
        if names:
            self.tool_sets.append(names)
        last = messages[-1]

        if last.get("role") == "assistant":
            return self._response(
                "[[TYPE_BEGIN]]\ndiscrete mathematics\n[[TYPE_END]]\n"
                "[[SUBFIELD_CANDIDATES_BEGIN]]\ncombinatorics\n[[SUBFIELD_CANDIDATES_END]]\n"
                "[[VARIABLES_BEGIN]]\nn\n[[VARIABLES_END]]\n"
                "[[CONDITIONS_BEGIN]]\nn is positive\n[[CONDITIONS_END]]\n"
                "[[HARD_CONSTRAINTS_BEGIN]]\nall stated conditions\n[[HARD_CONSTRAINTS_END]]\n"
                "[[TARGET_BEGIN]]\ncompute the answer\n[[TARGET_END]]\n"
                "[[DOMAIN_BEGIN]]\ninteger\n[[DOMAIN_END]]\n"
                "[[ANSWER_TYPE_BEGIN]]\nnumber\n[[ANSWER_TYPE_END]]"
            )

        if not tools and "Create a staged plan" in str(last.get("content") or ""):
            return self._response(
                "[[PLAN_BEGIN]]\n"
                "[[STEP_BEGIN]]\n[[STEP_ID_BEGIN]]step_1[[STEP_ID_END]]\n"
                "[[GOAL_BEGIN]]Derive the first fact[[GOAL_END]]\n"
                "[[INPUT_BEGIN]]the bounded counting problem[[INPUT_END]]\n"
                "[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]the first fact is established[[SUCCESS_CRITERIA_END]]\n"
                "[[DEPENDENCIES_BEGIN]]none[[DEPENDENCIES_END]]\n[[STEP_END]]\n"
                "[[STEP_BEGIN]]\n[[STEP_ID_BEGIN]]step_2[[STEP_ID_END]]\n"
                "[[GOAL_BEGIN]]Derive the final value[[GOAL_END]]\n"
                "[[INPUT_BEGIN]]the first fact from step_1[[INPUT_END]]\n"
                "[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]a justified exact integer is established[[SUCCESS_CRITERIA_END]]\n"
                "[[DEPENDENCIES_BEGIN]]step_1[[DEPENDENCIES_END]]\n[[STEP_END]]\n"
                "[[PLAN_END]]"
            )

        if not tools and '"context_type": "verifier"' in str(last.get("content") or ""):
            status = "no_flaw" if "adversarial error search" in str(last.get("content") or "").lower() else "passed"
            return self._response(f'[[REVIEW_STATUS_BEGIN]]\n{status}\n[[REVIEW_STATUS_END]]\n[[REVIEW_ISSUES_BEGIN]]\n[[REVIEW_ISSUES_END]]\n[[REVIEW_HINT_BEGIN]]\n[[REVIEW_HINT_END]]')

        if not tools and '"context_type": "final_verifier"' in str(last.get("content") or ""):
            status = "no_flaw" if "adversarial error search" in str(last.get("content") or "").lower() else "passed"
            return self._response(f'[[REVIEW_STATUS_BEGIN]]\n{status}\n[[REVIEW_STATUS_END]]\n[[REVIEW_ISSUES_BEGIN]]\n[[REVIEW_ISSUES_END]]\n[[REVIEW_HINT_BEGIN]]\n[[REVIEW_HINT_END]]')

        if not tools and "[[ANSWER_BEGIN]]" in str(last.get("content") or ""):
            return self._response("[[ANSWER_BEGIN]]\n42\n[[ANSWER_END]]")

        if "submit_step_result" in names:
            self.step_calls += 1
            step_id = f"step_{self.step_calls}"
            result = "first verified fact" if step_id == "step_1" else "42"
            return self._tool_response(
                "submit_step_result",
                {"step_id": step_id, "result": result, "status": "success"},
            )

        if names == ["submit_answer"]:
            return self._tool_response("submit_answer", {"final_answer": "42"})

        raise AssertionError(f"unexpected request tool set: {names}")

    @staticmethod
    def _response(content: str):
        return {"choices": [{"message": {"content": content, "tool_calls": []}, "finish_reason": "stop"}]}

    @staticmethod
    def _tool_response(name: str, arguments: dict):
        return {
            "choices": [{
                "message": {
                    "content": None,
                    "tool_calls": [{
                        "id": f"call_{name}",
                        "type": "function",
                        "function": {"name": name, "arguments": json.dumps(arguments)},
                    }],
                },
                "finish_reason": "tool_calls",
            }]
        }


def test_current_graph_advances_on_working_facts_without_forcing_review() -> None:
    client = _CurrentStagedClient()
    solver = OpenAIMathSolver(
        client,
            AgentConfig(
                enable_plan_critic=False,
                enable_answer_formatter=False,
            enable_fallback_reason=False,
            enable_recover=False,
            max_reasoning_rounds=3,
        ),
    )
    problem = "A bounded counting problem. " + ("Keep the statement explicit. " * 60)
    result = solver.solve(problem, {"idx": 0, "session_id": "current-staged-e2e"})

    assert result["final_response"] == "42"
    events = [item["event_type"] for item in result["event_log"]]
    assert "plan_created" in events
    assert events.count("plan_step_committed") == 2
    assert events.count("step_verification_passed") == 2
    assert "step_verification_uncertain" not in events
    assert "integration_completed" in events
    assert all("submit_answer" not in names for names in client.tool_sets)
    assert result["solve_state"]["plan_state"]["steps"]["step_1"]["status"] == "completed"
    assert result["solve_state"]["plan_state"]["steps"]["step_2"]["status"] == "completed"
    assert len(result["solve_state"]["fact_ledger"]) == 2
    assert result["solve_state"]["working_fact_ledger"] == {}


def test_terminal_candidate_is_reformatted_only_at_final_submission() -> None:
    solver = OpenAIMathSolver(
        _CurrentStagedClient(),
            AgentConfig(
                enable_plan_critic=False,
                enable_answer_formatter=True,
            enable_fallback_reason=False,
            enable_recover=False,
            max_reasoning_rounds=3,
        ),
    )
    problem = "A bounded counting problem. " + ("Keep the statement explicit. " * 60)
    result = solver.solve(problem, {"idx": 0, "session_id": "current-staged-formatter"})

    assert result["final_response"] == "42"
    events = [item["event_type"] for item in result["event_log"]]
    assert "integration_completed" in events
    assert events.count("answer_formatted") == 1
    assert result["solve_state"]["answer_formatter_calls_used"] == 1


def test_formatter_protocol_failure_preserves_original_terminal_candidate() -> None:
    class _BrokenFormatterClient(_CurrentStagedClient):
        def chat(self, messages, tools=None, **kwargs):
            last = messages[-1]
            if not (tools or []) and "[[ANSWER_BEGIN]]" in str(last.get("content") or ""):
                return self._response("formatter response without required markers")
            return super().chat(messages, tools=tools, **kwargs)

    solver = OpenAIMathSolver(
        _BrokenFormatterClient(),
        AgentConfig(
            enable_plan_critic=False,
            enable_answer_formatter=True,
            enable_fallback_reason=False,
            enable_recover=False,
            max_reasoning_rounds=3,
        ),
    )
    problem = "A bounded counting problem. " + ("Keep the statement explicit. " * 60)
    result = solver.solve(problem, {"idx": 0, "session_id": "formatter-failure-fallback"})

    assert result["final_response"] == "42"
    formatted = result["solve_state"]["compiled_candidates"][0]
    assert formatted["answer_formatter_attempted"] is True
    assert formatted["answer_formatter_used"] is False
    assert formatted["answer_formatter_error"]
