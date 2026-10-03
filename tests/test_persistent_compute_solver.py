from __future__ import annotations

from copy import deepcopy
import ast
import json
import threading
import time

import pytest

pytest.skip(
    "Legacy verifier-stage contract was retired by direct-execute CodeAgent V1",
    allow_module_level=True,
)

from llm_client import InternChatClient
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import ComputeSolver
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import _normalize_workflow_result
from math_agent.agent_algorithms.agents.thinking.compute_agent.persistent_solver import (
    MaintenanceError, PersistentComputeSolver, apply_edits, extract_check_evidence,
    instrument_checks, parse_action, validate_patch_contract,
)
from math_agent.agent_algorithms.agents.thinking.compute_agent.sandbox import CodeSandbox
from math_agent.agent_algorithms.config import AgentConfig


class Client:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.calls = []

    def chat(self, **kwargs):
        self.calls.append(deepcopy(kwargs))
        if not self.responses:
            raise RuntimeError("No response available")
        value = self.responses.pop(0)
        if isinstance(value, Exception):
            raise value
        return value


def action(kind, payload):
    return f"<{kind}>{json.dumps(payload) if isinstance(payload, dict) else payload}</{kind}>"


def patch(old, new, reason="Fix the incorrect boundary while keeping the helper"):
    return action("patch", {"reason": reason, "edits": [{"old": old, "new": new}]})


REVIEW = action("verified", {"basis": "The implemented full target ran; boundary and independent checks passed."})
SOURCE = "def solve(n):\n    return sum(range(n + 1))\nassert solve(0) == 0\nassert solve(3) == 6\nprint('RESULT =', repr(solve(10)))"


def run(client, seed="", **config_changes):
    config = AgentConfig(compute_timeout_seconds=1, compute_max_total_requests=5,
                         compute_session_max_chars=50000, **config_changes)
    return ComputeSolver(client=client, config=config).solve(
        problem="Sum all integers from 0 to n including n.", task="Compute for n=10 exactly.",
        known_context=json.dumps({"current_code": seed}) if seed else "")


def test_production_default_is_thinking_persistent_4096_and_300_total():
    client = Client(action("python_code", SOURCE), REVIEW)
    result = run(client, compute_agent_max_tokens=9000, compute_task_budget_seconds=800)
    assert result["status"] == "validated"
    assert result["result"] == "RESULT = 55"
    assert result["task_budget_seconds"] == 300
    assert result["compute_request_count"] == 2
    assert all(call["thinking_mode"] for call in client.calls)
    assert [call["max_tokens"] for call in client.calls] == [4096, 4096]
    initial_control = json.loads(client.calls[0]["messages"][-1]["content"])["control"]
    assert set(initial_control) >= {"Q1_confirmed", "Q2_largest_uncertainty", "Q3_highest_value_action"}
    assert "Q1 CONFIRMED" in client.calls[1]["messages"][-1]["content"]
    assert client.calls[1]["messages"][:len(client.calls[0]["messages"])] == client.calls[0]["messages"]
    assert result["traceability"]["returned_from_validated_attempt"]


def test_one_line_patch_preserves_helper_and_reruns():
    seed = SOURCE.replace("range(n + 1)", "range(n)")
    client = Client(patch("range(n)", "range(n + 1)"), REVIEW)
    result = run(client, seed)
    assert result["status"] == "validated"
    assert len(result["attempts"]) == 2
    assert result["code"] == SOURCE
    assert result["code_repair_count"] == 1
    assert result["model_revision_count"] == 0


def test_wrong_verifier_is_repaired_without_changing_correct_solver():
    seed = SOURCE.replace("solve(3) == 6", "solve(3) == 7")
    client = Client(patch("solve(3) == 7", "solve(3) == 6", "Audit checker: 0+1+2+3=6; keep solver"), REVIEW)
    result = run(client, seed)
    assert result["status"] == "validated"
    assert result["code"] == SOURCE


