"""Contracts for answer-blind optimization and the injected platform client."""
from copy import deepcopy
from unittest.mock import patch

from experiment.math_heuristic_solver_eval import sanitized_items
from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.agents.thinking.reason_agent import ReasonerAgent
from math_agent.agent_algorithms.agents.thinking.initial_reasoning_agent import (
    FIRST_ROUND_REASONER_SYSTEM_PROMPT,
    REASONER_SYSTEM_PROMPT,
)
from user_agent import ReasoningAgent
from types import SimpleNamespace
import json
import time
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import _request_reasoner
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import reason_node
from math_agent.agent_algorithms.state import (
    initial_solve_state,
    reset_runtime_event_sink,
    set_runtime_event_sink,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import PersistentComputeSolver


class Client:
    def __init__(self, replies):
        self.replies = iter(replies)
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(deepcopy(kwargs))
        return next(self.replies)


def test_first_solve_keeps_original_constraints_and_uses_one_request():
    client = Client(["There are 12*11/2=66 pairs. <answer>66</answer>"])
    config = AgentConfig(ensemble_enabled=False, math_heuristics_enabled=False)
    problem = "Count unordered pairs of distinct integers in [1, 12]."
    response, output, report = ReasonerAgent(client, config).reason(problem, initial_solve_state({}))
    assert len(client.calls) == 1
    assert client.calls[0]["thinking_mode"] is config.reasoner_thinking_mode
    assert client.calls[0]["messages"] == [
        {"role": "system", "content": FIRST_ROUND_REASONER_SYSTEM_PROMPT},
        {"role": "user", "content": problem},
    ]
    assert "tools" not in client.calls[0]
    assert "tool_choice" not in client.calls[0]
    assert client.calls[0]["max_tokens"] == 5000
    assert response.content == output
    assert report["conversation_messages"][-1]["content"].endswith("<answer>66</answer>")


def test_all_reference_fields_removed_at_benchmark_boundary():
    rows = [{"idx": "opaque", "problem": "Compute a value.", "answer": "secret",
             "ground_truth": "secret", "reference_solution": "secret", "subject": "secret"}]
    assert sanitized_items(rows) == [{"idx": "opaque", "problem": "Compute a value."}]


def test_evaluators_cannot_bypass_shared_gate_by_overlapping_processes(tmp_path):
    import subprocess
    import sys
    from experiment.competition_ablation import evaluation_lock
    path = tmp_path / "evaluation.lock"
    code = ("from pathlib import Path; from experiment.competition_ablation import evaluation_lock; "
            "lock = evaluation_lock(Path(__import__('sys').argv[1])); lock.__enter__()")
    with evaluation_lock(path):
        child = subprocess.run([sys.executable, "-c", code, str(path)], capture_output=True, text=True)
        assert child.returncode != 0
        assert "Another ablation evaluator is running" in child.stderr
    with evaluation_lock(path):
        pass


def test_official_chat_only_client_solves_and_preserves_evidence():
    client = Client([
        "由整数加法，2+3=5。<answer>5</answer>",
        "<coverage_report><missing_obligation>NONE</missing_obligation>"
        "<reason>独立重算 2+3=5，范围与提交形式均正确。</reason>"
        "<coverage_status>sufficient</coverage_status></coverage_report>",
        "<answer>5</answer>",
    ])
    config = AgentConfig(ensemble_enabled=False, math_heuristics_enabled=False)
    result = ReasoningAgent(client=client, config=config).solve("求 2+3", {"idx": "unseen", "answer": "secret"})
    assert result["final_response"] == "5"
    assert any("2+3=5" in m.get("content", "") for m in result["reasoning_messages"])
    assert "secret" not in str(client.calls)
    assert result["request_budget"]["used"] == 3
    assert result["rounds"] == 1
    assert client.calls[0]["messages"][1]["content"] == "求 2+3"


def test_official_entry_attaches_tools_after_first_round_and_preserves_compute_evidence():
    problem = "Count unordered pairs of distinct integers in [1, 12]."
    arguments = {"problem": problem, "task": "Compute 12*11//2 exactly.",
                 "output_spec": "One integer.", "constraints": "Use exact arithmetic."}
    call = {"id": "later_compute", "type": "function", "function": {
        "name": "compute_agent", "arguments": json.dumps(arguments),
    }}
    client = Client([
        "Each unordered pair is a two-element subset. The required exact count remains to be calculated.",
        "<coverage_report><missing_obligation>The exact count was not calculated.</missing_obligation>"
        "<reason>A counting model alone does not establish the requested value.</reason>"
        "<coverage_status>insufficient</coverage_status></coverage_report>",
        {"choices": [{"message": {"content": "", "tool_calls": [call]},
                      "finish_reason": "tool_calls"}]},
        "The tool computed 66. Each unordered pair appears twice among the 12*11 "
        "ordered distinct pairs, so there are 66 pairs. <answer>66</answer>",
        "<coverage_report><missing_obligation>NONE</missing_obligation>"
        "<reason>Independent counting gives binomial(12,2)=66, with the required unordered scope.</reason>"
        "<coverage_status>sufficient</coverage_status></coverage_report>",
        "<answer>66</answer>",
    ])
    payload = {"status": "success", "result": "66", "stdout": "66\n", "stderr": "",
               "execution_time": .01, "returncode": 0, "rejection_reason": "",
               "validation_summary": "Exact integer computation completed.", "remaining_obligations": []}
    events = []
    token = set_runtime_event_sink(lambda event_type, **content: events.append(
        {"event_type": event_type, **content}))
    try:
        with patch("math_agent.agent_algorithms.agents.thinking.thinking_workflow.ComputeAgentTool.execute",
                   return_value=payload) as execute:
            result = ReasoningAgent(client=client, config=AgentConfig(ensemble_enabled=False, math_heuristics_enabled=False)).solve(
                problem, {"idx": "unseen_native_compute"})
    finally:
        reset_runtime_event_sink(token)
    execute.assert_called_once_with(arguments)
    assert [c["request_label"] for c in client.calls] == [
        "reasoner_round_1", "coverage_checker", "reasoner_round_2", "reasoner_round_3",
        "coverage_checker", "answer_formatter",
    ]
    assert "tools" not in client.calls[0]
    assert "tool_choice" not in client.calls[0]
    assert client.calls[2]["tool_choice"] == "auto"
    assert client.calls[2]["messages"][0]["content"] == REASONER_SYSTEM_PROMPT
    assert client.calls[2]["max_tokens"] == 5000
    assert client.calls[2]["tools"][0]["function"]["name"] == "compute_agent"
    third_messages = client.calls[3]["messages"]
    assert [m["role"] for m in third_messages] == ["system", "user", "assistant", "assistant", "tool"]
    assert third_messages[1]["content"] == problem
    assert third_messages[3]["tool_calls"][0]["id"] == "later_compute"
    assert json.loads(third_messages[3]["tool_calls"][0]["function"]["arguments"]) == arguments
    assert third_messages[4] == {"role": "tool", "tool_call_id": "later_compute", "content": "66"}
    assert result["final_response"] == "66"
    assert result["status"] == "success"
    assert result["rounds"] == 3
    assert result["request_budget"]["used"] == 6
    assert result["tool_trace"][0]["result"]["status"] == "success"
    assert result["tool_trace"][0]["result"]["result"] == "66"
    assert result["problem_modeling"] == ""
    assert "<problem_understanding>" not in str(client.calls) + str(result["reasoning_messages"])
    event_types = [event["event_type"] for event in events + result["trace"]]
    assert "compute_node_call_completed" in event_types
    assert "initial_modeling_extracted" not in event_types
    assert not any("understanding" in event_type or event_type.startswith("initial_reason")
                   for event_type in event_types)


def test_deadline_ablation_keeps_reasoner_request_inside_remaining_window():
    # Run the same late request with the switch off and on; the provider-facing
    # guard is the material difference, independent of fabricated math answers.
    from contextlib import contextmanager
    class ScopedClient(Client):
        def __init__(self):
            super().__init__(["Current evidence."])
            self.scopes = []
        @contextmanager
        def isolated_request_scope(self, **kwargs):
            self.scopes.append(kwargs)
            yield
    for strict in (False, True):
        client = ScopedClient()
        now = time.monotonic()
        deadline = now + 5
        agent = SimpleNamespace(client=client, config=AgentConfig(strict_action_deadline=strict))
        _request_reasoner(agent=agent, problem="A generic late computation.", round_number=2,
                          messages=[{"role": "system", "content": "Solve."},
                                    {"role": "user", "content": "A generic late computation."},
                                    {"role": "assistant", "content": "Existing partial work."}],
                          deadline_at=deadline)
        if strict:
            assert client.scopes[0]["deadline"] <= deadline + .02
            assert client.scopes[0]["timeout_seconds"] <= 5
        else:
            assert client.scopes[0]["timeout_seconds"] == 300


def test_deadline_ablation_bounds_entire_compute_lifecycle():
    for strict in (False, True):
        config = AgentConfig(strict_action_deadline=strict)
        solver = PersistentComputeSolver(Client([]), config)
        with patch("math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver.emit_runtime_event") as event:
            # No request is issued in this zero-budget admission probe. The
            # lifecycle initialization still records the chosen task budget.
            config.compute_max_total_requests = 0
            result = solver.solve(problem="Compute.", task="A bounded task.", remaining_seconds=3)
            assert result["status"] != "success"
            started = [call.args[1] for call in event.call_args_list if call.args[0] == "compute_session_started"]
            assert started
            assert started[0]["budget_seconds"] == (3 if strict else 300)


def test_fast_attempt_escalates_after_a_concrete_coverage_gap():
    client = Client([
        "I conjecture the value is 5. <answer>5</answer>",
        "<coverage_report><missing_obligation>The identity was not proved.</missing_obligation>"
        "<reason>A guess does not establish the requested value.</reason>"
        "<coverage_status>insufficient</coverage_status></coverage_report>",
        "The exact identity is 2+3=5, by integer addition. <answer>5</answer>",
        "<coverage_report><missing_obligation>NONE</missing_obligation>"
        "<reason>Independently checking 2+3 yields 5.</reason>"
        "<coverage_status>sufficient</coverage_status></coverage_report>",
        "<answer>5</answer>",
    ])
    config = AgentConfig(ensemble_enabled=False, fast_first_solve=True, math_heuristics_enabled=False)
    result = ReasoningAgent(client=client, config=config).solve("Evaluate 2+3.", {"idx": "unknown"})
    assert result["final_response"] == "5"
    formal = [c for c in client.calls if c["request_label"] in {"reasoner_round_1", "reasoner_round_2"}]
    assert [c["thinking_mode"] for c in formal] == [False, True]
    assert "identity was not proved" in str(formal[1])
    assert result["rounds"] == 2


def test_review_feedback_reaches_standard_messages_without_state_extension():
    client = Client(["A corrected derivation."])
    config = AgentConfig(control_feedback_in_messages=True)
    agent = SimpleNamespace(client=client, config=config)
    feedback = {"coverage_status": "insufficient", "missing": "A reverse implication is missing.",
                "reason": "Only necessity was established."}
    _request_reasoner(agent=agent, problem="Prove an equivalence.", round_number=3,
                      messages=[{"role": "system", "content": "Solve."},
                                {"role": "user", "content": "Prove an equivalence."},
                                {"role": "assistant", "content": "Necessity."}],
                      latest_coverage_check=feedback, deadline_at=time.monotonic() + 500)
    assert "reverse implication" in client.calls[0]["messages"][0]["content"]
    assert "Only necessity" in client.calls[0]["messages"][0]["content"]


def test_single_compute_executes_real_code_without_discarded_warmup():
    client = Client(["<python_code>\nfrom fractions import Fraction\nprint(Fraction(2, 7) + Fraction(3, 7))\n</python_code>"])
    config = AgentConfig(compute_single_fast=True)
    result = PersistentComputeSolver(client, config).solve(
        problem="Add two rational numbers.", task="Compute 2/7 + 3/7 exactly.",
        output_spec="One rational value.", done_when="Use exact arithmetic.", remaining_seconds=30)
    assert result["status"] == "executed"
    assert "5/7" in str(result)
    assert len(client.calls) == 1
    assert client.calls[0]["thinking_mode"] is False


def test_compact_recovery_keeps_native_payload_and_restores_auto_after_tool():
    problem = "Count pairs of distinct integers from 1 through 12."
    arguments = {"problem": problem, "task": "Evaluate 12*11//2 exactly.",
                 "output_spec": "Integer count and the expression used.",
                 "constraints": "Unordered pairs; no repeated element."}
    call = {"id": "count", "type": "function", "function": {
        "name": "compute_agent", "arguments": json.dumps(arguments)}}
    client = Client([
        {"choices": [{"message": {"content": "", "tool_calls": [call]},
                      "finish_reason": "tool_calls"}]},
        "The exact count is 66. <answer>66</answer>",
    ])
    config = AgentConfig(reasoner_compact_tool_call=True, math_heuristics_enabled=False)
    state = initial_solve_state({})
    state.update(used_reasoning_rounds=1, reasoner_tool_route_recovery_pending=True,
                 reasoning_messages=[{"role": "system", "content": "Solve."},
                                     {"role": "user", "content": problem},
                                     {"role": "assistant", "content": "I will compute the count."}])
    before = deepcopy(state)
    response, _, report = ReasonerAgent(client, config).reason(problem, state)
    assert response.tool_calls[0]["function"]["arguments"] == json.dumps(arguments)
    assert client.calls[0]["thinking_mode"] is False
    assert client.calls[0]["tool_choice"]["function"]["name"] == "compute_agent"
    assert client.calls[0]["max_tokens"] == 2048
    assert state == before
    assert "本轮用于落实" not in report["conversation_messages"][0]["content"]
    state.update(used_reasoning_rounds=2, reasoner_tool_route_recovery_pending=False,
                 reasoning_messages=report["conversation_messages"] + [
                     {"role": "tool", "tool_call_id": "count", "content": "66"}])
    ReasonerAgent(client, config).reason(problem, state)
    assert client.calls[1]["tool_choice"] == "auto"
    assert client.calls[1]["thinking_mode"] is True
    assert client.calls[1]["max_tokens"] == 5000
    assert [m["role"] for m in client.calls[1]["messages"]] == [
        "system", "user", "assistant", "assistant", "tool"]


def test_certificate_audit_receives_prior_tool_evidence_and_stays_fail_closed():
    from math_agent.agent_algorithms.agents.thinking.coverage_check import CoverageCheckerAgent
    client = Client(["<coverage_report><missing_obligation>The domain was not checked.</missing_obligation>"
                     "<reason>The identity alone leaves the domain unresolved.</reason>"
                     "<coverage_status>insufficient</coverage_status></coverage_report>",
                     "malformed audit"])
    checker = CoverageCheckerAgent(client, AgentConfig(coverage_certificate_audit=True))
    history = [{"role": "assistant", "content": "f(x)-m=(x-a)^2/x."},
               {"role": "tool", "tool_call_id": "verify", "content": "identity residual=0"}]
    result = checker.check("Find the minimum.", "Candidate m.", history)
    assert result["coverage_status"] == "insufficient"
    assert "identity residual=0" in client.calls[0]["messages"][1]["content"]
    assert checker.check("Find the minimum.", "Candidate m.", history)["status"] == "unavailable"


def test_slow_injected_client_preserves_formatter_window():
    class SlowClient:
        def chat(self, **kwargs):
            time.sleep(.25)
            return "Partial derivation."
    durations = {}
    for previous_rounds in (0, 2):
        for strict in (False, True):
            config = AgentConfig(strict_action_deadline=strict, reasoner_request_timeout_seconds=1,
                                 math_heuristics_enabled=False)
            state = initial_solve_state({})
            state.update(used_reasoning_rounds=previous_rounds, reasoning_started_at=time.monotonic(),
                         reasoning_deadline_at=time.monotonic() + .04,
                         reasoning_messages=([
                             {"role": "system", "content": "Solve."},
                             {"role": "user", "content": "A generic problem."},
                             {"role": "assistant", "content": "Partial work."},
                         ] if previous_rounds else []))
            started = time.monotonic()
            result = reason_node(SimpleNamespace(client=SlowClient(), config=config),
                                 {"problem": "A generic problem.", "solve_state": state})
            durations[previous_rounds, strict] = time.monotonic() - started
            if strict:
                assert result["solve_state"]["deadline_forced"]
            else:
                assert result["solve_state"]["request_completed_after_deadline"]
        assert durations[previous_rounds, False] >= .24
        assert durations[previous_rounds, True] < .18
