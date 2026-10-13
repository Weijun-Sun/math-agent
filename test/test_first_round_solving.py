"""Contracts for first-turn guidance within the same Reasoner conversation."""

from contextlib import contextmanager
from copy import deepcopy
from types import SimpleNamespace
import json
import time
import unittest

from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (
    FIRST_ROUND_REASONER_SYSTEM_PROMPT,
    REASONER_SYSTEM_PROMPT,
    build_initial_reasoning_messages,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import (
    ReasonerAgent,
    ReasoningDeadlineReached,
)
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    _request_reasoner,
    _store_reasoning_round,
    after_reason,
    after_length_postprocess,
    length_postprocess_node,
    reason_node,
)
from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.state import initial_solve_state
from request_budget import BudgetedChatClient, ProblemRequestBudget, request_budget_scope


def reply(content, finish="stop", reasoning="", completion=10, tool_calls=None):
    return {
        "choices": [{"message": {"content": content, "reasoning_content": reasoning,
                                 "tool_calls": tool_calls or []},
                     "finish_reason": finish}],
        "usage": {"prompt_tokens": 20, "completion_tokens": completion,
                  "total_tokens": 20 + completion},
    }


class Client:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []
        self.scopes = []

    def chat(self, **kwargs):
        self.calls.append(deepcopy(kwargs))
        response = self.responses.pop(0)
        if isinstance(response, Exception):
            raise response
        return response

    @contextmanager
    def isolated_request_scope(self, **kwargs):
        self.scopes.append(kwargs)
        yield


