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
            return {"choices": [{"message": {"content": '{"valid": true, "issues": [], "repair_hint": ""}', "tool_calls": []}, "finish_reason": "stop"}]}

        if not tools and '"context_type": "verifier"' in str(messages[-1].get("content") or ""):
            return {"choices": [{"message": {"content": '{"valid": true, "issues": [], "repair_hint": ""}', "tool_calls": []}, "finish_reason": "stop"}]}

        if not tools:
            content = (
                "Step 1: GOAL: Build the mathematical model | "
                "INPUT: the bounded counting problem | "
                "EXPECTED_OUTPUT: the explicit model | DEPENDENCIES: none\n"
                "Step 2: GOAL: Obtain the final value | "
                "INPUT: the model recorded in step_1 | "
                "EXPECTED_OUTPUT: the integer 42 | DEPENDENCIES: step_1\n......."
            )
            return {"choices": [{"message": {"content": content, "tool_calls": []}, "finish_reason": "stop"}]}

        # The first main turn is forced to call only the planner.
        if "plan_solution_steps" in names and isinstance(tool_choice, dict):
            arguments = json.dumps({"problem": "ignored; MCP injects the original"})
            return {
                "choices": [{
                    "message": {
                        "content": None,
                        "tool_calls": [{
                            "id": "plan_call",
                            "type": "function",
                            "function": {"name": "plan_solution_steps", "arguments": arguments},
                        }],
                    },
                    "finish_reason": "tool_calls",
                }]
            }

        self.reason_prompts.append(str(messages[-1].get("content") or ""))
        if "submit_step_result" in names and self.step_calls < 2:
            self.step_calls += 1
            arguments = json.dumps({
                "step_id": f"step_{self.step_calls}",
                "result": f"durable conclusion {self.step_calls}",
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
            enable_answer_formatter=False,
            enable_verifier=False,
            enable_fallback_reason=False,
            enable_recover=False,
            max_reasoning_rounds=10,
        ),
    )

    result = solver.solve("A bounded counting problem.", {"idx": 0, "session_id": "planned-e2e"})

    assert result["final_response"] == "42"
    solve_state = result["solve_state"]
    assert solve_state["plan_status"] == "completed"
    assert [item["result"] for item in solve_state["P_solving_steps"]] == [
        "durable conclusion 1",
        "durable conclusion 2",
    ]
    actions = [
        item.get("content", {}).get("action")
        for item in result["event_log"]
        if item.get("event_type") == "action_proposed"
    ]
    assert actions == ["submit_step_result", "submit_step_result", "submit_answer"]
    assert len(client.reason_prompts) == 3
    assert "durable conclusion 1" in client.reason_prompts[1]
    assert "durable conclusion 2" in client.reason_prompts[2]
