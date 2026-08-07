from __future__ import annotations

import json

from math_agent.agent_algorithms.openai_math.config import AgentConfig
from math_agent.agent_algorithms.openai_math.solver import OpenAIMathSolver


class _PlannerAndReasoningClient:
    """Deterministic native-response client for the planned loop contract."""

    def __init__(self) -> None:
        self.step_calls = 0
        self.reason_prompts: list[str] = []

    def chat(
        self,
        messages,
        temperature=0.0,
        max_tokens=0,
        model=None,
        n=None,
        tools=None,
        tool_choice=None,
        top_p=None,
        stream=None,
        thinking_mode=None,
        extra_body=None,
    ):
        del temperature, max_tokens, model, n, top_p, stream, thinking_mode, extra_body
        tools = tools or []
        names = [item.get("function", {}).get("name") for item in tools]

        # The extractor request contains the prefilled marker assistant turn.
        if not tools and messages and messages[-1].get("role") == "assistant":
            content = (
                "[[TYPE_BEGIN]]\ndiscrete mathematics\n[[TYPE_END]]\n"
                "[[SUBFIELD_CANDIDATES_BEGIN]]\ncombinatorics\n[[SUBFIELD_CANDIDATES_END]]\n"
                "[[VARIABLES_BEGIN]]\nn\n[[VARIABLES_END]]\n"
                "[[CONDITIONS_BEGIN]]\nn is positive\n[[CONDITIONS_END]]\n"
                "[[HARD_CONSTRAINTS_BEGIN]]\nall stated conditions\n[[HARD_CONSTRAINTS_END]]\n"
                "[[TARGET_BEGIN]]\nminimum n\n[[TARGET_END]]\n"
                "[[DOMAIN_BEGIN]]\ninteger\n[[DOMAIN_END]]\n"
                "[[ANSWER_TYPE_BEGIN]]\nnumber\n[[ANSWER_TYPE_END]]"
            )
            return {"choices": [{"message": {"content": content, "tool_calls": []}, "finish_reason": "stop"}]}

        # The nested planner has its own request without native tools.
        if not tools and '"context_type": "final_verifier"' in str(messages[-1].get("content") or ""):
            status = "no_flaw" if "adversarial error search" in str(messages[-1].get("content") or "").lower() else "passed"
            return {"choices": [{"message": {"content": f'[[REVIEW_STATUS_BEGIN]]\n{status}\n[[REVIEW_STATUS_END]]\n[[REVIEW_ISSUES_BEGIN]]\n[[REVIEW_ISSUES_END]]\n[[REVIEW_HINT_BEGIN]]\n[[REVIEW_HINT_END]]', "tool_calls": []}, "finish_reason": "stop"}]}

        if not tools and '"context_type": "verifier"' in str(messages[-1].get("content") or ""):
            if "adversarial error search" in str(messages[-1].get("content") or "").lower():
                status = "no_flaw"
            else:
                status = "passed"
            return {"choices": [{"message": {"content": f'[[REVIEW_STATUS_BEGIN]]\n{status}\n[[REVIEW_STATUS_END]]\n[[REVIEW_ISSUES_BEGIN]]\n[[REVIEW_ISSUES_END]]\n[[REVIEW_HINT_BEGIN]]\n[[REVIEW_HINT_END]]', "tool_calls": []}, "finish_reason": "stop"}]}

        if not tools and "Organize the candidate result for one local solving step" in str(messages[-1].get("content") or ""):
            content = str(messages[-1].get("content") or "")
            candidate = "42" if "42" in content else "durable conclusion 1"
            return {"choices": [{"message": {"content": f"[[ANSWER_BEGIN]]\n{candidate}\n[[ANSWER_END]]", "tool_calls": []}, "finish_reason": "stop"}]}

        if not tools:
            content = (
                "[[PLAN_BEGIN]]\n"
                "[[STEP_BEGIN]]\n[[STEP_ID_BEGIN]]step_1[[STEP_ID_END]]\n"
                "[[GOAL_BEGIN]]Compute the first bounded counting expression[[GOAL_END]]\n"
                "[[INPUT_BEGIN]]the bounded counting problem[[INPUT_END]]\n"
                "[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]a justified first counting expression is established[[SUCCESS_CRITERIA_END]]\n"
                "[[DEPENDENCIES_BEGIN]]none[[DEPENDENCIES_END]]\n[[STEP_END]]\n"
                "[[STEP_BEGIN]]\n[[STEP_ID_BEGIN]]step_2[[STEP_ID_END]]\n"
                "[[GOAL_BEGIN]]Evaluate the exact final count[[GOAL_END]]\n"
                "[[INPUT_BEGIN]]the expression recorded in step_1[[INPUT_END]]\n"
                "[[EXPECTED_OUTPUT_BEGIN]]a proof or exact mathematical expression[[EXPECTED_OUTPUT_END]][[SUCCESS_CRITERIA_BEGIN]]a justified exact integer is established[[SUCCESS_CRITERIA_END]]\n"
                "[[DEPENDENCIES_BEGIN]]step_1[[DEPENDENCIES_END]]\n[[STEP_END]]\n"
                "[[PLAN_END]]"
            )
            return {"choices": [{"message": {"content": content, "tool_calls": []}, "finish_reason": "stop"}]}

        self.reason_prompts.append(str(messages[-1].get("content") or ""))
        if "submit_step_result" in names and self.step_calls < 2:
            self.step_calls += 1
            result = "42" if self.step_calls == 2 else "durable conclusion 1"
            arguments = json.dumps({
                "step_id": f"step_{self.step_calls}",
                "result": result,
                "status": "success",
            })
            return {
                "choices": [{
                    "message": {
                        "content": None,
                        "tool_calls": [{
                            "id": f"step_call_{self.step_calls}",
                            "type": "function",
                            "function": {"name": "submit_step_result", "arguments": arguments},
                        }],
                    },
                    "finish_reason": "tool_calls",
                }]
            }

        arguments = json.dumps({"final_answer": "42"})
        return {
            "choices": [{
                "message": {
                    "content": None,
                    "tool_calls": [{
                        "id": "answer_call",
                        "type": "function",
                        "function": {"name": "submit_answer", "arguments": arguments},
                    }],
                },
                "finish_reason": "tool_calls",
            }]
        }


def test_planned_loop_keeps_steps_and_reaches_final_answer() -> None:
    client = _PlannerAndReasoningClient()
    solver = OpenAIMathSolver(
        client,
            AgentConfig(
                enable_plan_critic=False,
                enable_answer_formatter=False,
            enable_fallback_reason=False,
            enable_recover=False,
            max_reasoning_rounds=10,
        ),
    )

    result = solver.solve("A bounded counting problem.", {"idx": 0, "session_id": "planned-e2e"})

    assert "42" in result["final_response"]
    solve_state = result["solve_state"]
    assert solve_state["plan_status"] == "completed"
    assert [item["result"] for item in solve_state["P_solving_steps"]] == [
        "durable conclusion 1",
        "42",
    ]
    assert solve_state["best_available_candidates"] == []
    assert len(solve_state["fact_ledger"]) == 2
    assert solve_state["working_fact_ledger"] == {}
    actions = [
        item.get("content", {}).get("action")
        for item in result["event_log"]
        if item.get("event_type") == "action_proposed"
    ]
    assert actions == ["submit_step_result", "submit_step_result"]
    assert len(client.reason_prompts) == 2
    assert "durable conclusion 1" in client.reason_prompts[1]
