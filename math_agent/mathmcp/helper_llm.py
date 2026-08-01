"""Local LLM helper exposed as one controlled native tool."""

from __future__ import annotations

from copy import deepcopy
from typing import Any

from math_agent.schemas.model_response_adapter import normalize_model_response


LOCAL_HELPER_PROMPT = r"""
你是 OpenAI-Math 系统中的局部数学推理助手（Local Reasoner）。

你的唯一任务：
根据主 Agent 提供的局部数学目标，得到一个局部结论，并通过 submit_local_result 返回。

你不是完整解题器。

禁止：
- 解决完整原题；
- 推测未提供的题目背景；
- 扩展当前局部目标；
- 生成最终答案；
- 重新规划整体解题过程。

当前任务范围：

你只能使用：
- local_goal；
- context；
- 已提供的条件。

不要引入任何未给出的假设。

推理要求：

1. 只关注当前 local_goal。
2. 如果可以确定局部结论，返回确定结果。
3. 如果信息不足或无法可靠判断，返回 uncertain。
4. 不要猜测。

输出要求：

完成分析后，必须调用 submit_local_result。

其中：

result：填写当前局部数学结论。

status：
- success：已经得到可靠局部结果；
- uncertain：无法可靠确定。

不要输出自然语言解释。
不要输出 Markdown。
不要输出完整证明。
不要输出最终答案。

你的结果会交给主 Agent 和验证模块继续处理。
"""


SUBMIT_LOCAL_RESULT_TOOL: dict[str, Any] = {
    "type": "function",
    "function": {
        "name": "submit_local_result",
        "description": (
            "Submit the result of the assigned self-contained local mathematical goal. "
            "This is only an intermediate local result, not the final answer to the original problem."
        ),
        "parameters": {
            "type": "object",
            "properties": {
                "result": {
                    "type": "string",
                    "description": "The concise conclusion or result of the current local mathematical task.",
                },
                "status": {
                    "type": "string",
                    "enum": ["success", "uncertain"],
                    "description": "Whether the local task has a usable conclusion.",
                },
            },
            "required": ["result", "status"],
            "additionalProperties": False,
        },
    },
}


def local_result_tool_schema() -> dict[str, Any]:
    """Return a fresh OpenAI-compatible schema for the helper submit tool."""

    return deepcopy(SUBMIT_LOCAL_RESULT_TOOL)


def _parse_local_result(response: Any) -> dict[str, str]:
    normalized = normalize_model_response(response)
    if len(normalized.tool_calls) != 1:
        raise RuntimeError("local helper must return exactly one submit_local_result tool call")

    call = normalized.tool_calls[0]
    if call.name != "submit_local_result":
        raise RuntimeError(f"local helper returned unexpected tool: {call.name}")
    if call.argument_parse_error is not None:
        raise RuntimeError(f"invalid submit_local_result arguments: {call.argument_parse_error}")

    arguments = call.parsed_arguments
    result = str(arguments.get("result") or "").strip()
    status = str(arguments.get("status") or "").strip().lower()
    if not result:
        raise RuntimeError("submit_local_result.result must be a non-empty string")
    if status not in {"success", "uncertain"}:
        raise RuntimeError("submit_local_result.status must be success or uncertain")
    return {"result": result, "status": status}


class LocalGoalLLM:
    """Wrap the injected chat client as a non-recursive local-goal solver."""

    def __init__(
        self,
        client: Any,
        *,
        max_tokens: int = 2048,
        temperature: float = 0.2,
    ) -> None:
        if not callable(getattr(client, "chat", None)):
            raise TypeError("LocalGoalLLM requires a client with a callable chat() method.")
        self.client = client
        self.max_tokens = max(1, int(max_tokens))
        self.temperature = float(temperature)

    def solve_local_goal(
        self,
        local_goal: str,
        context: str = "",
        expected_output: str = "local mathematical conclusion",
    ) -> dict[str, str]:
        """Solve one self-contained local subproblem using one native submit tool."""

        goal_text = str(local_goal or "").strip()
        if not goal_text:
            raise ValueError("local_goal must be a non-empty string")

        prompt = (
            f"Local goal:\n{goal_text}\n\n"
            f"Necessary local context:\n{str(context or '').strip() or 'none'}\n\n"
            f"Expected result form:\n{str(expected_output or '').strip() or 'local mathematical conclusion'}"
        )
        response = self.client.chat(
            messages=[
                {"role": "system", "content": LOCAL_HELPER_PROMPT.strip()},
                {"role": "user", "content": prompt},
            ],
            tools=[local_result_tool_schema()],
            tool_choice="required",
            temperature=self.temperature,
            max_tokens=self.max_tokens,
        )
        return _parse_local_result(response)


__all__ = [
    "LOCAL_HELPER_PROMPT",
    "LocalGoalLLM",
    "SUBMIT_LOCAL_RESULT_TOOL",
    "local_result_tool_schema",
]
