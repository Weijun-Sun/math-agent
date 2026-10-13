from copy import deepcopy
from types import SimpleNamespace
from unittest.mock import patch

from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_ability.math_heuristics.router import (
    index, prepare_hint, record_turn, open_tool_transaction,
)
from math_agent.agent_algorithms.agents.thinking.reason_agent import ReasonerAgent
from math_agent.agent_algorithms.agents.thinking.thinking_workflow import _request_reasoner


def test_understanding_and_open_tool_transaction_abstain():
    config = AgentConfig()
    problem = "Count permutations on a grid with adjacent constraints."
    assert prepare_hint(problem, {"used_reasoning_rounds": 0}, config)[0] == ""
    assert prepare_hint(
        problem,
        {"used_reasoning_rounds": 1, "pending_tool_calls": [{"id": "call_1"}]},
        config,
    )[0] == ""


def test_formal_request_gets_one_optional_method_hint():
    config = AgentConfig()
    hint, route = prepare_hint(
        "Count permutations on a grid with adjacent constraints.",
        {"used_reasoning_rounds": 1, "problem_modeling": "finite adjacency count"},
        config,
    )
    assert route["decision"] == "INJECT"
    assert "<math_heuristic_hint>" in hint
    assert "boundary-connectivity-state" in hint


def test_hint_is_not_persisted_as_a_reasoning_turn():
    config = AgentConfig()
    hint, route = prepare_hint(
        "Count permutations on a grid with adjacent constraints.",
        {"used_reasoning_rounds": 1, "problem_modeling": "finite adjacency count"},
        config,
    )
    state = {"used_reasoning_rounds": 1, "math_heuristic_state": {}}
    updated = record_turn(state, "I will inspect the boundary state.", "stop", route)
    assert "<math_heuristic_hint>" not in str(updated)
    assert hint


def test_corpus_index_allows_abstention_and_uses_local_catalog():
    result = index().search("A vague mathematical question.")
    assert result["decision"] == "NONE"
    assert len(index().skills) >= 30


def test_request_hint_is_temporary_across_real_reasoner_calls():
    class Client:
        def __init__(self):
            self.calls = []

        def chat(self, **kwargs):
            self.calls.append(deepcopy(kwargs))
            return "The adjacency model is now explicit."

    client = Client()
    agent = ReasonerAgent(client, AgentConfig())
    problem = "Count permutations on a grid with adjacent constraints."
    state = {"used_reasoning_rounds": 1, "reasoning_messages": [
        {"role": "system", "content": "Solve the problem."},
        {"role": "user", "content": problem},
    ]}
    _, _, first = agent.reason(problem, state)
    assert "math_heuristic_hint" in str(client.calls[0]["messages"])
    assert "math_heuristic_hint" not in str(first["conversation_messages"])
    history = record_turn(state, "The adjacency model is now explicit.", "stop", first["math_heuristic_route"])
    next_state = {**state, "used_reasoning_rounds": 2,
                  "reasoning_messages": first["conversation_messages"], "math_heuristic_state": history}
    agent.reason(problem, next_state)
    assert "math_heuristic_hint" not in str(client.calls[1]["messages"])
    assert "tools" in client.calls[0]


def test_worker_receives_router_history_without_inserting_messages():
    state = {"math_heuristic_state": {"turns": [{"text": "Already progressing."}]},
             "problem_modeling": "finite adjacency", "compute_last_error": "sandbox_execution_timeout"}
    agent = SimpleNamespace(client=SimpleNamespace(), config=AgentConfig())
    with patch.object(ReasonerAgent, "reason", return_value=("reply", "output", {})) as reason:
        _request_reasoner(agent=agent, problem="original", round_number=3,
                          messages=[{"role": "user", "content": "original"}], heuristic_context=state)
    passed = reason.call_args.args[1]
    assert passed["math_heuristic_state"] == state["math_heuristic_state"]
    assert passed["compute_last_error"] == state["compute_last_error"]
    assert len(passed["reasoning_messages"]) == 1


def test_multiple_native_calls_require_all_results_before_injection():
    calls = {"role": "assistant", "tool_calls": [{"id": "a"}, {"id": "b"}]}
    messages = [calls, {"role": "tool", "tool_call_id": "a", "content": "done"}]
    assert open_tool_transaction(messages)
    messages.append({"role": "tool", "tool_call_id": "b", "content": "done"})
    assert not open_tool_transaction(messages)
    assert open_tool_transaction([calls, {"role": "user", "content": "interrupt"}, *messages[1:]])


def test_failure_hint_is_not_repeated_and_does_not_interrupt_progress():
    problem = "Count permutations on a grid with adjacent constraints."
    state = {"used_reasoning_rounds": 4, "compute_last_error": "sandbox_execution_timeout",
             "reasoning_messages": [
                 {"role": "assistant", "tool_calls": [{"id": "failure_1"}]},
                 {"role": "tool", "tool_call_id": "failure_1", "content": "timed out"},
             ]}
    hint, route = prepare_hint(problem, state, AgentConfig())
    assert hint and route["reason"] == "compute_failure"
    history = record_turn(state, "A smaller representation is available.", "stop", route)
    state.update(used_reasoning_rounds=7, math_heuristic_state=history)
    assert prepare_hint(problem, state, AgentConfig())[0] == ""
    state["math_heuristic_state"] = {}
    state["reasoning_messages"].append({"role": "assistant", "content": "The computation is progressing."})
    assert prepare_hint(problem, state, AgentConfig())[0] == ""


