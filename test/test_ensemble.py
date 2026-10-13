from copy import deepcopy
from types import SimpleNamespace
import threading

import pytest

from math_agent.agent_algorithms.config import AgentConfig
from math_agent.agent_algorithms.ensemble import (
    equivalence_key, extract_submission, group_answers, vote_decision,
    review_materials, solve_ensemble,
)
from request_budget import BudgetedChatClient


@pytest.mark.parametrize("left,right", [
    ("1/2", "0.5"), (r"\frac{2}{4}", "1/2"),
    (r"\sqrt{8}", r"2\sqrt{2}"), ("(1+2)/6", "0.5"),
    (r"\boxed{\frac{1}{2}}", "1/2"), ("{1,2}", "{2,1}"),
    ("A,C", "CA"), ("正确", "true"), ("ABCD", "D,C,B,A"),
])
def test_exact_equivalence(left, right):
    assert equivalence_key(left) == equivalence_key(right)


@pytest.mark.parametrize("left,right", [
    ("0.333333", "1/3"), ("(1,2)", "(2,1)"),
    ("1,2", "1"), ("AC", "A"), ("{1,2}", "(1,2)"),
    ("x", "-x"), ("[1,2]", "(1,2)"),
])
def test_non_equivalent_objects_never_collapse(left, right):
    assert equivalence_key(left) != equivalence_key(right)


@pytest.mark.parametrize("value", ["", "UNDETERMINED", "UNKNOWN", "I think the answer is 3.",
                                    "我不知道，但是猜3", "<answer></answer>"])
def test_explanations_and_absent_answers_do_not_vote(value):
    assert not extract_submission(value)


@pytest.mark.parametrize("answers,decision", [
    (["5"] * 4, "majority"), (["5", "5", "5", "6"], "majority"),
    (["5", "5", "6", "6"], "arbitration"),
    (["5", "5", "6", "7"], "arbitration"),
    (["5", "", "UNKNOWN", ""], "majority"),
    (["5", "6", "", ""], "arbitration"),
    (["5", "5", "6", ""], "majority"),
    ([""] * 4, "draft_fallback"),
])
def test_selective_review_policy(answers, decision):
    groups = group_answers([{"lane_id": i, "final_response": a} for i, a in enumerate(answers)])
    assert vote_decision(groups)[0] == decision


def test_material_limits_and_exact_group_votes():
    lanes = [{"lane_id": i, "final_response": "1/2",
              "reasoning_messages": [{"role": "assistant", "content": "x" * 20000},
                                     {"role": "tool", "content": "exact rational: 1/2"}]}
             for i in range(4)]
    data = review_materials("Original question", group_answers(lanes), lanes)
    group = data["candidate_groups"][0]
    assert group["votes"] == 4
    assert len(group["solutions"]) == 2
    assert all(len(x["body"]) <= 6000 for x in group["solutions"])
    assert all("exact rational: 1/2" in x["body"] for x in group["solutions"])


class ReviewClient:
    def __init__(self, answer="9"):
        self.calls = []
        self.answer = answer

    def chat(self, **kwargs):
        self.calls.append(deepcopy(kwargs))
        return f"Independent correction. <answer>{self.answer}</answer>"


def fake_lanes(monkeypatch, answers):
    counter, lock = iter(range(4)), threading.Lock()
    barrier = threading.Barrier(4)
    configs = []
    class Lane:
        def __init__(self, client, config, shared_budget):
            with lock:
                self.i = next(counter)
                configs.append(config)
            self.client = client
            self.budget = shared_budget

        def solve(self, problem, metadata):
            # Fails if the implementation silently serializes its four lanes.
            barrier.wait(timeout=5)
            self.budget.admit(f"lane_{self.i}")
            return {"final_response": answers[self.i], "status": "success", "rounds": 1,
                    "reasoning_messages": [{"role": "system", "content": "Solve."},
                                           {"role": "user", "content": problem},
                                           {"role": "assistant", "content": f"Partial derivation {self.i}."}]}
    monkeypatch.setattr("user_agent.ReasoningAgent", Lane)
    return configs


