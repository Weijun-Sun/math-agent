from contextlib import contextmanager
from types import SimpleNamespace
import json
import threading
import time

import pytest

from llm_client import ClassifiedRequestError, InternChatClient
from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_solver import (
    FIRST_ROUND_CODE_PROMPT,
    PersistentComputeSolver,
    SECOND_ROUND_CODE_PROMPT,
    SYSTEM_PROMPT,
)
from math_agent.agent_algorithms.config import AgentConfig


class QueueController:
    def __init__(self, delay=0):
        self.delay = delay
        self.wait_budgets = []

    @contextmanager
    def slot(self, max_wait=None):
        self.wait_budgets.append(max_wait)
        time.sleep(min(self.delay, max_wait) if max_wait is not None else self.delay)
        yield

    def snapshot(self):
        return {}

    def wait_for_cooldown(self, max_wait=None):
        return 0

    def record_success(self):
        pass

    def record_failure(self, category, attempt):
        return 0


def transport(controller):
    options = []
    calls = []
    client = object.__new__(InternChatClient)
    client._runtime_guard = threading.local()
    client.model = "intern-s2"
    client.timeout = 1
    client.max_retries = client.timeout_retries = 0
    client.request_history = []
    client.last_request_summary = {}
    client.event_callback = None
    client.request_controller = controller

    def create(**kwargs):
        calls.append(kwargs)
        return {"choices": [{"finish_reason": "stop", "message": {"content": "ok"}}]}

    sdk = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create)))

    def with_options(**kwargs):
        options.append(kwargs)
        return sdk

    sdk.with_options = with_options
    client.client = sdk
    return client, options, calls


def test_queue_uses_task_deadline_not_the_network_timeout():
    controller = QueueController(delay=.08)
    client, options, calls = transport(controller)
    deadline = time.monotonic() + .4
    with client.request_scope(deadline=deadline, timeout_seconds=.03):
        client.chat(messages=[{"role": "user", "content": "calculate"}])
    assert controller.wait_budgets[0] > .3
    assert options[0]["timeout"] == pytest.approx(.03)
    assert len(calls) == 1


def test_network_timeout_still_cannot_exceed_task_remainder():
    controller = QueueController(delay=.08)
    client, options, _ = transport(controller)
    with client.request_scope(deadline=time.monotonic() + .25, timeout_seconds=1):
        client.chat(messages=[{"role": "user", "content": "calculate"}])
    assert 0 < options[0]["timeout"] < .2


def test_expired_queue_makes_no_provider_call():
    client, options, calls = transport(QueueController(delay=.1))
    with client.request_scope(deadline=time.monotonic() + .03, timeout_seconds=1):
        with pytest.raises(ClassifiedRequestError):
            client.chat(messages=[{"role": "user", "content": "calculate"}])
    assert not options and not calls


def test_request_scope_retains_parent_deadline_cancel_and_timeout_across_worker():
    client, _, _ = transport(QueueController())
    cancel = threading.Event()
    parent = time.monotonic() + 10
    client.set_runtime_guard(cancel_event=cancel, deadline=parent)
    observed = []
    with client.request_scope(deadline=parent + 10, timeout_seconds=.2):
        scope = client.request_scope(deadline=parent + 20, timeout_seconds=.4)

        def worker():
            with scope:
                observed.extend([client._runtime_guard.deadline == parent,
                    client._runtime_guard.cancel_event is cancel,
                    client._runtime_guard.request_timeout_seconds == .2])
            observed.append(client._runtime_guard.request_timeout_seconds is None)

        thread = threading.Thread(target=worker)
        thread.start()
        thread.join()
    assert observed == [True, True, True, True]
    assert client._runtime_guard.deadline == parent
    assert client._runtime_guard.cancel_event is cancel
    assert client._runtime_guard.request_timeout_seconds is None