def test_empty_successful_stdout_can_be_fixed():
    seed = SOURCE.rsplit("\n", 1)[0]
    client = Client(patch("assert solve(3) == 6", "assert solve(3) == 6\nprint('RESULT =', repr(solve(10)))"), REVIEW)
    result = run(client, seed)
    assert result["status"] == "validated"
    assert any(e.get("category") == "output" for e in result["events"])


def test_forbidden_import_can_be_repaired_without_reset():
    client = Client(patch("import os\n", "", "Remove unused disallowed dependency; keep calculation"), REVIEW)
    result = run(client, "import os\n" + SOURCE)
    assert result["status"] == "validated"
    assert result["attempts"][0]["execution"]["accepted"] is False


def test_missing_checks_requires_patch_and_actual_execution():
    seed = "def solve(n):\n    return sum(range(n+1))\nprint('RESULT =', repr(solve(10)))"
    client = Client(REVIEW, patch("print('RESULT =', repr(solve(10)))",
        "assert solve(0) == 0\nassert solve(3) == 6\nprint('RESULT =', repr(solve(10)))"), REVIEW)
    result = run(client, seed)
    assert result["status"] == "validated"
    assert len(result["attempts"]) == 2
    assert any(e.get("category") == "verification" for e in result["events"])


@pytest.mark.parametrize("source", [
    "print('RESULT = 55')", "def unused():\n    assert False\nprint('RESULT = 55')",
    "assert True\nprint('RESULT = 55')\nraise ValueError('later failure')",
    "assert True\nprint('RESULT = 55')\nwhile True: pass",
])
def test_unbacked_verification_is_never_returned_as_success(source):
    result = run(Client(REVIEW, action("unresolved", "Cannot verify")), source,
                 compute_task_budget_seconds=2)
    assert result["status"] == "unresolved"
    assert result["result"] == ""
    assert not result["traceability"]["returned_from_validated_attempt"]


def test_model_cannot_verify_a_result_before_execution():
    result = run(Client(REVIEW, action("unresolved", "No code executed")))
    assert result["status"] == "unresolved" and not result["attempts"]


def test_full_rewrite_is_rejected_when_patch_needed():
    client = Client(action("python_code", SOURCE), patch("range(n)", "range(n + 1)"), REVIEW)
    result = run(client, SOURCE.replace("range(n + 1)", "range(n)"))
    assert result["status"] == "validated"
    assert result["model_revision_count"] == 0
    assert any(e.get("category") == "patch" for e in result["events"])


def test_bad_patch_is_atomic_and_keeps_current_source():
    value = {"reason": "repair", "edits": [{"old": "return", "new": "yield"},
                                             {"old": "missing anchor", "new": "x"}]}
    with pytest.raises(ValueError):
        apply_edits(SOURCE, value)
    client = Client(action("patch", value), REVIEW)
    result = run(client, SOURCE)
    assert result["status"] == "validated" and result["code"] == SOURCE
    assert not result["patch_history"]


def test_timeout_repair_and_checks_share_the_same_context():
    client = Client(patch("while True: pass\n", "", "Remove accidental endless loop; target is finite"), REVIEW)
    result = run(client, "while True: pass\n" + SOURCE)
    assert result["status"] == "validated"
    assert result["attempts"][0]["execution"]["timed_out"]
    assert "ACTUAL SANDBOX EXECUTION" in str(client.calls[0]["messages"])


@pytest.mark.parametrize("reply", ["", "<patch>{bad json}</patch>", "prose\n" + REVIEW])
def test_bad_protocol_recovery_preserves_workspace(reply):
    result = run(Client(reply, REVIEW), SOURCE)
    assert result["status"] == "validated"
    assert result["code"] == SOURCE