def test_parallel_majority_needs_no_extra_request(monkeypatch):
    configs = fake_lanes(monkeypatch, ["1/2", "0.5", r"\frac{2}{4}", "3"])
    client = ReviewClient()
    agent = SimpleNamespace(client=BudgetedChatClient(client), config=AgentConfig())
    result = solve_ensemble(agent, "Find a rational number.", {"idx": "unseen", "answer": "secret"})
    assert result["final_response"] == "1/2"
    assert not result["ensemble"]["review_used"]
    assert not client.calls
    assert result["request_budget"]["used"] == 4
    assert len(result["ensemble"]["lanes"]) == 4
    assert all(not c.ensemble_enabled and c.strict_action_deadline for c in configs)
    assert all(c.reasoner_temperature == .7 for c in configs)
    assert all(c.reasoner_first_round_max_tokens == 4096 and c.reasoner_max_tokens == 4096
               and c.reasoner_forced_tool_max_tokens == 4096 for c in configs)
    original = AgentConfig()
    assert all(c.ensemble_review_max_tokens == original.ensemble_review_max_tokens for c in configs)
    assert all(c.compute_coding_max_tokens == original.compute_coding_max_tokens for c in configs)


def test_tie_reviews_once_and_can_correct_all_candidates(monkeypatch):
    fake_lanes(monkeypatch, ["5", "5", "6", "6"])
    client = ReviewClient("9")
    result = solve_ensemble(SimpleNamespace(client=BudgetedChatClient(client), config=AgentConfig()),
                            "Compute an unseen value.", {"idx": "unknown"})
    assert result["final_response"] == "9"
    assert result["ensemble"]["decision"] == "arbitration"
    assert result["request_budget"]["used"] == 5
    assert len(client.calls) == 1
    assert client.calls[0]["thinking_mode"] is False
    assert client.calls[0]["max_tokens"] == 5000
    assert client.calls[0]["temperature"] == .2
    assert "Compute an unseen value." in str(client.calls[0]["messages"])
    assert [m["role"] for m in result["reasoning_messages"]] == ["system", "user", "assistant"]


def test_no_votes_reviews_drafts_instead_of_fabricating_a_majority(monkeypatch):
    fake_lanes(monkeypatch, ["UNDETERMINED"] * 4)
    client = ReviewClient("7")
    result = solve_ensemble(SimpleNamespace(client=BudgetedChatClient(client), config=AgentConfig()),
                            "An unseen question", {"idx": "unknown"})
    assert result["final_response"] == "7"
    assert result["ensemble"]["decision"] == "draft_fallback"
    assert "unfinished_drafts" in client.calls[0]["messages"][1]["content"]
    assert len(client.calls) == 1


def test_review_failure_is_recorded_and_does_not_claim_majority(monkeypatch):
    fake_lanes(monkeypatch, ["5", "5", "6", "6"])
    client = ReviewClient("UNDETERMINED")
    result = solve_ensemble(SimpleNamespace(client=BudgetedChatClient(client), config=AgentConfig()),
                            "An unseen question", {"idx": "unknown"})
    assert result["ensemble"]["decision"] == "arbitration_fallback"
    assert result["final_response"] in {"5", "6"}
    assert len(client.calls) == 1


def test_official_entry_reuses_budget_proxy_and_filters_answer_metadata(monkeypatch):
    from user_agent import ReasoningAgent
    agent = ReasoningAgent(client=ReviewClient())
    assert agent.config.ensemble_enabled
    captured = {}
    def solve(agent, problem, metadata):
        captured.update(metadata)
        child = ReasoningAgent(client=agent.client, config=AgentConfig())
        assert child.client is agent.client
        return {"final_response": "x", "idx": metadata["idx"]}
    monkeypatch.setattr("math_agent.agent_algorithms.ensemble.solve_ensemble", solve)
    assert agent.solve("Unseen", {"idx": "x", "reference_answer": "SECRET"})["final_response"] == "x"
    assert "reference_answer" not in captured


def test_late_review_reply_is_discarded_without_blocking():
    import time
    from math_agent.agent_algorithms.ensemble import _bounded_review
    from request_budget import ProblemRequestBudget
    release = threading.Event()
    class BlockingClient:
        def chat(self, **kwargs):
            release.wait(5)
            return "<answer>3</answer>"
    started = time.monotonic()
    try:
        with pytest.raises(TimeoutError):
            _bounded_review(BudgetedChatClient(BlockingClient()), [], started + .05,
                            AgentConfig(), ProblemRequestBudget(100, 95))
        assert time.monotonic() - started < 1
    finally:
        release.set()