def test_stall_needs_two_rounds_on_the_same_actual_bottleneck():
    problem = "Count permutations on a grid with adjacent constraints."
    state = {"used_reasoning_rounds": 4, "stagnation_recovery_requested": True,
             "math_heuristic_state": {"turns": [
                 {"text": "Still unresolved adjacency count; the search space is too large.", "bottleneck": "adjacency count"},
             ]}}
    assert prepare_hint(problem, state, AgentConfig())[0] == ""
    state["math_heuristic_state"]["turns"].append(
        {"text": "Stuck on the adjacency count with too many cases.", "bottleneck": "adjacency count"})
    assert prepare_hint(problem, state, AgentConfig())[1]["reason"] == "repeated_bottleneck"
    state["math_heuristic_state"]["turns"][1]["bottleneck"] = "different constraint"
    assert prepare_hint(problem, state, AgentConfig())[0] == ""


def test_ready_answer_and_protocol_recovery_never_inject():
    problem = "Count permutations on a grid with adjacent constraints."
    for gate in ({"force_answer_output": True},
                 {"latest_coverage_check": {"coverage_status": "sufficient"}},
                 {"reasoner_tool_route_recovery_pending": True}):
        assert prepare_hint(problem, {"used_reasoning_rounds": 1, **gate}, AgentConfig())[0] == ""


def test_optional_telemetry_cannot_fail_solve_if_library_is_missing():
    with patch("math_agent.agent_ability.math_heuristics.router.index", side_effect=OSError("unavailable")):
        updated = record_turn({}, "actual mathematical progress", "length", {"selected": []})
    assert updated["turns"][0]["text"] == "actual mathematical progress"
    assert updated["latest_frequencies"] == {}


def test_explanatory_function_words_do_not_override_statement_structure():
    problem = "For each permutation a sum of adjacent products is bounded. Find the largest constant."
    modeling = "For all tuples the objective function satisfies constraints. The answer is a function of the size."
    _, route = prepare_hint(problem, {"used_reasoning_rounds": 1, "problem_modeling": modeling}, AgentConfig())
    assert route["selected"][0]["name"] in {"double-counting-averaging", "extremal-bound-witness"}


def test_real_provider_timeout_error_is_a_new_compute_failure():
    state = {"used_reasoning_rounds": 4, "compute_last_error": "timeout: Provider request exceeded the hard timeout",
             "reasoning_messages": [
                 {"role": "assistant", "tool_calls": [{"id": "timeout_1"}]},
                 {"role": "tool", "tool_call_id": "timeout_1", "content": "No result"},
             ]}
    hint, route = prepare_hint("A decimal representation has digits constrained by divisibility.", state, AgentConfig())
    assert hint and route["reason"] == "compute_failure"


def test_no_match_with_skipped_understanding_is_a_valid_none():
    hint, route = prepare_hint("Compute 7+8.", {"used_reasoning_rounds": 1, "problem_modeling": ""}, AgentConfig())
    assert hint == ""
    assert route["decision"] == "NONE" and route["selected"] == []


def test_explicit_arithmetic_domain_beats_generic_function_words():
    problem = (
        r"A function from rational numbers to \mathbb{F}_2 satisfies a relation "
        r"for all admissible inputs. Evaluate a sum of its values."
    )
    _, route = prepare_hint(problem, {"used_reasoning_rounds": 1}, AgentConfig())
    assert route["selected"][0]["name"] == "finite-field-parity-encoding"


def test_generic_word_frequency_does_not_displace_a_specific_domain():
    problem = (
        "Function satisfies for all. " * 12
        + r"The outputs belong to the finite field \mathbb{F}_2."
    )
    selected = index().search(problem)["selected"]
    assert selected[0]["name"] == "finite-field-parity-encoding"


def test_tool_failure_does_not_retrieve_from_old_integer_detour():
    problem = "Compare ratios of five distinct positive real numbers."
    state = {"used_reasoning_rounds": 5, "compute_last_error": "sandbox_execution_timeout",
             "math_heuristic_state": {"turns": [{
                 "text": "integer prime divisor " * 30, "bottleneck": "ratio maximization",
             }]}, "reasoning_messages": [
                 {"role": "assistant", "tool_calls": [{"id": "t", "function": {
                     "name": "compute_agent", "arguments": '{"problem":"five distinct positive real numbers","task":"optimize ratios"}',
                 }}]},
                 {"role": "tool", "tool_call_id": "t", "content": "timeout"},
             ]}
    hint, route = prepare_hint(problem, state, AgentConfig())
    assert hint and route["selected"][0]["name"] == "packing-separation"


def test_negated_structural_words_do_not_become_positive_evidence():
    assert not index().search("该式不具备完全对称性。")['selected']
    assert not index().search("不能假设函数单调，题面没有顺序保持条件。")['selected']
    assert not index().search("The integral has no Fourier transform normalization issue.")['selected']
    assert index().search("It is not a list, but a Fourier transform.")['selected'][0]['name'] == 'analytic-transform-structure'
    assert index().search("No matter how five distinct positive real numbers are given.")['selected'][0]['name'] == 'packing-separation'
