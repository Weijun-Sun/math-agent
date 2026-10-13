"""Timeout and exceptional exits must preserve evidence and finalize once."""

from contextlib import contextmanager
from copy import deepcopy
import threading
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from math_agent.agent_algorithms.agents.thinking.finalizer_agent import (
    FINAL_ANSWER_FORMATTER_PROMPT,
    finalize_answer_node,
    format_answer_node,
)
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import (
    after_reason,
    reason_node,
)
from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.state import initial_solve_state
from math_agent.agent_algorithms.workflow import _node, build_workflow
from request_budget import BudgetedChatClient, ProblemRequestBudget, request_budget_scope
from user_agent import ReasoningAgent


class Client:
    def __init__(self, response="<answer>42</answer>"):
        self.response = response
        self.calls = []
        self.scopes = []

    def chat(self, **kwargs):
        self.calls.append(deepcopy(kwargs))
        if isinstance(self.response, Exception):
            raise self.response
        return self.response

    @contextmanager
    def isolated_request_scope(self, **kwargs):
        self.scopes.append(kwargs)
        yield


class ProviderFailure(RuntimeError):
    error_category = "timeout"

    def __init__(self, pending=False):
        super().__init__("provider timed out")
        self.pending_request = pending


class AnswerRecoveryTests(unittest.TestCase):
    def setUp(self):
        self.client = Client()
        self.agent = SimpleNamespace(client=self.client, config=AgentConfig(ensemble_enabled=False))
        solve_state = initial_solve_state({})
        solve_state.update(
            used_reasoning_rounds=2,
            reasoning_messages=[
                {"role": "system", "content": "Solve the problem."},
                {"role": "user", "content": "Find the remainder."},
                {"role": "assistant", "content": "Current partial reasoning."},
                {"role": "assistant", "content": "", "tool_calls": [{
                    "id": "c1", "type": "function",
                    "function": {"name": "compute_agent", "arguments": "{}"},
                }]},
                {"role": "tool", "tool_call_id": "c1", "content": "value=1042"},
            ],
            tool_trace=[{"value": 1042, "zero": 0}],
        )
        self.state = {"problem": "Find the remainder.", "solve_state": solve_state}

    def test_first_provider_timeout_finalizes_with_or_without_pending_request(self):
        for pending in (False, True):
            with self.subTest(pending=pending):
                client = Client()
                agent = SimpleNamespace(client=client, config=AgentConfig(ensemble_enabled=False))
                with patch(
                    "math_agent.agent_algorithms.agents.thinking.thinking_workflow._request_reasoner",
                    side_effect=ProviderFailure(pending),
                ) as reasoner:
                    result = build_workflow(agent).invoke(deepcopy(self.state))
                self.assertEqual(reasoner.call_count, 1)
                self.assertEqual(len(client.calls), 1)
                self.assertEqual(client.calls[0]["request_label"], "answer_formatter")
                self.assertEqual(result["final_response"], "42")
                self.assertTrue(result["solve_state"]["final_submission_ready"])
                self.assertEqual(result["solve_state"]["answer_mode"], "best_effort")

    def test_other_exhausted_request_errors_also_finalize(self):
        with patch(
            "math_agent.agent_algorithms.agents.thinking.thinking_workflow._request_reasoner",
            side_effect=RuntimeError("transport failed after retries"),
        ):
            result = reason_node(self.agent, self.state)
        self.assertEqual(after_reason(self.agent, result), "format_answer")
        self.assertEqual(result["solve_state"]["reasoner_request_failure_streak"], 1)

    def test_fallback_without_candidate_sends_all_available_materials(self):
        self.state["solve_state"].update(force_answer_output=True, provider_request_pending=True)
        result = format_answer_node(self.agent, self.state)
        self.assertEqual(result["solve_state"]["formatted_answer"], "42")
        messages = self.client.calls[0]["messages"]
        self.assertEqual(messages[0]["content"], FINAL_ANSWER_FORMATTER_PROMPT)
        self.assertIn("<formatting_mode>best_effort</formatting_mode>", messages[1]["content"])
        self.assertIn("Current partial reasoning.", messages[1]["content"])
        self.assertIn("value=1042", messages[1]["content"])
        self.assertIn("<zero>0</zero>", messages[1]["content"])
        self.assertEqual(self.client.scopes[0]["timeout_seconds"], 240)
        self.assertNotIn("stream", self.client.calls[0])

    def test_completed_action_keeps_result_before_deadline_finalization(self):
        self.state["solve_state"]["reasoning_deadline_at"] = 10

        def complete(agent, state):
            return {"solve_state": {"macro_state": {"candidate_answer": "42"}}}

        with patch("math_agent.agent_algorithms.workflow.time.monotonic", side_effect=[9, 11]):
            result = _node(self.agent, "coverage_check", complete)(self.state)
        self.assertEqual(result["solve_state"]["macro_state"]["candidate_answer"], "42")
        self.assertTrue(result["solve_state"]["force_answer_output"])
        self.assertEqual(result["solve_state"]["next_decision"], "deadline_format_answer")

    def test_formatter_failure_uses_existing_candidate_without_retry(self):
        for response in (TimeoutError("formatter timeout"), "", "<answer>UNDETERMINED</answer>"):
            with self.subTest(response=str(response)):
                client = Client(response)
                agent = SimpleNamespace(client=client, config=AgentConfig(ensemble_enabled=False))
                state = deepcopy(self.state)
                state["solve_state"].update(
                    force_answer_output=True, macro_state={"candidate_answer": "42"},
                )
                formatted = format_answer_node(agent, state)
                result = finalize_answer_node(agent, formatted)
                self.assertEqual(len(client.calls), 1)
                self.assertEqual(result["final_response"], "42")
                self.assertTrue(result["solve_state"]["final_submission_ready"])
                self.assertFalse(result["solve_state"]["answer_formatter_used"])

    def test_budget_threshold_allows_only_reserved_formatter_request(self):
        budget = ProblemRequestBudget()
        for _ in range(95):
            budget.admit("reasoner")
        agent = SimpleNamespace(client=BudgetedChatClient(self.client), config=AgentConfig(ensemble_enabled=False))
        with request_budget_scope(budget):
            result = build_workflow(agent).invoke(deepcopy(self.state))
        self.assertEqual(result["final_response"], "42")
        self.assertEqual(budget.snapshot()["used"], 96)
        self.assertEqual(len(self.client.calls), 1)

    def test_unresponsive_formatter_is_bounded_and_uses_local_candidate(self):
        release = threading.Event()
        completed = threading.Event()

        class BlockedClient(Client):
            def chat(self, **kwargs):
                self.calls.append(kwargs)
                try:
                    release.wait(2)
                    return "<answer>99</answer>"
                finally:
                    completed.set()

        client = BlockedClient()
        config = AgentConfig(ensemble_enabled=False)
        config.answer_formatter_reserve_seconds = 0.1
        agent = SimpleNamespace(client=client, config=config)
        self.state["solve_state"].update(
            force_answer_output=True, macro_state={"candidate_answer": "42"},
        )
        started = time.monotonic()
        try:
            result = format_answer_node(agent, self.state)
            self.assertLess(time.monotonic() - started, 1)
            self.assertEqual(result["solve_state"]["formatted_answer"], "42")
            self.assertIn("answer_formatter_timeout", result["solve_state"]["answer_formatter_error"])
            self.assertEqual(client.scopes[0]["timeout_seconds"], 0.1)
            self.assertEqual(len(client.calls), 1)
        finally:
            release.set()
            self.assertTrue(completed.wait(1))

    def test_normal_formatting_still_requires_coverage(self):
        blocked = format_answer_node(self.agent, self.state)
        self.assertEqual(blocked["solve_state"]["next_decision"], "reason")
        self.assertEqual(self.client.calls, [])
        self.state["solve_state"]["coverage_status"] = "sufficient"
        format_answer_node(self.agent, self.state)
        self.assertEqual(self.client.calls[0]["messages"][0]["content"], FINAL_ANSWER_FORMATTER_PROMPT)
        self.assertIn("<formatting_mode>normal</formatting_mode>", self.client.calls[0]["messages"][1]["content"])

    def test_node_exception_uses_last_committed_history_at_platform_entry(self):
        def complete_reason(agent, state):
            solve_state = {**state["solve_state"], **self.state["solve_state"]}
            solve_state.update(finish_reason="stop", request_completed=True)
            return {"solve_state": solve_state}

        with patch("math_agent.agent_algorithms.workflow.reason_node", side_effect=complete_reason), patch(
            "math_agent.agent_algorithms.workflow.reasoning_coverage_check_node",
            side_effect=ValueError("invalid checker result"),
        ):
            agent = ReasoningAgent(self.client, config=AgentConfig(ensemble_enabled=False))
            result = agent.solve("Find the remainder.", {"idx": "failure-test"})
        self.assertEqual(result["status"], "success")
        self.assertEqual(result["final_response"], "42")
        self.assertEqual(result["request_budget"]["used"], 1)
        self.assertIn("value=1042", self.client.calls[0]["messages"][1]["content"])
        self.assertEqual(result["answer_finalization"]["mode"], "best_effort")

    def test_graph_recursion_limit_still_runs_reserved_finalization(self):
        def continue_reason(agent, state):
            solve_state = {**state["solve_state"], **self.state["solve_state"]}
            solve_state.update(finish_reason="empty_response", reasoner_last_response_empty=True)
            return {"solve_state": solve_state}

        config = AgentConfig(ensemble_enabled=False)
        config.graph_recursion_limit = 2
        with patch("math_agent.agent_algorithms.workflow.reason_node", side_effect=continue_reason):
            agent = ReasoningAgent(self.client, config=config)
            result = agent.solve("Find the remainder.", {"idx": "recursion-test"})
        self.assertEqual(result["final_response"], "42")
        self.assertEqual(len(self.client.calls), 1)
        self.assertIn("GraphRecursionError", result["answer_finalization"]["best_effort_reason"])


if __name__ == "__main__":
    unittest.main()
