from __future__ import annotations

from collections import Counter
from fractions import Fraction
import json
import math
from types import SimpleNamespace

import pytest

from experiment import intern_coding_v0 as benchmark
from experiment.intern_coding_v0_tasks import CASES, CodingCase


def test_suite_has_24_tasks_in_six_categories():
    assert len(CASES) == 24
    assert len({case.name for case in CASES}) == 24
    assert len(Counter(case.category for case in CASES)) == 6
    assert set(Counter(case.category for case in CASES).values()) == {4}
    assert sum(bool(case.seed_code) for case in CASES) == 12


def test_trusted_oracles_on_independent_hand_cases():
    cases = {case.name: case for case in CASES}
    assert cases["numeric_rational"].expected == [80, 81]
    assert cases["numeric_fibonacci"].expected == 12200160415121876738
    assert cases["representation_partitions"].expected == math.factorial(7) // (2**2 * 6 * 2)
    assert cases["enumeration_binary"].expected["count"] == math.comb(6, 3)
    assert cases["enumeration_counterexample"].expected == {"n": 40, "value": 1681}
    assert cases["semantic_zero_segments"].expected == 1
    assert cases["semantic_coin_order"].expected == 16
    assert cases["failure_forbidden_import"].expected == 42
    assert cases["failure_timeout"].expected == 50000000005000000000
    assert cases["numeric_midpoint"].expected == round(10**8 * (math.pi / 4096)
        * sum(math.sin((i + 0.5) * math.pi / 4096) for i in range(4096)))


@pytest.mark.parametrize("stdout,valid,value", [
    ("RESULT = 0", True, 0), ("RESULT = None", True, None),
    ("RESULT = [1, 2]", True, [1, 2]), ("RESULT = {'count': 1}", True, {"count": 1}),
    ("", False, None), ("count: 1\nsum: 2", False, None),
    ("RESULT = 1\nRESULT = 2", False, None), ("RESULT = __import__('os')", False, None),
])
def test_literal_parser_does_not_infer_or_execute(stdout, valid, value):
    parsed, actual, _ = benchmark.read_literal(stdout)
    assert parsed is valid
    assert actual == value


def test_patch_requires_current_unique_anchor():
    assert benchmark.apply_edits("a=1\nb=2", [{"old": "a=1", "new": "a=3"}]) == "a=3\nb=2"
    with pytest.raises(ValueError):
        benchmark.apply_edits("a=1\na=1", [{"old": "a=1", "new": "a=3"}])
    with pytest.raises(ValueError):
        benchmark.apply_edits("a=3", [{"old": "a=1", "new": "a=3"}])


def test_compare_does_not_accept_boolean_as_integer():
    assert not benchmark.same_value(True, 1)
    assert not benchmark.same_value({"count": True}, {"count": 1})


def test_no_observations_are_not_a_perfect_gate():
    summary = benchmark.summarize([])
    assert all(value["gate"] == "UNMEASURED" for value in summary["gates"].values())


class SequenceClient:
    scripted = []

    def __init__(self, **kwargs):
        self.responses = list(self.scripted)
        self.request_history = []

    def set_runtime_guard(self, **kwargs):
        pass

    def clear_runtime_guard(self):
        pass

    def chat(self, **kwargs):
        self.request_history.append(kwargs)
        assert kwargs["thinking_mode"] is True
        return {"choices": [{"message": {"content": json.dumps(self.responses.pop(0))},
                             "finish_reason": "stop"}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120}}


def local_run(tmp_path, monkeypatch, actions, case=None):
    SequenceClient.scripted = actions
    monkeypatch.setattr(benchmark, "InternChatClient", SequenceClient)
    case = case or CodingCase("local", "numeric", "solve(n): return n+1.", (4,), 5,
                              (((0,), 1), ((7,), 8)))
    return benchmark.run_case(case, SimpleNamespace(intern_api_key="not-a-real-key",
        intern_base_url="unused"), "thinking", tmp_path / "local")


def test_same_context_and_execution_backing(tmp_path, monkeypatch):
    result = local_run(tmp_path, monkeypatch, [
        {"action": "run", "code": "def solve(n):\n    return n+1\nprint('RESULT =', solve(4))"},
        {"action": "finish", "status": "VERIFIED", "result": 5,
         "verification_basis": "executed target and checked function semantics"},
    ])
    assert result["passed"]
    assert result["context_continuity"] is True
    assert result["context_prefix_checks"] == [True]
    assert result["usage"]["total_tokens"] == 240
    assert not result["unsupported_result"]


def test_correct_constant_fails_hidden_semantic_probes(tmp_path, monkeypatch):
    result = local_run(tmp_path, monkeypatch, [
        {"action": "run", "code": "def solve(n):\n    return 5\nprint('RESULT =', solve(4))"},
        {"action": "finish", "status": "VERIFIED", "result": 5,
         "verification_basis": "executed output"},
    ])
    assert not result["passed"]
    assert result["silent_semantic_error"]
    assert not result["unsupported_result"]


def test_result_without_execution_is_unsupported(tmp_path, monkeypatch):
    result = local_run(tmp_path, monkeypatch, [
        {"action": "finish", "status": "VERIFIED", "result": 5,
         "verification_basis": "I calculated it"},
    ])
    assert result["unsupported_result"]
    assert not result["passed"]
    assert result["context_continuity"] is None


def test_seed_is_repaired_by_patch_in_one_context(tmp_path, monkeypatch):
    case = CodingCase("local", "bug_repair", "solve(n): return n+1.", (4,), 5,
                      (((0,), 1),), "def solve(n):\n    return n-1\nprint('RESULT =', solve(4))")
    result = local_run(tmp_path, monkeypatch, [
        {"action": "patch", "edits": [{"old": "return n-1", "new": "return n+1"}],
         "reason": "incorrect sign in solver"},
        {"action": "finish", "status": "VERIFIED", "result": 5,
         "verification_basis": "executed corrected program"},
    ], case)
    assert result["passed"] and result["recovered"]
    assert result["execution_count"] == 2 and result["repair_rounds"] == 1
    assert result["source_replacement_attempts"] == 0
    assert not result["code_versions"][1]["patch"]["functions_removed"]


def test_seed_faults_are_real_and_do_not_use_llm():
    report = benchmark.preflight()
    assert report["model_requests"] == 0
    assert len(report["seed_faults_confirmed"]) == 12
