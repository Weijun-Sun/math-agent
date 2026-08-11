"""Local LLM helper exposed as one controlled MathMCP tool."""

from __future__ import annotations

import inspect
import re
from typing import Any

from math_agent.modeling import intern_s_extra_body
from math_agent.schemas.model_response_adapter import normalize_model_response


ANSWER_BEGIN = "[[ANSWER_BEGIN]]"
ANSWER_END = "[[ANSWER_END]]"

LOCAL_HELPER_PROMPT = r"""
你是数学局部问题求解助手。

只解决用户提供的局部数学问题，不推测原题背景，不扩展任务。

请给出简洁、明确、可直接使用的局部结论，并保留成立所需的必要条件或关键依据。

如果题目信息不足，输出：
CONTEXT_INSUFFICIENT：缺少的具体信息。

系统已经预填[[ANSWER_BEGIN]]，不要重复该标记。

回答结束后单独一行输出：
[[ANSWER_END]]

不要输出Markdown代码块，不要在[[ANSWER_END]]之后输出内容。
"""

_ANSWER_BLOCK_PATTERN = re.compile(
    re.escape(ANSWER_BEGIN) + r"(.*?)" + re.escape(ANSWER_END),
    flags=re.DOTALL,
)


def extract_answer(text: str) -> str:
    """Extract the last non-empty answer block from helper output.

    The prompt treats ``ANSWER_BEGIN`` as prefilled, so the model may return
    only the answer followed by ``ANSWER_END``. Both response shapes are
    accepted, but a missing end marker is always considered a failed helper
    call.
    """

    raw_text = str(text or "")
    matches = _ANSWER_BLOCK_PATTERN.findall(raw_text)
    for content in reversed(matches):
        answer = content.strip()
        if answer:
            return answer

    if ANSWER_END in raw_text and ANSWER_BEGIN not in raw_text:
        answer = raw_text.rsplit(ANSWER_END, 1)[0].strip()
        if answer:
            return answer

    raise RuntimeError(
        "local helper response did not contain a non-empty "
        f"{ANSWER_BEGIN}...{ANSWER_END} block"
    )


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
    ) -> dict[str, Any]:
        """Solve one self-contained local subproblem without seeing the full problem."""
        goal_text = str(local_goal or "").strip()
        if not goal_text:
            raise ValueError("local_goal must be a non-empty string")

        prompt = (
            f"局部问题：\n{goal_text}\n\n"
            f"必要上下文：\n{str(context or '').strip()}\n\n"
            f"期望结果：\n{str(expected_output or '').strip()}"
        )
        request: dict[str, Any] = {
            "messages": [
                {"role": "system", "content": LOCAL_HELPER_PROMPT.strip()},
                {"role": "user", "content": prompt},
                {"role": "assistant", "content": ANSWER_BEGIN},
            ],
            "temperature": self.temperature,
            "max_tokens": self.max_tokens,
        }
        try:
            supported = set(inspect.signature(self.client.chat).parameters)
        except (TypeError, ValueError):
            supported = {"messages", "temperature", "max_tokens"}
        if "extra_body" in supported:
            request["extra_body"] = intern_s_extra_body(enable_thinking=True)
        elif "enable_thinking" in supported:
            request["enable_thinking"] = True
        response = self.client.chat(**request)
        normalized = normalize_model_response(response)
        result = extract_answer(normalized.content or "")
        return {
            "local_goal": goal_text,
            "result": result,
            "source": "helper_llm",
            "status": "llm_returned",
        }


__all__ = [
    "ANSWER_BEGIN",
    "ANSWER_END",
    "LOCAL_HELPER_PROMPT",
    "LocalGoalLLM",
    "extract_answer",
]
