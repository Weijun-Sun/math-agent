from __future__ import annotations

import json
import time
from types import SimpleNamespace
from typing import Any

import pytest

from math_agent.agent_algorithms.agents.thinking.compute_agent.check_result import (
    PASS, REPAIR_CODE, ValidationResult,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import (
    ComputeAgent, ComputeSolver, _declared_unresolved_output, _output_contract_error,
    _parse_self_verification,
    _josephus_semantic_issue, _requires_executable_smoke_test,
    _unresolved_modeling_ambiguity,
    extract_modeling_result, extract_python_code,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
    ComputeAgentTool, ComputeWorkflow,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import CodeSandbox
from math_agent.agent_algorithms.agents.thinking.compute_agent.deterministic_check import deterministic_code_check
from math_agent.agent_algorithms.state import reset_runtime_event_sink, set_runtime_event_sink


MODEL = "<modeling_result>Target: exact integer sum. Representation: int. No ambiguity.</modeling_result>"
VERIFY = "<verify_result><reason>Full task and sandbox output agree.</reason><status>PASS</status></verify_result>"


def code(source: str) -> str:
    return f"<python_code>{source}</python_code>"


class FakeClient:
    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.labels: list[str] = []
        self.messages: list[list[dict[str, Any]]] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.labels.append(str(kwargs.get("request_label")))
        self.messages.append([dict(message) for message in kwargs["messages"]])
        if not self.responses:
            raise AssertionError("unexpected model request")
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        content, reason = response if isinstance(response, tuple) else (response, "stop")
        return {"choices": [{"message": {"content": content}, "finish_reason": reason}], "usage": {}}


def config(**changes: Any) -> SimpleNamespace:
    base = dict(intern_model="fake", compute_timeout_seconds=2,
                compute_max_code_repairs=3, compute_max_model_revisions=1,
                compute_max_total_requests=11, compute_session_max_chars=30000)
    base.update(changes)
    return SimpleNamespace(**base)


def solve(client: FakeClient, **options: Any) -> dict[str, Any]:
    return ComputeSolver(client=client, config=config(**options)).solve(
        problem="Compute 2 + 3.", task="Return the exact sum.")


def test_parsers_and_ambiguity() -> None:
    assert extract_modeling_result(MODEL).startswith("Target:")
    assert extract_python_code(code("print(5)")) == "print(5)"
    assert extract_python_code("```python\nprint(5)\n```") == ""
    assert _unresolved_modeling_ambiguity("Modeling Ambiguity: No remaining ambiguity.") == ""
    assert "unresolved" in _unresolved_modeling_ambiguity("Modeling Ambiguity: unresolved endpoints")
    assert _declared_unresolved_output("answer = unresolved\n") == "unresolved"
    assert _declared_unresolved_output("answer = no solution\n") == "no solution"
    assert _declared_unresolved_output("result: none\n") == "none"
    assert _declared_unresolved_output("diagnostic\nresult: insufficient_input") == "insufficient_input"
    assert _declared_unresolved_output("answer = 5\n") == ""
    assert _output_contract_error("answer = 5\n") == ""
    assert _output_contract_error("debug\nanswer = 5\n")
    assert _output_contract_error("result = 5\n")
    assert _output_contract_error(
        "answer = 5\ndiagnosis = verifier_invalid\n",
        "Return answer and diagnosis = label.",
    ) == ""


def test_explicit_unresolved_output_is_fail_closed() -> None:
    client = FakeClient([
        MODEL,
        code("assert 1 + 1 == 2\nprint('answer = unresolved')"),
    ])
    result = solve(client)
    assert result["status"] == "unresolved"
    assert result["result"] == ""
    assert result["rejection_reason"] == "compute_agent_declared_unresolved:unresolved"
    assert result["execution_ok"] is True
    assert client.labels == ["compute_modeling", "compute_coding"]


def test_missing_answer_is_repaired_in_the_same_session() -> None:
    client = FakeClient([
        MODEL,
        code("assert 1 + 1 == 2\nprint('debug only')"),
        VERIFY,
        code("assert 1 + 1 == 2\nprint('answer =', 2 + 3)"),
        VERIFY,
    ])
    result = solve(client)
    assert result["status"] == "validated"
    assert result["result"] == "answer = 5"
    assert result["code_repair_count"] == 1
    assert client.labels == [
        "compute_modeling", "compute_coding", "compute_verify",
        "compute_code_repair", "compute_verify",
    ]


def test_truncated_model_recovered_and_verified() -> None:
    client = FakeClient([
        ("<modeling_result>The exact sum has finite integer state. The final clause is and", "length"),
        code("print('answer =', 2 + 3)"), VERIFY,
    ])
    result = solve(client)
    assert result["status"] == "validated"
    assert result["result"] == "answer = 5"
    assert next(e for e in result["events"] if e["event_type"] == "compute_modeling_completed")["parse_mode"] == "truncated_open_tag"


def test_persistent_model_tool_execution_and_verify() -> None:
    client = FakeClient([MODEL, code("print('answer =', 2 + 3)"), VERIFY])
    result = solve(client)
    assert result["status"] == "validated"
    assert result["execution_ok"] and result["returncode"] == 0
    assert result["validation"]["checks"][-1] == "code_agent_self_verified"
    assert client.labels == ["compute_modeling", "compute_coding", "compute_verify"]
    verification_request = client.messages[2]
    assert MODEL in verification_request[2]["content"]
    call = next(message for message in verification_request if message.get("tool_calls"))
    tool = next(message for message in verification_request if message["role"] == "tool")
    assert tool["tool_call_id"] == call["tool_calls"][0]["id"]
    assert '"returncode": 0' in tool["content"] and "answer = 5" in tool["content"]
    assert len(result["attempts"]) == 1


def test_compaction_keeps_current_program_and_its_sandbox_reply() -> None:
    agent = ComputeAgent(client=object(), model="fake", max_session_chars=8000)
    session = agent.start_session(
        problem="P", task="T", system_prompt="engineer",
        modeling_prompt="<problem>P</problem><compute_task>T</compute_task>",
    )
    session.messages.append({"role": "assistant", "content": "<modeling_result>int IDs</modeling_result>"})
    for index in range(12):
        session.messages.extend([
            {"role": "user", "content": f"old attempt {index} " + "x" * 360},
            {"role": "assistant", "content": f"old answer {index} " + "y" * 360},
        ])
    session.messages.extend([
        {"role": "assistant", "content": "<python_code>print(42)</python_code>",
         "tool_calls": [{"id": "run_current", "type": "function",
                         "function": {"name": "sandbox_execute", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "run_current", "content": "traceback for current program"},
        {"role": "user", "content": "VERIFY format retry " + "z" * 3000},
        {"role": "assistant", "content": "incomplete verify reply " + "q" * 1700},
    ])

    agent._trim_session_messages(session, request_label="compute_verify")
    messages = session.messages
    assert sum(len(json.dumps(item, ensure_ascii=False)) for item in messages) <= 8000
    assert [item["role"] for item in messages[:3]] == ["system", "user", "assistant"]
    assert "int IDs" in messages[2]["content"]
    current = next(i for i, item in enumerate(messages) if "print(42)" in item["content"])
    assert messages[current + 1]["role"] == "tool"
    assert messages[current + 1]["tool_call_id"] == "run_current"
    assert messages[-1]["content"].startswith("incomplete verify reply")


def test_compaction_bounds_required_skill_context_without_losing_contract() -> None:
    agent = ComputeAgent(client=object(), model="fake", max_session_chars=8000)
    session = agent.start_session(
        problem="authoritative problem " + "P" * 2200,
        task="return the exact target",
        context="optional Skill context " + "S" * 12000,
        system_prompt="system instructions " + "I" * 5000,
        modeling_prompt=(
            "<problem>authoritative problem " + "P" * 2200 + "</problem>"
            "<compute_task>return the exact target</compute_task>"
            "<context>optional Skill context " + "S" * 12000 + "</context>"
        ),
    )
    session.messages.extend([
        {"role": "assistant", "content": "<modeling_result>" + "M" * 5000 + "</modeling_result>"},
        {"role": "user", "content": "repair evidence " + "E" * 4000},
        {"role": "assistant", "content": "<python_code>print('answer = 5')</python_code>",
         "tool_calls": [{"id": "run_current", "type": "function",
                         "function": {"name": "sandbox_execute", "arguments": "{}"}}]},
        {"role": "tool", "tool_call_id": "run_current", "content": "answer = 5"},
        {"role": "user", "content": "VERIFY " + "V" * 3000},
    ])

    agent._trim_session_messages(session, request_label="compute_verify")
    messages = session.messages
    assert sum(len(json.dumps(item, ensure_ascii=False)) for item in messages) <= 8000
    contract = next(item for item in messages if item["role"] == "user" and "<problem>" in item["content"])
    assert "authoritative problem" in contract["content"]
    assert "<compute_task>" in contract["content"]
    code = next(item for item in messages if "<python_code>" in item["content"])
    assert "print('answer = 5')" in code["content"]


def test_second_compute_task_starts_a_fresh_context() -> None:
    client = FakeClient([
        MODEL, code("print('answer =', 2 + 3)"), VERIFY,
        MODEL, code("print('answer =', 4 + 3)"), VERIFY,
    ])
    solver = ComputeSolver(client=client, config=config())
    assert solver.solve(problem="FIRST_TASK", task="Return 5.")["status"] == "validated"
    assert solver.solve(problem="SECOND_TASK", task="Return 7.")["status"] == "validated"
    assert "FIRST_TASK" not in str(client.messages[3])
    assert "print('answer =', 2 + 3)" not in str(client.messages[3])
    assert "SECOND_TASK" in str(client.messages[3])


def test_same_agent_repairs_after_real_exception() -> None:
    client = FakeClient([MODEL, code("print(missing)"), code("print('answer =', 2 + 3)"), VERIFY])
    result = solve(client)
    assert result["status"] == "validated"
    assert result["code_repair_count"] == 1
    assert len(result["attempts"]) == 2
    repair_request = client.messages[2]
    assert MODEL in repair_request[2]["content"]
    assert "NameError" in next(message["content"] for message in repair_request if message["role"] == "tool")
    assert client.labels == ["compute_modeling", "compute_coding", "compute_code_repair", "compute_verify"]


def test_same_agent_verification_can_request_repair() -> None:
    client = FakeClient([MODEL, code("print('answer =', 4)"),
                         "<verify_result><reason>Wrong addition.</reason><status>REPAIR_CODE</status></verify_result>",
                         code("print('answer =', 2 + 3)"), VERIFY])
    result = solve(client)
    assert result["status"] == "validated" and result["result"] == "answer = 5"
    assert len(result["attempts"]) == 2
    assert result["attempts"][0]["validation"]["status"] == REPAIR_CODE
    assert client.labels.count("compute_verify") == 2


def test_untrusted_verify_is_never_accepted() -> None:
    hard = ValidationResult(status=REPAIR_CODE, reason="sandbox_timeout")
    assert _parse_self_verification(VERIFY, hard).status == REPAIR_CODE
    assert _parse_self_verification("PASS", ValidationResult(status=PASS, is_trustworthy=True)).status == REPAIR_CODE
    contradictory = (
        "<verify_result><reason>The output is 22, but the discrepancy reveals "
        "an error and the correct value should be 5.</reason><status>PASS</status>"
        "</verify_result>"
    )
    checked = _parse_self_verification(
        contradictory,
        ValidationResult(status=PASS, is_trustworthy=True, result="answer = 22"),
    )
    assert checked.status == REPAIR_CODE
    assert checked.reason == "verify_reason_conflicts_with_pass"
    result = solve(FakeClient([MODEL, code("print(5)"), "PASS", "PASS"]), compute_max_code_repairs=0)
    assert result["status"] == "unresolved" and result["rejection_reason"] == "compute_verify_parse_failed"
    assert result["code_repair_count"] == 0


def test_verify_reason_can_describe_rejected_alternatives_without_false_repair() -> None:
    explanatory = (
        "The wrong direction is rejected; no contradiction remains and the "
        "program result agrees with the requested target."
    )
    checked = _parse_self_verification(
        f"<verify_result><reason>{explanatory}</reason><status>PASS</status>"
        "</verify_result>",
        ValidationResult(status=PASS, is_trustworthy=True, result="answer = 2"),
    )
    assert checked.status == PASS


def test_verify_reason_can_recount_historical_bad_attempt() -> None:
    reason = (
        "The current program and output are correct; the original code was "
        "incorrect and has been repaired, and the final answer matches the target."
    )
    checked = _parse_self_verification(
        f"<verify_result><reason>{reason}</reason><status>PASS</status>"
        "</verify_result>",
        ValidationResult(status=PASS, is_trustworthy=True, result="answer = 496"),
    )
    assert checked.status == PASS


def test_verify_parser_accepts_one_complete_tagged_block() -> None:
    checked = _parse_self_verification(
        "Here is the result:\n"
        "<verify_result><reason>Sandbox output matches.</reason>"
        "<status>PASS</status></verify_result>\nDone.",
        ValidationResult(status=PASS, is_trustworthy=True, result="answer = 5"),
    )
    assert checked.status == PASS


def test_verify_parser_normalizes_tag_and_status_case() -> None:
    checked = _parse_self_verification(
        "<Verify_Result><Reason>Sandbox output matches.</Reason>"
        "<Status>pass</Status></Verify_Result>",
        ValidationResult(status=PASS, is_trustworthy=True, result="answer = 5"),
    )
    assert checked.status == PASS


def test_verify_protocol_retry_preserves_correct_code_and_sandbox_record() -> None:
    client = FakeClient([MODEL, code("print('answer =', 2 + 3)"), "PASS", VERIFY])
    result = solve(client)
    assert result["status"] == "validated" and result["result"] == "answer = 5"
    assert result["code_repair_count"] == 0
    assert len(result["attempts"]) == 1
    assert client.labels == ["compute_modeling", "compute_coding", "compute_verify", "compute_verify"]
    assert any(event["event_type"] == "compute_verification_format_error" for event in result["events"])
    assert any(message["role"] == "tool" for message in client.messages[-1])


def test_model_revision_is_same_session() -> None:
    wrong = "<modeling_result>Modeling Ambiguity: unresolved endpoints</modeling_result>"
    client = FakeClient([wrong, MODEL, code("print('answer =', 2 + 3)"), VERIFY])
    result = solve(client)
    assert result["status"] == "validated" and result["model_revision_count"] == 1
    assert client.labels == ["compute_modeling", "compute_model_revision", "compute_coding", "compute_verify"]
    assert wrong in client.messages[1][2]["content"]


def test_budget_and_missing_model_are_fail_closed() -> None:
    result = solve(FakeClient([MODEL]), compute_max_total_requests=1)
    assert result["status"] == "unresolved" and result["compute_request_count"] == 1
    result = solve(FakeClient(["free prose"]), compute_max_model_revisions=0)
    assert result["rejection_reason"] == "modeling_result_parse_failed"
    result = solve(FakeClient([MODEL, code("print(5)")]), compute_max_total_requests=2)
    assert result["status"] == "unresolved" and result["rejection_reason"] == "compute_request_budget_exhausted"


def test_verify_exception_is_structured_error() -> None:
    result = solve(FakeClient([MODEL, code("print(5)"), RuntimeError("provider down")]))
    assert result["status"] == "unresolved"
    assert result["rejection_reason"] == "compute_verify_exception:RuntimeError"
    assert result["attempts"] == []  # Failed verification cannot turn a run into a validated attempt.


@pytest.mark.parametrize("problem,task,expected", [
    ("Compute 2+3.", "Return the exact sum.", False),
    ("Compute a finite count of 2+3.", "Return the number.", False),
    ("Compute a recurrence.", "Evaluate a_10.", True),
    ("Count directed paths.", "Enumerate states.", True),
    ("Use DP to count subsets.", "Return total.", True),
])
def test_smoke_gate_is_structural(problem: str, task: str, expected: bool) -> None:
    assert _requires_executable_smoke_test(problem, task, "Generic finite state model") is expected


def test_josephus_semantic_guard_rejects_wrong_survivor() -> None:
    problem = (
        "People numbered 0 through 30 stand in a circle. Repeatedly remove every "
        "5-th remaining person, counting the current person as 1. Return the final survivor's number."
    )
    assert _josephus_semantic_issue(problem, "answer = 2")
    assert _josephus_semantic_issue(problem, "answer = 7") == ""


def test_unexecuted_smoke_assertion_does_not_pass_hard_check() -> None:
    result = deterministic_code_check(
        modeling_result="count graph paths", code="def unused():\n    assert 1 == 2\nprint(3)",
        execution={"accepted": True, "returncode": 0, "stdout": "3", "timed_out": False},
        require_smoke_test=True,
    )
    assert result.status == REPAIR_CODE
    assert "executable_top_level_smoke_assertion_required" in result.reason


def test_directly_called_function_smoke_assertion_passes_hard_check() -> None:
    result = deterministic_code_check(
        modeling_result="count graph paths",
        code="def solve():\n    assert 1 + 1 == 2\n    print(3)\nsolve()",
        execution={"accepted": True, "returncode": 0, "stdout": "3", "timed_out": False},
        require_smoke_test=True,
    )
    assert result.status == PASS
    assert "meaningful_smoke_assertion_present" in result.checks


def test_main_guard_smoke_assertion_passes_hard_check() -> None:
    result = deterministic_code_check(
        modeling_result="count graph paths",
        code=(
            "def solve():\n"
            "    return 3\n"
            "if __name__ == '__main__':\n"
            "    assert solve() == 3\n"
            "    print('answer =', solve())\n"
        ),
        execution={"accepted": True, "returncode": 0, "stdout": "answer = 3\n", "timed_out": False},
        require_smoke_test=True,
    )
    assert result.status == PASS
    assert "meaningful_smoke_assertion_present" in result.checks


def test_main_guard_called_function_smoke_assertion_passes_hard_check() -> None:
    result = deterministic_code_check(
        modeling_result="count directed graph paths",
        code=(
            "def main():\n"
            "    value = 3\n"
            "    assert value == 3\n"
            "    print('answer =', value)\n"
            "if __name__ == '__main__':\n"
            "    main()\n"
        ),
        execution={"accepted": True, "returncode": 0, "stdout": "answer = 3\n", "timed_out": False},
        require_smoke_test=True,
    )
    assert result.status == PASS
    assert "meaningful_smoke_assertion_present" in result.checks


def test_assignment_called_function_smoke_assertion_passes_hard_check() -> None:
    result = deterministic_code_check(
        modeling_result="count Hamilton paths",
        code=(
            "def solve():\n"
            "    assert 2 + 2 == 4\n"
            "    return 4\n"
            "answer = solve()\n"
            "print('answer =', answer)\n"
        ),
        execution={"accepted": True, "returncode": 0, "stdout": "answer = 4\n", "timed_out": False},
        require_smoke_test=True,
    )
    assert result.status == PASS
    assert "meaningful_smoke_assertion_present" in result.checks


def test_nested_call_chain_smoke_assertion_passes_hard_check() -> None:
    result = deterministic_code_check(
        modeling_result="count Hamilton paths",
        code=(
            "def helper():\n"
            "    assert 2 + 2 == 4\n"
            "def smoke_check():\n"
            "    helper()\n"
            "def main():\n"
            "    smoke_check()\n"
            "    print('answer =', 4)\n"
            "if __name__ == '__main__':\n"
            "    main()\n"
        ),
        execution={"accepted": True, "returncode": 0, "stdout": "answer = 4\n", "timed_out": False},
        require_smoke_test=True,
    )
    assert result.status == PASS
    assert "meaningful_smoke_assertion_present" in result.checks


@pytest.mark.parametrize("source", [
    (
        "def helper():\n    assert 2 + 2 == 4\n"
        "def smoke_check():\n    pass\n"
        "def main():\n    smoke_check()\n    print(4)\n"
        "main()\n"
    ),
    (
        "def main():\n"
        "    def unused():\n        assert 2 + 2 == 4\n"
        "    print(4)\n"
        "main()\n"
    ),
    "if __name__ == '__main__':\n    print(4)\nelse:\n    assert 2 + 2 == 4\n",
    "if False:\n    assert 2 + 2 == 4\nprint(4)\n",
])
def test_unreachable_smoke_assertion_does_not_pass_hard_check(source: str) -> None:
    result = deterministic_code_check(
        modeling_result="count Hamilton paths", code=source,
        execution={"accepted": True, "returncode": 0, "stdout": "4\n", "timed_out": False},
        require_smoke_test=True,
    )
    assert result.status == REPAIR_CODE
    assert "executable_top_level_smoke_assertion_required" in result.reason


def test_bare_assertion_failure_is_reported_as_assertion_error() -> None:
    result = deterministic_code_check(
        modeling_result="count graph paths", code="assert 1 == 2\nprint(3)",
        execution={"accepted": True, "returncode": 1,
                   "stdout": "", "stderr": "Traceback (most recent call last):\nAssertionError\n",
                   "timed_out": False},
    )
    assert result.status == REPAIR_CODE
    assert "ERROR_TYPE: AssertionError" in result.repair_feedback


def test_event_stream_contains_verify_stage() -> None:
    client = FakeClient([MODEL, code("print('answer =', 2 + 3)"), VERIFY])
    observed: list[str] = []
    token = set_runtime_event_sink(lambda event_type, **content: observed.append(event_type))
    try:
        result = solve(client)
    finally:
        reset_runtime_event_sink(token)
    assert result["status"] == "validated"
    assert "compute_sandbox_executed" in observed
    assert "compute_verification_started" in observed
    assert "compute_verification_completed" in observed


@pytest.mark.parametrize("source,reason", [
    ("import os\nprint(os.getcwd())", "module_not_allowed:os"),
    ("print('__class__')", "forbidden_dunder_string"),
])
def test_sandbox_rejects_unsafe_code(source: str, reason: str) -> None:
    execution = CodeSandbox().run(source)
    assert not execution.accepted and execution.rejection_reason == reason


def test_structured_tool_adapter(monkeypatch: Any) -> None:
    def fake_run(self: ComputeWorkflow, **kwargs: Any) -> dict[str, Any]:
        assert kwargs["done_when"] == "Exact integer output"
        return {"status": "validated", "result": "RESULT=5", "stdout": "RESULT=5\n", "returncode": 0}

    monkeypatch.setattr(ComputeWorkflow, "run", fake_run)
    tool = ComputeAgentTool(client=object(), config=config())
    assert tool.execute({"problem": "P", "task": "T", "context": "NONE", "constraints": "Exact integer output"})["status"] == "success"
    assert tool.execute({"code": "print(42)"})["rejection_reason"] == "missing_tool_parameters"


def test_adapter_rejects_invalid_or_empty_workflow_result(monkeypatch: Any) -> None:
    monkeypatch.setattr(ComputeWorkflow, "run", lambda self, **kwargs: None)
    tool = ComputeAgentTool(client=object(), config=config())
    request = {"problem": "P", "task": "T", "context": "NONE", "constraints": "NONE"}
    assert tool.execute(request)["status"] == "error"
    monkeypatch.setattr(ComputeWorkflow, "run", lambda self, **kwargs: {"status": "validated", "result": "", "stdout": ""})
    assert tool.execute(request)["rejection_reason"] == "compute_workflow_success_without_result"