def test_same_protocol_failure_stops_after_one_bounded_correction():
    result = run(Client("", "", "", ""))
    assert result["status"] == "unresolved"
    assert result["compute_request_count"] == 2
    assert "same_failure_loop" in result["rejection_reason"]


def test_long_non_action_reply_is_compacted_before_coding_retry():
    long_analysis = "I will derive the mathematics before coding. " * 700
    client = Client(long_analysis, action("python_code", SOURCE), REVIEW)

    result = run(client)

    assert result["status"] == "validated"
    second_messages = client.calls[1]["messages"]
    assert long_analysis not in str(second_messages)
    assert "discarded_protocol_reply" in str(second_messages)
    assert "Emit one complete minimal <python_code> action now" in str(second_messages[-1])


def test_api_exception_is_recoverable_and_does_not_reset_code():
    client = Client(TimeoutError("request timed out"), REVIEW)
    result = run(client, SOURCE)
    assert result["status"] == "validated"
    assert len(result["attempts"]) == 1


def test_expired_parent_budget_makes_no_call_and_never_uses_a_seed_number():
    client = Client(REVIEW)
    result = PersistentComputeSolver(client, AgentConfig()).solve(problem="x", task="y",
        known_context=json.dumps({"current_code": SOURCE}), remaining_seconds=0)
    assert result["status"] == "unresolved" and result["result"] == ""
    assert not client.calls


def test_uncooperative_platform_client_cannot_hold_task_past_deadline():
    finished = threading.Event()

    class SlowClient:
        def chat(self, **kwargs):
            time.sleep(0.2)
            finished.set()
            return action("python_code", SOURCE)

    started = time.monotonic()
    result = PersistentComputeSolver(SlowClient(), AgentConfig()).solve(
        problem="sum", task="sum", remaining_seconds=0.16)
    assert time.monotonic() - started < 0.3
    assert result["status"] == "unresolved" and not result["attempts"]
    assert finished.wait(0.5)


def test_uncancellable_request_timeout_does_not_spawn_overlapping_retry():
    finished = threading.Event()
    calls = []

    class SlowClient:
        def chat(self, **kwargs):
            calls.append(kwargs)
            time.sleep(0.2)
            finished.set()
            return REVIEW

    result = PersistentComputeSolver(SlowClient(), AgentConfig(compute_request_timeout_seconds=0.03)).solve(
        problem="sum", task="sum", remaining_seconds=1)
    assert result["status"] == "unresolved"
    assert result["compute_request_count"] == len(calls) == 1
    assert finished.wait(0.5)


def test_context_bound_fails_closed_instead_of_discarding_old_code():
    result = run(Client(REVIEW), SOURCE, compute_task_budget_seconds=1)
    assert result["status"] == "validated"
    client = Client(REVIEW)
    config = AgentConfig(compute_session_max_chars=1)
    result = PersistentComputeSolver(client, config).solve(problem="sum", task="sum")
    assert result["status"] == "unresolved"
    assert "context_budget_exhausted" in result["rejection_reason"]
    assert not client.calls


def test_evidence_counts_only_reached_assertions_and_preserves_stdout():
    source = "def unused():\n    assert False\ndef check():\n    assert 2+3 == 5\ncheck()\nprint('RESULT = 5')"
    result = CodeSandbox().run(instrument_checks(source))
    stdout, lines = extract_check_evidence(result.stdout)
    assert result.returncode == 0 and stdout == "RESULT = 5\n"
    assert lines == [4]


@pytest.mark.parametrize("source", [
    "codeagent_check_trace=[]", "print('CODEAGENT_CHECK_EVIDENCE = [1]')",
])
def test_reserved_execution_markers_cannot_be_forged(source):
    with pytest.raises(ValueError):
        instrument_checks(source)


