"""Contracts for the bounded two-request initial understanding stage."""

from contextlib import contextmanager
from copy import deepcopy
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (
    INITIAL_REASONING_FOLLOWUP,
    INITIAL_REASONING_SYSTEM_PROMPT,
    INITIAL_REASONING_USER_INSTRUCTION,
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


def reply(content, finish="stop", reasoning="", completion=10):
    return {
        "choices": [{"message": {"content": content, "reasoning_content": reasoning},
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


class InitialUnderstandingTests(unittest.TestCase):
    def setUp(self):
        self.config = AgentConfig()
        self.state = initial_solve_state({})
        self.problem = "Describe a finite counting problem."

    def run_initial(self, client):
        return ReasonerAgent(client, self.config).reason(self.problem, self.state)

    def test_two_requests_use_first_reply_only_for_followup(self):
        client = Client(reply("fragment", "length", "thinking", 384), reply("Understanding."))
        response, output, report = self.run_initial(client)
        self.assertEqual([c["max_tokens"] for c in client.calls], [384, 4096])
        self.assertEqual([m["role"] for m in client.calls[1]["messages"]],
                         ["system", "user", "assistant", "user"])
        self.assertEqual(client.calls[1]["messages"][2]["content"], "thinking\nfragment")
        self.assertEqual(client.calls[1]["messages"][3]["content"], INITIAL_REASONING_FOLLOWUP)
        self.assertEqual(output, "Understanding.")
        self.assertEqual(response.usage["completion_tokens"], 394)
        self.assertEqual(len(report["initial_understanding_stages"]), 2)
        self.assertEqual([m["role"] for m in report["conversation_messages"]],
                         ["system", "user", "assistant"])
        self.assertEqual(report["conversation_messages"][2]["content"], "Understanding.")
        self.assertNotIn("thinking\nfragment", [m["content"] for m in report["conversation_messages"]])
        self.assertTrue(all(c["thinking_mode"] for c in client.calls))
        self.assertTrue(all("stream" not in c and "tools" not in c for c in client.calls))

    def test_stop_first_response_still_gets_followup(self):
        client = Client("First understanding.", "Final understanding.")
        self.run_initial(client)
        self.assertEqual(len(client.calls), 2)

    def test_sdk_response_and_reasoning_only_first_reply(self):
        raw = SimpleNamespace(
            choices=[SimpleNamespace(message=SimpleNamespace(content=None, reasoning_content="raw"),
                                     finish_reason="length")], usage=None)
        client = Client(raw, "Understanding.")
        self.run_initial(client)
        self.assertEqual(client.calls[1]["messages"][2]["content"], "raw")

    def test_normal_solving_removes_understanding_instructions(self):
        client = Client("First fragment.", "Understanding.", "Solving now.", "Continue solving.")
        response, output, report = self.run_initial(client)
        stored = _store_reasoning_round(
            solve_state=self.state, response=response, output=output, generation_report=report,
            round_number=1, request_messages=build_initial_reasoning_messages(self.problem),
            reason_elapsed_seconds=0.1,
        )
        self.assertEqual(stored["problem_modeling"], "Understanding.")
        ReasonerAgent(client, self.config).reason(self.problem, stored)
        self.assertEqual(len(client.calls), 3)
        third = client.calls[2]
        self.assertEqual(third["max_tokens"], 5000)
        self.assertEqual(third["tool_choice"], "auto")
        self.assertEqual(third["messages"][0]["content"], REASONER_SYSTEM_PROMPT)
        self.assertEqual([m["content"] for m in third["messages"] if m["role"] == "assistant"],
                         ["Understanding."])
        for message in third["messages"]:
            if message["role"] == "user":
                self.assertNotIn(INITIAL_REASONING_USER_INSTRUCTION, message["content"])
                self.assertNotEqual(message["content"], INITIAL_REASONING_FOLLOWUP)
        self.assertEqual([m["role"] for m in third["messages"]], ["system", "user", "assistant"])
        stored.update(used_reasoning_rounds=2, reasoning_messages=client.calls[2]["messages"])
        ReasonerAgent(client, self.config).reason(self.problem, stored)
        self.assertEqual(sum(m["role"] == "user" for m in client.calls[3]["messages"]), 1)

    def test_followup_failure_discards_first_reply_without_more_requests(self):
        client = Client("First fragment.", TimeoutError("provider timeout"), "Next solving turn.")
        with self.assertRaises(TimeoutError) as caught:
            self.run_initial(client)
        self.assertEqual(len(client.calls), 2)
        messages = caught.exception.reasoning_messages
        self.assertEqual(messages, build_initial_reasoning_messages(self.problem))
        self.state.update(used_reasoning_rounds=1, reasoning_messages=messages)
        ReasonerAgent(client, self.config).reason(self.problem, self.state)
        self.assertEqual(len(client.calls), 3)
        self.assertEqual(client.calls[2]["max_tokens"], 5000)
        self.assertEqual(len(client.calls[2]["messages"]), 2)
        self.assertFalse(any(m["role"] == "assistant" for m in client.calls[2]["messages"]))
        self.assertEqual([m["role"] for m in client.calls[2]["messages"]], ["system", "user"])

    def test_deadline_between_requests_discards_first_reply(self):
        client = Client("First fragment.")
        with patch("math_agent.agent_algorithms.agents.thinking.reason_agent.time.monotonic",
                   side_effect=[10, 10, 12]):
            with self.assertRaises(ReasoningDeadlineReached) as caught:
                ReasonerAgent(client, self.config).reason(self.problem, self.state, deadline_at=11)
        self.assertEqual(len(client.calls), 1)
        self.assertEqual(caught.exception.reasoning_messages, build_initial_reasoning_messages(self.problem))

    def test_both_physical_requests_count_toward_budget(self):
        client = Client("First fragment.", "Understanding.")
        budget = ProblemRequestBudget()
        with request_budget_scope(budget):
            self.run_initial(BudgetedChatClient(client))
        self.assertEqual(budget.snapshot()["used"], 2)

    def test_workflow_scope_has_two_windows_with_per_request_timeout(self):
        client = Client("First fragment.", "Understanding.")
        before = time.monotonic()
        _request_reasoner(agent=SimpleNamespace(client=client, config=self.config),
                          problem=self.problem, round_number=1, messages=[], deadline_at=before + 100)
        self.assertEqual(len(client.scopes), 3)
        self.assertAlmostEqual(client.scopes[0]["deadline"] - before, 600, delta=1)
        for scope in client.scopes[1:]:
            self.assertAlmostEqual(scope["deadline"] - before, 300, delta=1)
            self.assertEqual(scope["timeout_seconds"], 300)

    def test_empty_followup_does_not_recycle_first_reply(self):
        client = Client("First fragment.", reply(""))
        agent = SimpleNamespace(client=client, config=self.config)
        result = reason_node(agent, {"problem": self.problem, "solve_state": self.state})
        state = result["solve_state"]
        self.assertEqual(state["used_reasoning_rounds"], 1)
        self.assertFalse(any(m["role"] == "assistant" for m in state["reasoning_messages"]))
        self.assertEqual([m["role"] for m in state["reasoning_messages"]], ["system", "user"])
        self.assertEqual(len(client.calls), 2)

    def test_understanding_tags_are_requested_and_preserved(self):
        tagged = "<problem_understanding>Understanding.</problem_understanding>"
        client = Client("First fragment.", tagged, "Solving now.")
        agent = SimpleNamespace(client=client, config=self.config)
        result = reason_node(agent, {"problem": self.problem, "solve_state": self.state})
        self.assertIn("<problem_understanding>...</problem_understanding>",
                      INITIAL_REASONING_SYSTEM_PROMPT)
        self.assertEqual(client.calls[1]["messages"][0]["content"], INITIAL_REASONING_SYSTEM_PROMPT)
        ReasonerAgent(client, self.config).reason(self.problem, result["solve_state"])
        self.assertEqual([m["content"] for m in client.calls[2]["messages"] if m["role"] == "assistant"],
                         [tagged])

    def test_truncated_followup_is_cleaned_for_next_solving_turn(self):
        for finish in ("length", "token_limit"):
            for content, reasoning, expected in (
                ("\nUnderstanding. The final condition is", "", "Understanding."),
                ("", "\nPartial understanding of the conditions", "Partial understanding of the conditions"),
                ("Understanding. " + "Only describe the conditions. " * 12, "",
                 "Understanding. " + "Only describe the conditions. " * 4),
            ):
                with self.subTest(finish=finish, reasoning_only=bool(reasoning)):
                    expected = expected.strip()
                    client = Client("First fragment.", reply(content, finish, reasoning), "Solving now.")
                    agent = SimpleNamespace(client=client, config=self.config)
                    result = reason_node(agent, {"problem": self.problem, "solve_state": self.state})
                    state = result["solve_state"]
                    self.assertEqual(state["reasoning_messages"][-1]["content"], expected)
                    self.assertEqual([m["role"] for m in state["reasoning_messages"]],
                                     ["system", "user", "assistant"])
                    self.assertEqual(sum(m["role"] == "assistant" for m in state["reasoning_messages"]), 1)
                    self.assertEqual(state["last_clean_prefix"], expected)
                    self.assertFalse(state["reasoner_last_response_empty"])
                    self.assertEqual(state["used_reasoning_rounds"], 1)
                    self.assertEqual(after_reason(agent, result), "length_postprocess")
                    processed = length_postprocess_node(agent, result)
                    self.assertEqual(after_length_postprocess(agent, processed), "reason")
                    ReasonerAgent(client, self.config).reason(self.problem, processed["solve_state"])
                    self.assertEqual(len(client.calls), 3)
                    self.assertEqual(client.calls[2]["max_tokens"], 5000)
                    self.assertEqual(client.calls[2]["messages"][-1]["content"], expected)
                    self.assertEqual(sum(m["role"] == "user" for m in client.calls[2]["messages"]), 1)


if __name__ == "__main__":
    unittest.main()
