from copy import deepcopy

from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.agents.thinking.reason_agent import ReasonerAgent
from math_agent.agent_ability.math_heuristics.router import prepare_hint, record_turn


class Client:
    def __init__(self, response):
        self.response = response
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(deepcopy(kwargs))
        return self.response


def test_native_only_never_executes_structured_text_as_a_call():
    text = '<tool_call>{"name":"compute_agent","arguments":{"problem":"...","task":"**","output_spec":"...","constraints":"..."}}</tool_call>'
    client = Client(text)
    state = {"used_reasoning_rounds": 2, "reasoning_messages": [
        {"role": "system", "content": "Solve."}, {"role": "user", "content": "Compute a value."},
    ]}
    _, _, report = ReasonerAgent(client, AgentConfig()).reason("Compute a value.", state)
    assert report["pending_tool_calls"] == []
    assert not report["conversation_messages"][-1].get("tool_calls")
    assert "<tool_call>" in report["conversation_messages"][-1]["content"]


def test_empty_stop_recovery_is_temporary_and_does_not_force_a_tool():
    client = Client("A mathematical step.")
    messages = [{"role": "system", "content": "Solve."}, {"role": "user", "content": "Compute a value."},
                {"role": "assistant", "content": "The last completed analysis."}]
    state = {"used_reasoning_rounds": 3, "reasoner_empty_response_streak": 1, "reasoning_messages": messages}
    _, _, report = ReasonerAgent(client, AgentConfig()).reason("Compute a value.", state)
    assert client.calls[0]["messages"][-1]["role"] == "user"
    assert "继续求解原题" in client.calls[0]["messages"][-1]["content"]
    assert client.calls[0]["tool_choice"] == "auto"
    assert all("继续求解原题" not in message.get("content", "") for message in report["conversation_messages"])
    assert messages == state["reasoning_messages"]


def test_new_failure_can_reuse_a_relevant_hint_but_has_a_repeat_cap():
    problem = "Count permutations on a narrow grid with adjacent constraints."
    state = {"used_reasoning_rounds": 5, "compute_last_error": "sandbox_execution_timeout",
             "reasoning_messages": [
                 {"role": "assistant", "tool_calls": [{"id": "failed_2"}]},
                 {"role": "tool", "tool_call_id": "failed_2", "content": "timeout"}],
             "math_heuristic_state": {"injected_names": ["boundary-connectivity-state"],
                                      "injection_counts": {"boundary-connectivity-state": 1}, "last_injected_round": 1}}
    hint, route = prepare_hint(problem, state, AgentConfig())
    assert hint and route["selected"][0]["name"] == "boundary-connectivity-state"
    state["math_heuristic_state"] = record_turn(state, "Change the boundary representation.", "stop", route)
    state["used_reasoning_rounds"] = 8
    state["reasoning_messages"][0]["tool_calls"][0]["id"] = "failed_3"
    state["reasoning_messages"][1]["tool_call_id"] = "failed_3"
    assert prepare_hint(problem, state, AgentConfig())[0] == ""


def test_successful_tool_result_is_consumed_before_old_stall_causes_a_hint():
    state = {"used_reasoning_rounds": 5, "reasoning_messages": [
        {"role": "assistant", "tool_calls": [{"id": "done"}]},
        {"role": "tool", "tool_call_id": "done", "content": "exact result"}],
        "math_heuristic_state": {"turns": [
            {"text": "Stuck on frontier states.", "bottleneck": "frontier"},
            {"text": "Still unresolved frontier states.", "bottleneck": "frontier"}]}}
    hint, route = prepare_hint("Count Hamiltonian paths on a grid.", state, AgentConfig())
    assert not hint and route["reason"] == "consume_tool_result"


def test_observed_stall_does_not_require_explicit_stuck_wording():
    state = {"used_reasoning_rounds": 5, "stagnation_recovery_requested": True,
             "math_heuristic_state": {"turns": [
                 {"text": "The boundary connectivity state needs a representation.", "bottleneck": "frontier state"},
                 {"text": "The frontier state has unresolved boundary connectivity.", "bottleneck": "frontier state"}]}}
    hint, route = prepare_hint("Count Hamiltonian paths on a grid.", state, AgentConfig())
    assert hint and route["reason"] == "repeated_bottleneck"
    state["stagnation_recovery_requested"] = False
    assert prepare_hint("Count Hamiltonian paths on a grid.", state, AgentConfig())[0] == ""