def test_runtime_scope_keeps_parent_deadline_and_cancellation_even_on_error():
    client = object.__new__(InternChatClient)
    client._runtime_guard = threading.local()
    cancelled = threading.Event()
    parent = time.monotonic() + 100
    client.set_runtime_guard(cancel_event=cancelled, deadline=parent)
    with pytest.raises(RuntimeError):
        with client.runtime_scope(deadline=parent + 50):
            assert client._runtime_guard.deadline == parent
            with client.runtime_scope(deadline=parent - 50):
                assert client._runtime_guard.deadline == parent - 50
                assert client._runtime_guard.cancel_event is cancelled
            raise RuntimeError("test")
    assert client._runtime_guard.deadline == parent
    assert client._runtime_guard.cancel_event is cancelled


def test_worker_runtime_scope_captures_parent_guard_and_restores_worker_state():
    client = object.__new__(InternChatClient)
    client._runtime_guard = threading.local()
    cancelled = threading.Event()
    parent = time.monotonic() + 100
    client.set_runtime_guard(cancel_event=cancelled, deadline=parent)
    scope = client.runtime_scope(deadline=parent + 50)
    observed = []

    def worker():
        with scope:
            observed.append(client._runtime_guard.deadline == parent)
            observed.append(client._runtime_guard.cancel_event is cancelled)
        observed.append(client._runtime_guard.deadline is None)

    thread = threading.Thread(target=worker)
    thread.start()
    thread.join()
    assert observed == [True, True, True]
    assert client._runtime_guard.deadline == parent


def test_public_protocol_does_not_promote_unresolved_stdout():
    result = run(Client(action("unresolved", "No reliable completion")), SOURCE)
    public = _normalize_workflow_result(result, max_output_chars=20000, fallback_elapsed=0)
    assert public["status"] == "error"
    assert public["result"].startswith("COMPUTE_ERROR:")


@pytest.mark.parametrize("fault", [
    {"returncode": 1}, {"execution_ok": False}, {"timed_out": True},
    {"validation": {"status": "FAIL"}}, {"remaining_obligations": ["uncertain"]},
    {"result": "UNRESOLVED"}, {"rejection_reason": "checker_failed"},
])
def test_public_boundary_rejects_conflicting_success_flags(fault):
    public = _normalize_workflow_result({"status": "validated", "result": "55",
        "stdout": "55", "returncode": 0, **fault}, max_output_chars=20000, fallback_elapsed=0)
    assert public["status"] == "error"
    assert public["result"].startswith("COMPUTE_ERROR:")


def test_action_parser_preserves_raw_python_and_requires_reasoned_patch():
    assert parse_action(action("python_code", SOURCE)) == ("python_code", SOURCE)
    with pytest.raises(ValueError):
        apply_edits(SOURCE, {"edits": [{"old": "10", "new": "11"}]})


def test_action_parser_recovers_leading_code_action_but_not_ambiguous_verification():
    value = patch("range(n)", "range(n + 1)")
    assert parse_action(value + "<python_code>ignored draft</python_code>") == parse_action(value)
    assert parse_action(value + "<|message|><|tool_calls_section_begin|>ignored") == parse_action(value)
    assert parse_action(value.removesuffix("</patch>") + "<|tool_call_end|>") == parse_action(value)
    assert parse_action(value.replace("]}</patch>", "]</patch>")) == parse_action(value)
    assert parse_action("brief audit\n" + REVIEW) == parse_action(REVIEW)
    with pytest.raises(ValueError):
        parse_action(REVIEW + "trailing caveat")


def test_failed_comparison_reports_observed_values_once():
    source = ("calls = []\n"
              "def value():\n    calls.append(1)\n    return 4\n"
              "assert value() == 2\nprint('RESULT = 4')")
    result = CodeSandbox().run(instrument_checks(source))
    assert result.returncode == 1
    assert "observed left=4, right=2" in result.stderr
    assert "check line 5 failed" in result.stderr
    assert result.stderr.count("observed left=4") == 1