class InitialSolvingTests(unittest.TestCase):
    def setUp(self):
        self.config = AgentConfig(math_heuristics_enabled=False)
        self.state = initial_solve_state({})
        self.problem = "Count unordered pairs of distinct integers in [1, 12]."

    def run_initial(self, client):
        return ReasonerAgent(client, self.config).reason(self.problem, self.state)

    def test_initial_conversation_contains_the_original_problem(self):
        self.assertEqual(build_initial_reasoning_messages(self.problem), [
            {"role": "system", "content": FIRST_ROUND_REASONER_SYSTEM_PROMPT},
            {"role": "user", "content": self.problem},
        ])

    def test_first_turn_uses_one_guided_request_with_its_own_token_budget(self):
        self.config.reasoner_max_tokens = 8192
        self.config.reasoner_thinking_mode = False
        solution = "Choose two of the twelve integers: 12*11/2=66. <answer>66</answer>"
        client = Client(reply(solution))
        response, output, report = self.run_initial(client)
        self.assertEqual(len(client.calls), 1)
        request = client.calls[0]
        self.assertEqual(request["max_tokens"], 5000)
        self.assertFalse(request["thinking_mode"])
        self.assertEqual(request["request_label"], "reasoner_round_1")
        self.assertEqual(request["messages"], build_initial_reasoning_messages(self.problem))
        self.assertNotIn("tools", request)
        self.assertNotIn("tool_choice", request)
        self.assertEqual(output, solution)
        self.assertEqual(response.usage["completion_tokens"], 10)
        self.assertEqual([m["role"] for m in report["conversation_messages"]],
                         ["system", "user", "assistant"])
        self.assertEqual(report["conversation_messages"][-1]["content"], solution)
        self.assertFalse(report.get("initial_understanding_stages"))

    def test_first_request_prompt_does_not_expose_tools_even_with_proof_economy(self):
        for enabled in (False, True):
            with self.subTest(proof_economy_enabled=enabled):
                self.config.proof_economy_enabled = enabled
                client = Client(reply("The target is the number of unordered pairs."))
                self.run_initial(client)
                request = client.calls[0]
                system = request["messages"][0]["content"]
                for term in ("工具", "compute_agent", "function", "调用"):
                    self.assertNotIn(term, system)
                self.assertEqual(system, FIRST_ROUND_REASONER_SYSTEM_PROMPT)
                self.assertEqual(request["max_tokens"], 5000)
                self.assertNotIn("tools", request)
                self.assertNotIn("tool_choice", request)

    def test_first_stop_routes_to_coverage_without_a_followup_request(self):
        client = Client(reply("There are 66 pairs. <answer>66</answer>"))
        agent = SimpleNamespace(client=client, config=self.config)
        result = reason_node(agent, {"problem": self.problem, "solve_state": self.state})
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(result["solve_state"]["used_reasoning_rounds"], 1)
        self.assertEqual(after_reason(agent, result), "coverage_check")

    def test_later_turn_can_request_native_compute_after_untooled_first_turn(self):
        arguments = {"problem": self.problem, "task": "Compute 12*11//2 exactly.",
                     "output_spec": "One integer.", "constraints": "Use exact arithmetic."}
        call = {"id": "later_compute", "type": "function",
                "function": {"name": "compute_agent", "arguments": json.dumps(arguments)}}
        client = Client(reply("Each unordered pair is a two-element subset; its count remains to be calculated."),
                        reply("", finish="tool_calls", tool_calls=[call]))
        agent = SimpleNamespace(client=client, config=self.config)
        first = reason_node(agent, {"problem": self.problem, "solve_state": self.state})
        self.assertEqual(after_reason(agent, first), "coverage_check")
        self.assertNotIn("tools", client.calls[0])
        self.assertNotIn("tool_choice", client.calls[0])
        first["solve_state"]["latest_coverage_check"] = {
            "coverage_status": "insufficient", "missing": "The requested count was not calculated.",
            "reason": "A counting model alone does not determine the submission.",
        }
        result = reason_node(agent, {"problem": self.problem, "solve_state": first["solve_state"]})
        state = result["solve_state"]
        self.assertEqual(len(client.calls), 2)
        self.assertEqual(client.calls[1]["tool_choice"], "auto")
        self.assertEqual(client.calls[1]["tools"][0]["function"]["name"], "compute_agent")
        self.assertEqual(after_reason(agent, result), "compute")
        self.assertEqual(state["pending_tool_calls"][0]["call_id"], "later_compute")
        self.assertEqual(state["pending_tool_calls"][0]["arguments"], arguments)
        self.assertEqual(state["reasoning_messages"][-1]["tool_calls"][0]["id"], "later_compute")
        self.assertFalse(any(m["role"] == "tool" for m in state["reasoning_messages"]))

    def test_guidance_switches_to_normal_prompt_preserving_problem_and_first_reply(self):
        self.config.reasoner_max_tokens = 8192
        client = Client(reply("There are twelve choices for the first element.", finish="length"),
                        reply("Divide the 132 ordered pairs by two. <answer>66</answer>"))
        response, output, report = self.run_initial(client)
        stored = _store_reasoning_round(
            solve_state=self.state, response=response, output=output, generation_report=report,
            round_number=1, request_messages=build_initial_reasoning_messages(self.problem),
            reason_elapsed_seconds=0.1,
        )
        ReasonerAgent(client, self.config).reason(self.problem, stored)
        self.assertEqual(len(client.calls), 2)
        for index, request in enumerate(client.calls):
            expected_prompt = FIRST_ROUND_REASONER_SYSTEM_PROMPT if index == 0 else REASONER_SYSTEM_PROMPT
            expected_tokens = 5000 if index == 0 else self.config.reasoner_max_tokens
            self.assertEqual(request["messages"][0]["content"], expected_prompt)
            self.assertEqual(request["max_tokens"], expected_tokens)
            self.assertEqual([m["content"] for m in request["messages"] if m["role"] == "user"],
                             [self.problem])
        self.assertEqual([m["content"] for m in client.calls[1]["messages"] if m["role"] == "assistant"],
                         ["There are twelve choices for the first element."])
        self.assertNotIn("tools", client.calls[0])
        self.assertNotIn("tool_choice", client.calls[0])
        self.assertEqual(client.calls[1]["tool_choice"], "auto")

    def test_truncated_first_solution_gets_the_normal_review_path(self):
        for finish in ("length", "token_limit"):
            with self.subTest(finish=finish):
                prefix = "There are twelve choices for the first element."
                client = Client(reply(prefix, finish=finish))
                agent = SimpleNamespace(client=client, config=self.config)
                result = reason_node(agent, {"problem": self.problem, "solve_state": self.state})
                state = result["solve_state"]
                self.assertEqual(len(client.calls), 1)
                self.assertEqual(state["reasoning_messages"][-1]["content"], prefix)
                self.assertEqual(state["last_clean_prefix"], prefix)
                self.assertEqual(after_reason(agent, result), "length_postprocess")
                processed = length_postprocess_node(agent, result)
                self.assertEqual(after_length_postprocess(agent, processed), "length_review")

    def test_private_sdk_reasoning_is_not_inserted_as_a_solution(self):
        raw = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=None, reasoning_content="Private draft."),
                                     finish_reason="length")], usage=None)
        client = Client(raw)
        response, output, report = self.run_initial(client)
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(output, "")
        self.assertEqual(report["conversation_messages"], build_initial_reasoning_messages(self.problem))
        self.assertTrue(report["response_empty"])
        self.assertEqual(response.finish_reason, "length")

    def test_first_generation_repetition_is_cleaned_before_continuation(self):
        prefix = "There are 132 ordered distinct pairs."
        client = Client(reply(prefix + " " + "Repeat this redundant sentence. " * 12,
                              finish="length"))
        agent = SimpleNamespace(client=client, config=self.config)
        result = reason_node(agent, {"problem": self.problem, "solve_state": self.state})
        state = result["solve_state"]
        self.assertEqual(len(client.calls), 1)
        self.assertTrue(state["last_generation_degenerated"])
        self.assertTrue(state["last_clean_prefix"].startswith(prefix))
        self.assertLessEqual(state["last_clean_prefix"].count("Repeat this redundant sentence."), 3)
        self.assertEqual(state["reasoning_messages"][-1]["content"], state["last_clean_prefix"])
        self.assertEqual(after_reason(agent, result), "length_postprocess")

    def test_first_request_failure_preserves_problem_without_an_assistant_draft(self):
        client = Client(RuntimeError("provider rejected request"))
        with self.assertRaises(RuntimeError) as caught:
            self.run_initial(client)
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(caught.exception.reasoning_messages,
                         build_initial_reasoning_messages(self.problem))

    def test_expired_deadline_stops_before_the_first_provider_request(self):
        client = Client()
        with self.assertRaises(ReasoningDeadlineReached) as caught:
            ReasonerAgent(client, self.config).reason(self.problem, self.state,
                                                      deadline_at=time.monotonic() - 1)
        self.assertEqual(client.calls, [])
        self.assertEqual(caught.exception.reasoning_messages,
                         build_initial_reasoning_messages(self.problem))

    def test_only_one_physical_request_counts_toward_the_first_turn_budget(self):
        client = Client("There are 66 pairs. <answer>66</answer>")
        budget = ProblemRequestBudget()
        with request_budget_scope(budget):
            self.run_initial(BudgetedChatClient(client))
        self.assertEqual(budget.snapshot()["used"], 1)

    def test_first_workflow_request_uses_the_normal_request_window(self):
        client = Client("There are 66 pairs. <answer>66</answer>")
        before = time.monotonic()
        _request_reasoner(agent=SimpleNamespace(client=client, config=self.config),
                          problem=self.problem, round_number=1, messages=[], deadline_at=before + 1000)
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(len(client.scopes), 1)
        self.assertAlmostEqual(client.scopes[0]["deadline"] - before, 300, delta=1)
        self.assertEqual(client.scopes[0]["timeout_seconds"], 300)

    def test_provider_timeout_on_first_turn_uses_normal_failure_finalization(self):
        class ProviderTimeout(RuntimeError):
            error_category = "timeout"
            pending_request = True

        client = Client(ProviderTimeout("request timed out"))
        agent = SimpleNamespace(client=client, config=self.config)
        result = reason_node(agent, {"problem": self.problem, "solve_state": self.state})
        state = result["solve_state"]
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(after_reason(agent, result), "format_answer")
        self.assertTrue(state["force_answer_output"])
        self.assertTrue(state["reasoner_request_failure_exhausted"])
        self.assertEqual(state["reasoning_messages"], build_initial_reasoning_messages(self.problem))
        self.assertEqual(state["answer_entry_reason"], "reasoner_request_pending_timeout")


if __name__ == "__main__":
    unittest.main()
