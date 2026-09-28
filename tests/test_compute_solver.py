from __future__ import annotations

import time
from types import SimpleNamespace
from typing import Any

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import (
    ComputeAgent,
    extract_modeling_result,
    extract_python_code,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import (
    ComputeSolver,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
    ComputeAgentTool,
    ComputeWorkflow,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_verify import (
    PASS,
    REPAIR_CODE,
    ComputeValidator,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import (
    CodeSandbox,
    SandboxResult,
)
from math_agent.agent_algorithms.state import (
    reset_runtime_event_sink,
    set_runtime_event_sink,
)


GOOD_MODEL = (
    "<modeling_result>"
    "计算目标：精确计算 2+3。"
    "数学对象与范围：整数 2 和 3。"
    "合法条件与计数语义：直接整数运算。"
    "建模歧义：无"
    "</modeling_result>"
)
DIRECTED_MODEL = (
    "<modeling_result>"
    "计算目标：统计有向路径。"
    "数学对象与范围：有向边 x -> x+1。"
    "合法条件与计数语义：只允许正向转移。"
    "建模歧义：无"
    "</modeling_result>"
)


class _FakeClient:
    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.labels: list[str] = []
        self.messages: list[list[dict[str, str]]] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.labels.append(str(kwargs.get("request_label") or ""))
        self.messages.append(list(kwargs.get("messages") or []))
        if not self.responses:
            raise AssertionError("unexpected chat call")
        value = self.responses.pop(0)
        content, finish_reason = value if isinstance(value, tuple) else (value, "stop")
        return {
            "choices": [
                {
                    "message": {"content": content},
                    "finish_reason": finish_reason,
                }
            ],
            "usage": {},
        }


def _config(**overrides: Any) -> SimpleNamespace:
    data = {
        "intern_model": "fake-model",
        "compute_agent_max_tokens": 4096,
        "compute_agent_temperature": 0.1,
        "compute_validator_max_tokens": 4096,
        "compute_validator_temperature": 0.1,
        "compute_timeout_seconds": 3.0,
        "compute_max_output_chars": 20000,
        "compute_max_model_revisions": 1,
        "compute_max_code_repairs": 2,
    }
    data.update(overrides)
    return SimpleNamespace(**data)


def _pass_validation(result: str = "answer = 5") -> str:
    return (
        "<validation_result>"
        "<status>PASS</status>"
        "<reason>建模、代码和沙盒执行结果一致，结果可追溯。</reason>"
        "</validation_result>"
    )


def _repair_validation(reason: str = "code does not compute the requested value") -> str:
    return (
        "<validation_result>"
        "<status>REPAIR_CODE</status>"
        f"<reason>{reason}</reason>"
        "</validation_result>"
    )


def _revise_validation(reason: str = "the model uses the wrong transition direction") -> str:
    return (
        "<validation_result>"
        "<status>REVISE_MODEL</status>"
        f"<reason>{reason}</reason>"
        "</validation_result>"
    )


def test_lightweight_parsers_only_accept_explicit_tags() -> None:
    assert extract_modeling_result(GOOD_MODEL).startswith("计算目标")
    assert extract_modeling_result("自由文本，没有建模标签") == ""
    assert extract_python_code("<python_code>print(2)</python_code>") == "print(2)"
    assert extract_python_code("```python\nprint(2)\n```") == ""


def test_truncated_tagged_model_and_code_are_recovered_without_closing_tags() -> None:
    partial_model = (
        "<modeling_result>"
        "The state space is finite and exact. Transitions preserve direction. "
        "The final constraint is and"
    )
    partial_code = "<python_code>count = 0\nfor value in values:\n    count += value"

    recovered_model = extract_modeling_result(
        partial_model,
        finish_reason="length",
    )
    recovered_code = extract_python_code(partial_code, finish_reason="length")

    assert recovered_model == (
        "The state space is finite and exact. Transitions preserve direction."
    )
    assert "count += value" in recovered_code
    assert extract_modeling_result(partial_model) == ""
    assert extract_python_code(partial_code) == ""


def test_compute_solver_continues_after_truncated_modeling_block() -> None:
    partial_model = (
        "<modeling_result>"
        "The target is an exact integer count. The state space is finite. "
        "Each transition follows the directed edge condition."
        "The unfinished clause is and"
    )
    client = _FakeClient(
        [
            (partial_model, "length"),
            "<python_code>print('answer = 5')</python_code>",
            _pass_validation("answer = 5"),
        ]
    )

    result = ComputeSolver(client=client, config=_config()).solve(
        problem="P",
        task="Compute the exact finite count.",
    )

    assert result["status"] == "validated"
    assert client.labels == [
        "compute_modeling",
        "compute_coding",
        "compute_validator_agent",
    ]
    modeling_event = next(
        event for event in result["events"]
        if event["event_type"] == "compute_modeling_completed"
    )
    assert modeling_event["parse_mode"] == "truncated_open_tag"
    assert "unfinished clause" not in modeling_event["modeling_result"]


def test_same_session_contains_modeling_before_coding() -> None:
    client = _FakeClient([GOOD_MODEL, "<python_code>print(5)</python_code>"])
    agent = ComputeAgent(client=client, model="m")
    session = agent.start_session(
        problem="P",
        task="compute 2+3",
        system_prompt="compute system",
        modeling_prompt="modeling prompt",
    )
    modeling = agent.run_modeling(session)
    coding = agent.run_coding(session, "coding prompt")

    assert modeling["parse_ok"] is True
    assert coding["parse_ok"] is True
    assert client.labels == ["compute_modeling", "compute_coding"]
    coding_request = client.messages[1]
    assert coding_request[0]["content"] == client.messages[0][0]["content"]
    assert coding_request[1]["role"] == "user"
    assert coding_request[2]["role"] == "assistant"
    assert GOOD_MODEL in coding_request[2]["content"]
    assert coding_request[3]["role"] == "user"


def test_compute_solver_validates_simple_program() -> None:
    client = _FakeClient(
        [
            GOOD_MODEL,
            "<python_code>answer = 2 + 3\nprint('answer =', answer)</python_code>",
            _pass_validation(),
        ]
    )
    result = ComputeSolver(client=client, config=_config()).solve(
        problem="Compute 2 + 3.",
        task="Compute 2 + 3 exactly.",
    )

    assert result["status"] == "validated"
    assert "answer = 5" in result["result"]
    assert result["modeling_result"].startswith("计算目标")
    assert "computation_spec" not in result
    assert client.labels == [
        "compute_modeling",
        "compute_coding",
        "compute_validator_agent",
    ]


def test_compute_solver_emits_every_success_stage_live() -> None:
    client = _FakeClient(
        [
            GOOD_MODEL,
            "<python_code>answer = 2 + 3\nprint('answer =', answer)</python_code>",
            _pass_validation(),
        ]
    )
    observed: list[str] = []
    token = set_runtime_event_sink(
        lambda event_type, **content: observed.append(event_type)
    )
    try:
        result = ComputeSolver(client=client, config=_config()).solve(
            problem="Compute 2 + 3.",
            task="Compute 2 + 3 exactly.",
        )
    finally:
        reset_runtime_event_sink(token)

    assert result["status"] == "validated"
    assert observed == [
        "compute_session_started",
        "compute_modeling_started",
        "compute_modeling_completed",
        "compute_coding_started",
        "compute_code_generated",
        "compute_sandbox_started",
        "compute_sandbox_executed",
        "compute_validation_started",
        "compute_validation_completed",
        "compute_completed",
    ]


def test_repair_code_reuses_same_session_and_model() -> None:
    client = _FakeClient(
        [
            GOOD_MODEL,
            "<python_code>pass\nprint(0)</python_code>",
            _repair_validation(),
            "<python_code>answer = 2 + 3\nprint('answer =', answer)</python_code>",
            _pass_validation(),
        ]
    )
    result = ComputeSolver(client=client, config=_config()).solve(
        problem="P",
        task="Compute 2 + 3 exactly.",
    )

    assert result["status"] == "validated"
    assert result["code_repair_count"] == 1
    assert len(result["attempts"]) == 2
    assert client.labels == [
        "compute_modeling",
        "compute_coding",
        "compute_validator_agent",
        "compute_code_repair",
        "compute_validator_agent",
    ]
    repair_request = client.messages[3]
    assert GOOD_MODEL in repair_request[2]["content"]
    assert "pass" in repair_request[4]["content"]


def test_revise_model_reuses_same_session_then_codes_again() -> None:
    wrong_model = (
        "<modeling_result>计算目标：统计有向路径。"
        "模型使用无向边 0 <-> 1。建模歧义：无</modeling_result>"
    )
    revised_model = (
        "<modeling_result>计算目标：统计有向路径。"
        "模型使用有向边 0 -> 1。建模歧义：无</modeling_result>"
    )
    client = _FakeClient(
        [
            wrong_model,
            "<python_code>print('count =', 1)</python_code>",
            _revise_validation(),
            revised_model,
            "<python_code>count = 1\nprint('count =', count)</python_code>",
            _pass_validation("count = 1"),
        ]
    )
    result = ComputeSolver(client=client, config=_config()).solve(
        problem="Count directed paths.",
        task="Count directed paths from 0 to 1.",
    )

    assert result["status"] == "validated"
    assert result["model_revision_count"] == 1
    assert client.labels == [
        "compute_modeling",
        "compute_coding",
        "compute_validator_agent",
        "compute_model_revision",
        "compute_coding",
        "compute_validator_agent",
    ]
    revision_request = client.messages[3]
    assert wrong_model in revision_request[2]["content"]
    final_coding_request = client.messages[4]
    assert revised_model in final_coding_request[-2]["content"]


def test_compute_solver_does_not_fail_open_on_model_parse_failure() -> None:
    client = _FakeClient(["自由文本，没有 modeling_result 标签"])
    result = ComputeSolver(
        client=client,
        config=_config(compute_max_model_revisions=0),
    ).solve(problem="P", task="T")

    assert result["status"] == "unresolved"
    assert result["rejection_reason"] == "modeling_result_parse_failed"
    assert client.labels == ["compute_modeling"]


def test_compute_solver_enforces_local_total_request_budget() -> None:
    client = _FakeClient([GOOD_MODEL])
    result = ComputeSolver(
        client=client,
        config=_config(compute_max_total_requests=1),
    ).solve(problem="P", task="Compute the exact finite count.")

    assert result["status"] == "unresolved"
    assert result["rejection_reason"] == "compute_request_budget_exhausted"
    assert result["compute_request_count"] == 1
    assert result["compute_request_budget"] == 1
    assert client.labels == ["compute_modeling"]


def test_compute_solver_converts_stage_exception_to_diagnostic_result() -> None:
    class _RaisingClient:
        def chat(self, **kwargs: Any) -> dict[str, Any]:
            del kwargs
            raise RuntimeError("upstream unavailable")

    result = ComputeSolver(client=_RaisingClient(), config=_config()).solve(
        problem="P", task="T"
    )

    assert result["status"] == "unresolved"
    assert result["rejection_reason"] == "compute_modeling_exception:RuntimeError"
    assert result["events"][-1]["event_type"] == "compute_unresolved"
    assert result["events"][-1]["stage"] == "MODELING"


def test_compute_solver_keeps_validation_attempt_when_deadline_expires(
    monkeypatch: Any,
) -> None:
    client = _FakeClient(
        [
            GOOD_MODEL,
            "<python_code>answer = 2 + 3\nprint('answer =', answer)</python_code>",
            _pass_validation(),
        ]
    )
    original_validate = ComputeValidator.validate

    def delayed_validate(self: ComputeValidator, **kwargs: Any) -> Any:
        time.sleep(0.1)
        return original_validate(self, **kwargs)

    monkeypatch.setattr(ComputeValidator, "validate", delayed_validate)
    monkeypatch.setattr(
        CodeSandbox,
        "run",
        lambda self, code: SandboxResult(
            True, 0, "answer = 5\n", "", False, 0.0
        ),
    )
    result = ComputeSolver(client=client, config=_config()).solve(
        problem="P", task="Compute 2 + 3 exactly.", remaining_seconds=0.05
    )

    assert result["status"] == "unresolved"
    assert result["rejection_reason"] == "compute_solver_deadline_after_validation"
    assert len(result["attempts"]) == 1
    assert result["attempts"][0]["validation"]["status"] == PASS
    assert any(
        event["event_type"] == "compute_validation_completed"
        for event in result["events"]
    )
    assert result["code"]


def test_validator_nonstandard_output_and_unavailable_fall_back_to_repair_code() -> None:
    kwargs = {
        "problem": "P",
        "task": "compute exact value",
        "modeling_result": GOOD_MODEL,
        "code": "answer = 2 + 3\nprint('answer =', answer)",
        "execution": SandboxResult(True, 0, "answer = 5\n", "", False, 0.01),
    }
    parsed = ComputeValidator(client=_FakeClient(["not xml"]), model="m").validate(**kwargs)
    assert parsed.status == REPAIR_CODE
    assert "not xml" in parsed.reason
    unavailable = ComputeValidator(client=None, model="").validate(**kwargs)
    assert unavailable.status == REPAIR_CODE


def test_validator_preflight_rejects_failed_execution_before_model_pass() -> None:
    class UnexpectedClient:
        def chat(self, **kwargs: Any) -> Any:
            raise AssertionError("semantic validator must not fail open")

    result = ComputeValidator(client=UnexpectedClient(), model="m").validate(
        problem="Compute an exact finite value.",
        task="Enumerate the requested finite cases.",
        modeling_result=GOOD_MODEL,
        code="print('placeholder')",
        execution=SandboxResult(
            accepted=True,
            returncode=1,
            stdout="",
            stderr="Traceback",
            timed_out=False,
            elapsed_seconds=0.01,
        ),
    )

    assert result.status == REPAIR_CODE
    assert result.reason == "sandbox_returncode:1"


def test_validator_extracts_status_without_full_xml_wrapper() -> None:
    kwargs = {
        "problem": "P",
        "task": "compute exact value",
        "modeling_result": GOOD_MODEL,
        "code": "answer = 2 + 3\nprint('RESULT=5')",
        "execution": SandboxResult(True, 0, "RESULT=5\n", "", False, 0.01),
    }
    raw = "<status>PASS</status><reason>ok with RESULT=<integer></reason>"
    result = ComputeValidator(client=_FakeClient([raw]), model="m").validate(**kwargs)
    assert result.status == PASS
    assert "RESULT=<integer>" in result.reason


def test_validator_extracts_bare_status() -> None:
    kwargs = {
        "problem": "P",
        "task": "compute exact value",
        "modeling_result": GOOD_MODEL,
        "code": "answer = 2 + 3\nprint('RESULT=5')",
        "execution": SandboxResult(True, 0, "RESULT=5\n", "", False, 0.01),
    }
    result = ComputeValidator(client=_FakeClient(["PASS"]), model="m").validate(**kwargs)
    assert result.status == PASS


def test_validator_compacts_old_repair_history_and_records_request_size() -> None:
    client = _FakeClient([_pass_validation("RESULT=5")])
    validator = ComputeValidator(client=client, model="m")
    history = [
        {
            "status": "REPAIR_CODE",
            "reason": f"old-{index}-" + ("x" * 3000),
            "model_feedback": "old model feedback",
            "repair_feedback": "old repair feedback",
        }
        for index in range(5)
    ]

    result = validator.validate(
        problem="Compute 2 + 3.",
        task="Calculate the exact integer.",
        modeling_result=GOOD_MODEL,
        code="print(5)",
        execution=SandboxResult(True, 0, "RESULT=5\n", "", False, 0.01),
        repair_history=history,
    )

    assert result.status == PASS
    diagnostics = validator.last_request_diagnostics
    assert diagnostics["repair_history_original_count"] == 5
    assert diagnostics["repair_history_sent_count"] == 2
    assert diagnostics["message_chars"] > 0
    request_content = client.messages[0][1]["content"]
    assert "old-0-" not in request_content
    assert "old-1-" not in request_content
    assert "old-3-" in request_content
    assert "old-4-" in request_content
    assert "[truncated]" in request_content


def test_validator_accepts_angle_brackets_inside_reason() -> None:
    kwargs = {
        "problem": "P",
        "task": "compute exact value",
        "modeling_result": GOOD_MODEL,
        "code": "answer = 2 + 3\nprint('RESULT=5')",
        "execution": SandboxResult(True, 0, "RESULT=5\n", "", False, 0.01),
    }
    raw = (
        "<validation_result>"
        "<status>PASS</status>"
        "<reason>stdout uses RESULT=<integer> and the range is 0<=n<10.</reason>"
        "</validation_result>"
    )
    result = ComputeValidator(client=_FakeClient([raw]), model="m").validate(**kwargs)
    assert result.status == PASS
    assert "RESULT=<integer>" in result.reason


def test_validator_accepts_reason_before_status() -> None:
    kwargs = {
        "problem": "P",
        "task": "compute exact value",
        "modeling_result": GOOD_MODEL,
        "code": "answer = 2 + 3\nprint('RESULT=5')",
        "execution": SandboxResult(True, 0, "RESULT=5\n", "", False, 0.01),
    }
    raw = (
        "<validation_result>"
        "<reason>先核对模型、代码、边界和执行，再给结论。</reason>"
        "<status>PASS</status>"
        "</validation_result>"
    )
    result = ComputeValidator(client=_FakeClient([raw]), model="m").validate(**kwargs)
    assert result.status == PASS
    assert result.reason.startswith("先核对模型")


def test_sandbox_still_rejects_forbidden_import() -> None:
    result = CodeSandbox().run("import os\nprint(os.getcwd())")
    assert result.accepted is False
    assert result.rejection_reason == "module_not_allowed:os"


def test_sandbox_allows_standard_main_guard() -> None:
    result = CodeSandbox().run(
        "def main():\n    print('ok')\n\nif __name__ == '__main__':\n    main()"
    )
    assert result.accepted is True
    assert result.returncode == 0
    assert result.stdout.strip() == "ok"


def test_sandbox_does_not_allow_arbitrary_dunder_string() -> None:
    valid, reason = CodeSandbox.validate("print('__name__')")
    assert valid is False
    assert reason == "forbidden_dunder_string"


def test_compute_validator_passes_local_task_without_whole_proof() -> None:
    client = _FakeClient([_pass_validation("sequence = [1, 2, 4, 8]")])
    result = ComputeValidator(client=client, model="m").validate(
        problem="Prove a general formula for a_n.",
        task="enumerate a_n for n <= 4",
        done_when="print the first four exact values",
        known_context="recurrence a_{n+1}=2a_n",
        modeling_result=(
            "<modeling_result>枚举 n<=4 的精确整数序列；建模歧义：无"
            "</modeling_result>"
        ),
        code="values = [1]\nfor _ in range(3): values.append(values[-1] * 2)\nprint(values)",
        execution=SandboxResult(True, 0, "sequence = [1, 2, 4, 8]\n", "", False, 0.01),
    )
    assert result.status == PASS
    assert result.reason == "建模、代码和沙盒执行结果一致，结果可追溯。"


def test_compute_agent_tool_routes_structured_task_to_workflow(monkeypatch: Any) -> None:
    captured: dict[str, Any] = {}

    def fake_run(self: ComputeWorkflow, **kwargs: Any) -> dict[str, Any]:
        del self
        captured.update(kwargs)
        return {
            "status": "validated",
            "result": "RESULT=5",
            "stdout": "RESULT=5\n",
            "stderr": "",
            "elapsed_seconds": 0.123,
            "returncode": 0,
            "rejection_reason": "",
            "validation_summary": "ok",
            "remaining_obligations": [],
        }

    monkeypatch.setattr(ComputeWorkflow, "run", fake_run)
    tool = ComputeAgentTool(client=object(), config=_config())
    result = tool.execute(
        {
            "problem": "Compute 2+3",
            "task": "Add the two integers",
            "context": "Arithmetic check",
            "constraints": "Exact integer output",
        }
    )

    assert captured == {
        "problem": "Compute 2+3",
        "task": "Add the two integers",
        "done_when": "Exact integer output",
        "known_context": "Arithmetic check",
        "round_number": 0,
        "remaining_seconds": None,
    }
    assert result["status"] == "success"
    assert result["stdout"] == "RESULT=5\n"


def test_compute_agent_tool_rejects_legacy_direct_code(monkeypatch: Any) -> None:
    def fail_if_called(self: ComputeWorkflow, **kwargs: Any) -> dict[str, Any]:
        del self, kwargs
        raise AssertionError("legacy code must not enter the compute workflow")

    monkeypatch.setattr(ComputeWorkflow, "run", fail_if_called)

    result = ComputeAgentTool(client=object(), config=_config()).execute(
        {"code": "print(42)"}
    )

    assert result["status"] == "error"
    assert result["rejection_reason"] == "problem_and_task_are_required"


def test_compute_agent_tool_emits_live_stage_events(monkeypatch: Any) -> None:
    def fake_run(self: ComputeWorkflow, **kwargs: Any) -> dict[str, Any]:
        del self, kwargs
        return {
            "status": "validated",
            "result": "42",
            "stdout": "answer = 42\n",
            "stderr": "",
            "elapsed_seconds": 0.25,
            "returncode": 0,
            "rejection_reason": "",
            "validation_summary": "passed",
            "remaining_obligations": [],
            "events": [{"event_type": "compute_completed"}],
        }

    monkeypatch.setattr(ComputeWorkflow, "run", fake_run)
    observed: list[tuple[str, dict[str, Any]]] = []
    token = set_runtime_event_sink(
        lambda event_type, **content: observed.append((event_type, content))
    )
    try:
        result = ComputeAgentTool(client=object(), config=_config()).execute(
            {
                "problem": "P",
                "task": "Compute T",
                "context": "C",
                "constraints": "K",
            }
        )
    finally:
        reset_runtime_event_sink(token)

    assert result["status"] == "success"
    assert [event_type for event_type, _ in observed] == [
        "compute_tool_started",
        "compute_tool_completed",
    ]
    assert observed[0][1]["task"] == "Compute T"
    assert observed[1][1]["internal_events"] == [
        {"event_type": "compute_completed"}
    ]