def test_instrumentation_preserves_future_import_position():
    source = "from __future__ import annotations\nassert 2 + 3 == 5\nprint('RESULT = 5')"
    tree = ast.parse(instrument_checks(source))
    assert isinstance(tree.body[0], ast.ImportFrom) and tree.body[0].module == "__future__"


def test_generated_draft_can_repair_its_unverified_interface_locally():
    draft = "def draft(n):\n    return n + 1\nassert draft(1) == 2\nprint('RESULT =', draft(4))"
    fixed = "def solve(n):\n    return n + 1\nassert solve(1) == 2\nprint('RESULT =', solve(4))"
    client = Client(action("python_code", draft),
                    patch(draft, fixed, "Expose the required entry point without changing semantics"), REVIEW)
    result = run(client)
    assert result["status"] == "validated"
    assert "def solve" in result["code"] and result["model_revision_count"] == 0


def test_plain_text_verification_does_not_replace_executed_output():
    client = Client(action("python_code", SOURCE),
                    action("verified", "The inclusive boundary and empty sum passed; full target ran."))
    result = run(client)
    assert result["status"] == "validated"
    assert result["result"] == "RESULT = 55"
    assert result["validation_summary"].startswith("The inclusive boundary")


def test_protocol_feedback_names_valid_action_without_changing_code_or_result():
    client = Client("not an action", action("verified", "Full target and independent checks passed."))
    result = run(client, SOURCE)
    assert result["status"] == "validated"
    assert "<verified>short review</verified>" in client.calls[1]["messages"][-1]["content"]
    assert result["code"] == SOURCE


def test_patch_contract_preserves_interfaces_and_helper_calls_without_task_names():
    source = "def helper(n):\n    return n - 1\ndef entry(n):\n    return helper(n)"
    validate_patch_contract(source, source.replace("n - 1", "n + 1"))
    with pytest.raises(MaintenanceError, match="entry -> helper"):
        validate_patch_contract(source, source.replace("return helper(n)", "return n + 1"))
    with pytest.raises(MaintenanceError, match="interfaces"):
        validate_patch_contract(source, source.replace("def helper(n):", "def helper(n, extra):"))


def test_patch_contract_resolves_nested_helpers_and_same_names_in_other_scopes():
    source = ("def left(n):\n    def helper(n):\n        return n - 1\n    return helper(n)\n"
              "def right(n):\n    def helper(n):\n        return n + 1\n    return helper(n)")
    validate_patch_contract(source, source.replace("n - 1", "n + 2"))
    with pytest.raises(MaintenanceError, match="left -> left.helper"):
        validate_patch_contract(source, source.replace("return helper(n)", "return n + 1", 1))


def test_helper_bypass_is_rolled_back_then_original_helper_is_patched():
    seed = ("def helper(n):\n    return sum(range(n))\n"
            "def solve(n):\n    return helper(n)\nassert solve(3) == 6\n"
            "print('RESULT =', repr(solve(10)))")
    client = Client(patch("return helper(n)", "return sum(range(n + 1))"),
                    patch("range(n)", "range(n + 1)"), REVIEW)
    result = run(client, seed)
    assert result["status"] == "validated" and result["result"] == "RESULT = 55"
    assert len(result["patch_history"]) == 1
    assert "return helper(n)" in result["code"]
    assert any(e.get("category") == "maintenance_contract" for e in result["events"])
    rejected = client.calls[1]["messages"][-1]["content"]
    rejected_payload = json.loads(rejected)
    assert "NOT applied" in rejected_payload["control"]["Q3_highest_value_action"]
    assert rejected_payload["current_source_unchanged"] == seed


def test_justified_structural_replacement_can_change_call_structure():
    seed = "def helper(n):\n    return n\ndef solve(n):\n    return helper(n)"
    client = Client(action("replace", {"reason": "Current structure has incompatible semantics", "code": SOURCE}), REVIEW)
    result = run(client, seed)
    assert result["status"] == "validated"
    assert result["model_revision_count"] == 1