def test_persistent_request_obeys_network_cap_even_with_request_scope():
    source = "assert 2 + 3 == 5\nprint('RESULT = 5')"

    class CooperativeClient:
        def __init__(self):
            self.scopes = []
            self.calls = 0

        @contextmanager
        def request_scope(self, *, deadline, timeout_seconds):
            self.scopes.append((deadline, timeout_seconds))
            yield

        def chat(self, **kwargs):
            self.calls += 1
            time.sleep(.05)
            return f"<python_code>{source}</python_code>"

    client = CooperativeClient()
    result = PersistentComputeSolver(client, AgentConfig(compute_request_timeout_seconds=.02)).solve(
        problem="sum", task="sum", remaining_seconds=1)
    assert result["status"] == "unresolved"
    assert result["task_budget_seconds"] == 300.0
    assert result["parent_remaining_seconds"] == 1.0
    assert len(client.scopes) == 1
    assert all(timeout == .02 for _, timeout in client.scopes)
    assert result["rejection_reason"].startswith("timeout:")
    assert result["elapsed_seconds"] < 1


def test_public_result_keeps_late_completion_metadata():
    from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
        _normalize_workflow_result,
    )

    result = _normalize_workflow_result(
        {
            "status": "executed",
            "result": "42",
            "stdout": "42",
            "returncode": 0,
            "execution_ok": True,
            "elapsed_seconds": 2.0,
            "parent_remaining_seconds": 0.1,
            "task_budget_seconds": 10.0,
            "completed_after_parent_deadline": True,
        },
        max_output_chars=20000,
        fallback_elapsed=0,
    )

    assert result["status"] == "success"
    assert result["completed_after_parent_deadline"] is True
    assert result["parent_remaining_seconds"] == 0.1


def test_explicit_nonretryable_failure_ends_without_spinning():
    class FailingClient:
        def __init__(self):
            self.calls = 0

        def chat(self, **kwargs):
            self.calls += 1
            raise ClassifiedRequestError("timeout", "Parent cancelled", retryable=False)

    client = FailingClient()
    result = PersistentComputeSolver(client, AgentConfig()).solve(problem="sum", task="sum")
    assert client.calls == result["compute_request_count"] == 1
    assert result["status"] == "unresolved" and result["result"] == ""


def test_persistent_first_turn_makes_action_first_contract_explicit():
    class CapturingClient:
        def __init__(self):
            self.messages = []

        def chat(self, **kwargs):
            self.messages = kwargs["messages"]
            return "<unresolved>fixture stop</unresolved>"

    client = CapturingClient()
    result = PersistentComputeSolver(client, AgentConfig()).solve(
        problem="compute an exact finite sum", task="print the sum"
    )

    assert result["status"] == "unresolved"
    assert client.messages[0]["content"] == SYSTEM_PROMPT
    instruction = FIRST_ROUND_CODE_PROMPT
    user_content = client.messages[1]["content"]
    assert user_content.endswith(instruction)
    request = json.loads(user_content.removesuffix(instruction).strip())
    assert set(request) == {"problem", "task", "output_spec", "constraints"}
    assert client.messages[-1] == {
        "role": "user",
        "content": SECOND_ROUND_CODE_PROMPT,
    }
    assert AgentConfig().compute_request_timeout_seconds == 300.0


def test_production_defaults_use_thinking_with_configured_concurrency() -> None:
    config = AgentConfig()
    assert config.local_max_concurrency == 4
    assert config.intern_max_concurrency == 30
    assert config.reasoner_thinking_mode
    assert config.reasoner_first_round_max_tokens == 2048
    assert config.reasoner_request_timeout_seconds == 300
    assert config.intern_timeout_retries == 0
    assert config.compute_agent_first_round_max_tokens == 256
    assert config.compute_agent_max_tokens == 6656
    assert config.compute_request_timeout_seconds == config.compute_task_budget_seconds
    assert config.compute_recovery_request_timeout_seconds == config.compute_task_budget_seconds
    assert config.compute_timeout_seconds == 30.0
    assert config.compute_max_code_repairs == 1
