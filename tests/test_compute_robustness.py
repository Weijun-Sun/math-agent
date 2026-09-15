from __future__ import annotations

from types import SimpleNamespace
from typing import Any

import pytest

from math_agent.agent_algorithms.agents.thinking.compute_agent.compute_workflow import (
    ComputeAgentTool,
    ComputeWorkflow,
)


MODEL = (
    "<modeling_result>"
    "计算目标：完成一个有限、精确且可复现的计算。"
    "数学对象与范围：由 compute_task 给出，边界按原题执行。"
    "合法条件与计数语义：逐项检查，不擅自合并有序对象。"
    "状态、转移、初始条件和终止条件：按任务中的有限算法实现。"
    "建模歧义：无。"
    "</modeling_result>"
)
PASS = (
    "<validation_result>"
    "<reason>模型、代码、边界和沙盒输出一致，结果可追溯。</reason>"
    "<status>PASS</status>"
    "</validation_result>"
)


class _SequenceClient:
    def __init__(self, responses: list[Any]) -> None:
        self.responses = list(responses)
        self.labels: list[str] = []

    def chat(self, **kwargs: Any) -> dict[str, Any]:
        self.labels.append(str(kwargs.get("request_label") or ""))
        if not self.responses:
            raise AssertionError("unexpected compute-agent request")
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return {
            "choices": [
                {
                    "message": {"content": str(response)},
                    "finish_reason": "stop",
                }
            ],
            "usage": {},
        }


def _config(**overrides: Any) -> SimpleNamespace:
    values = {
        "intern_model": "fake-model",
        "compute_agent_max_tokens": 2048,
        "compute_agent_temperature": 0.1,
        "compute_validator_max_tokens": 1024,
        "compute_validator_temperature": 0.1,
        "compute_timeout_seconds": 0.2,
        "compute_max_output_chars": 20000,
        "compute_max_model_revisions": 1,
        "compute_max_code_repairs": 2,
    }
    values.update(overrides)
    return SimpleNamespace(**values)


def _code(source: str) -> str:
    return f"<python_code>\n{source.strip()}\n</python_code>"


GOOD_ENUMERATION = _code(
    """
count = 0
for n in range(100):
    if n % 7 == 0:
        count += 1
print('RESULT =', count)
"""
)
GOOD_DP = _code(
    """
target = 30
ways = [0] * (target + 1)
ways[0] = 1
for coin in (1, 3, 4):
    for total in range(coin, target + 1):
        ways[total] += ways[total - coin]
print('RESULT =', ways[target])
"""
)
GOOD_GRAPH = _code(
    """
from collections import deque
graph = {0: [1, 2], 1: [3], 2: [3], 3: []}
queue = deque([(0, 0)])
seen = {0}
answer = None
while queue:
    node, distance = queue.popleft()
    if node == 3:
        answer = distance
        break
    for nxt in graph[node]:
        if nxt not in seen:
            seen.add(nxt)
            queue.append((nxt, distance + 1))
print('RESULT =', answer)
"""
)
GOOD_RECURRENCE = _code(
    """
values = [1, 1]
for _ in range(18):
    values.append(values[-1] + values[-2])
print('RESULT =', values[19])
"""
)


TASKS = [
    ("finite enumeration", GOOD_ENUMERATION, None),
    ("integer dynamic programming", GOOD_DP, None),
    ("finite graph search", GOOD_GRAPH, None),
    ("exact recurrence", GOOD_RECURRENCE, None),
    (
        "syntax error then repair",
        _code("for n in range(3) print(n)"),
        GOOD_ENUMERATION,
    ),
    (
        "forbidden import then repair",
        _code("import os\nprint(os.getcwd())"),
        GOOD_ENUMERATION,
    ),
    (
        "dunder access then repair",
        _code("print('__name__')"),
        GOOD_ENUMERATION,
    ),
    (
        "runtime exception then repair",
        _code("raise ValueError('deliberate failure')"),
        GOOD_ENUMERATION,
    ),
    (
        "timeout then repair",
        _code("while True:\n    pass"),
        GOOD_ENUMERATION,
    ),
    (
        "empty stdout then repair",
        _code("answer = 42"),
        GOOD_ENUMERATION,
    ),
]


@pytest.mark.parametrize("task_name,initial_code,repaired_code", TASKS)
def test_ten_adversarial_compute_tasks_return_a_result(
    task_name: str,
    initial_code: str,
    repaired_code: str | None,
) -> None:
    del task_name
    responses = [MODEL, initial_code]
    if repaired_code is None:
        responses.append(PASS)
    else:
        responses.extend([repaired_code, PASS])
    client = _SequenceClient(responses)
    result = ComputeAgentTool(client=client, config=_config()).execute(
        {
            "problem": "在有限范围内完成精确算法计算。",
            "task": "执行当前测试任务并打印带标签的 RESULT。",
            "context": "这是 ComputeAgent 链路鲁棒性测试。",
            "constraints": "必须在沙盒中有限、确定地运行。",
        }
    )

    assert set(
        (
            "status",
            "result",
            "stdout",
            "stderr",
            "execution_time",
            "returncode",
            "rejection_reason",
            "validation_summary",
            "remaining_obligations",
        )
    ).issubset(result)
    assert result["status"] == "success"
    assert result["result"] or result["stdout"]
    assert result["returncode"] == 0
    assert result["rejection_reason"] == ""


def test_malformed_validator_followed_by_bad_repair_still_returns_structured_error() -> None:
    client = _SequenceClient(
        [MODEL, GOOD_ENUMERATION, "not validator output", "free text without code"]
    )
    result = ComputeAgentTool(client=client, config=_config()).execute(
        {"problem": "P", "task": "T"}
    )

    assert result["status"] == "error"
    assert result["result"].startswith("COMPUTE_ERROR:")
    assert result["rejection_reason"] == "code_repair_parse_failed"
    assert isinstance(result["remaining_obligations"], list)


def test_invalid_workflow_return_is_not_allowed_to_escape(monkeypatch: Any) -> None:
    monkeypatch.setattr(ComputeWorkflow, "run", lambda self, **kwargs: None)
    result = ComputeAgentTool(client=object(), config=_config()).execute(
        {"problem": "P", "task": "T"}
    )

    assert result["status"] == "error"
    assert result["rejection_reason"] == "compute_workflow_returned_invalid_result"
    assert result["result"]


def test_empty_success_is_converted_to_structured_error(monkeypatch: Any) -> None:
    monkeypatch.setattr(
        ComputeWorkflow,
        "run",
        lambda self, **kwargs: {
            "status": "validated",
            "result": "",
            "stdout": "",
            "stderr": "",
            "returncode": 0,
        },
    )
    result = ComputeAgentTool(client=object(), config=_config()).execute(
        {"problem": "P", "task": "T"}
    )

    assert result["status"] == "error"
    assert result["rejection_reason"] == "compute_workflow_success_without_result"
    assert result["result"].startswith("COMPUTE_ERROR:")


def test_validator_exception_is_returned_as_tool_error() -> None:
    client = _SequenceClient([MODEL, GOOD_ENUMERATION, RuntimeError("validator down")])
    result = ComputeAgentTool(client=client, config=_config()).execute(
        {"problem": "P", "task": "T"}
    )

    assert result["status"] == "error"
    assert result["rejection_reason"] == "compute_validator_exception:RuntimeError"
    assert result["result"].startswith("COMPUTE_ERROR:")
